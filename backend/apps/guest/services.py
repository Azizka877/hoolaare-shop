"""Services de l'achat sans compte — feuille de route 3.3.

« Achat sans compte avec OTP SMS » (CDC) : commander avec un simple
numéro de téléphone, un code envoyé par SMS et une adresse — sans mot
de passe. La feuille de route propose d'« exploiter les champs
otp_code et is_phone_verified déjà présents dans le modèle User » :
c'est exactement ce que fait ce lot — AUCUNE migration, aucun nouveau
modèle, tout le socle existant est réutilisé.

Conventions du lot (GV-1..GV-6) :
  GV-1  le compte du numéro est créé paresseusement (acheteur, mot de
        passe INUTILISABLE — impossible d'en deviner un) et le même
        numéro réutilise toujours le même compte : les commandes d'un
        même téléphone se retrouvent dans un seul historique ;
  GV-2  le code OTP est le SEUL passeport : il prouve la possession du
        numéro (comme une connexion SMS de WhatsApp) et marque le
        téléphone vérifié — même discipline anti brute force que le
        socle (5 codes faux invalident le code, throttling « otp »
        5/min par IP, cooldown 60 s entre deux envois) ;
  GV-3  les articles du panier LOCAL du visiteur sont REVALIDÉS au
        moment T : prix relu du produit (RG-01), stock sous verrou,
        zone tarifaire relue — le front n'envoie que des identifiants
        et des quantités, jamais un montant ;
  GV-4  la commande naît « en_attente_paiement » via passer_commande()
        du socle : escrow, livraison OTP, litiges, gamification — tout
        fonctionne pour l'acheteur invité comme pour un compte normal ;
  GV-5  « éventuellement la création d'un compte après l'achat » :
        l'endpoint mot-de-passe transforme le compte OTP en compte
        complet — le même numéro, la même historique, un mot de passe ;
  GV-6  un numéro de VENDEUR est refusé : l'achat invité est réservé
        aux acheteurs, le vendeur passe par son espace.

Réutilisation stricte du socle : emettre_otp / verifier_otp /
envoyer_sms (apps.accounts.services — point d'entrée unique du SMS),
ajouter_article / passer_commande (apps.orders.services). La Phase 2
branchera un prestataire SMS réel dans envoyer_sms, sans toucher ici.
"""

import re
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import (
    COOLDOWN_OTP_SECONDES,
    OTP_DUREE_MINUTES,
    emettre_otp,
    envoyer_sms,
    verifier_otp,
)
from apps.catalog.models import Product, ProductVariante
from apps.orders.services import (
    ajouter_article,
    obtenir_panier,
    passer_commande,
)

QUANTITE_MAX = 99


def normaliser_telephone(brut):
    """Le numéro nettoyé, même convention que InscriptionSerializer :
    chiffres, espaces, +, ().- — 6 à 20 caractères, au moins un chiffre."""
    valeur = (brut or "").strip()
    autorises = set("+0123456789 ().-")
    if not (
        valeur
        and set(valeur) <= autorises
        and any(c.isdigit() for c in valeur)
        and 6 <= len(valeur) <= 20
    ):
        raise ValidationError(
            "Numéro de téléphone invalide (ex. : +221 77 123 45 67)."
        )
    return valeur


def articles_normaux(articles_bruts):
    """Structure {produit_id, variante_id, quantite} validée — le
    CONTENU (prix, stock, publication) reste relu au moment T par le
    socle (GV-3 : le front n'invente rien)."""
    if not isinstance(articles_bruts, list) or not articles_bruts:
        raise ValidationError("Ta commande est vide — ajoute au moins un article.")
    articles = []
    for brut in articles_bruts:
        if not isinstance(brut, dict):
            raise ValidationError("Un article de la commande est invalide.")
        try:
            produit_id = int(brut.get("produit_id"))
            quantite = int(brut.get("quantite", 1))
            variante_id = brut.get("variante_id")
            variante_id = None if variante_id in (None, "") else int(variante_id)
        except (TypeError, ValueError):
            raise ValidationError("Un article de la commande est invalide.")
        if not 1 <= quantite <= QUANTITE_MAX:
            raise ValidationError(
                "Quantité invalide (1 à " + str(QUANTITE_MAX) + ")."
            )
        articles.append(
            {
                "produit_id": produit_id,
                "variante_id": variante_id,
                "quantite": quantite,
            }
        )
    return articles


def compte_pour_telephone(telephone):
    """Le compte rattaché au numéro, créé sans mot de passe au premier
    achat (GV-1). L'utilisateur « invité » est un vrai compte : ses
    commandes, ses points de fidélité et son historique existent dès le
    premier achat — le mot de passe vient plus tard (GV-5)."""
    user = User.objects.filter(phone=telephone).first()
    if user is not None:
        return user
    # Username unique dérivé du numéro : client-771234567, puis -2, -3…
    chiffres = re.sub(r"\D", "", telephone) or "invite"
    nom = "client-" + chiffres
    suffixe = 2
    while User.objects.filter(username__iexact=nom).exists():
        nom = "client-" + chiffres + "-" + str(suffixe)
        suffixe += 1
    user = User(username=nom, phone=telephone, role=User.Role.ACHETEUR)
    user.set_unusable_password()  # connexion par numéro + OTP seulement
    user.save()
    return user


def demander_code_achat(telephone_brut, articles_bruts):
    """Étape 1 : le visiteur donne son numéro et ses articles — il
    reçoit un code à 6 chiffres par SMS (GV-2). Le compte du numéro est
    créé paresseusement (inoffensif tant que le code n'est pas vérifié :
    aucune session n'est émise, le téléphone reste non vérifié).

    Retour : {"user", "code_dev"} — code_dev n'est rempli qu'en DEBUG
    (MVP console : même contrat que le flux OTP du socle).
    """
    articles_normaux(articles_bruts)  # structure : échoue tôt si vide/invalide
    telephone = normaliser_telephone(telephone_brut)
    user = compte_pour_telephone(telephone)
    if user.role == User.Role.VENDEUR:
        raise ValidationError(
            "Ce numéro appartient à un compte vendeur — passe par ton espace."
        )
    # Cooldown 60 s entre deux envois (anti-spam SMS, même discipline
    # que emettre_otp_profil du socle).
    if user.otp_code and user.otp_expires_at:
        emission = user.otp_expires_at - timedelta(minutes=OTP_DUREE_MINUTES)
        if timezone.now() < emission + timedelta(seconds=COOLDOWN_OTP_SECONDES):
            raise ValidationError(
                "Un code vient d'être envoyé — patiente une minute avant "
                "de redemander."
            )
    code = emettre_otp(user)
    envoyer_sms(
        telephone,
        "Hoolaare Shop : ton code de commande est " + code
        + " (valable " + str(OTP_DUREE_MINUTES) + " minutes).",
    )
    return {"user": user, "code_dev": code if settings.DEBUG else None}


def finaliser_achat(
    telephone_brut,
    code,
    articles_bruts,
    *,
    adresse,
    telephone_contact,
    note="",
    zone_id=None,
    point_retrait_id=None,
):
    """Étape 2 : le code prouve la possession du numéro (GV-2) — la
    commande naît du socle complet (GV-4) : prix relus (RG-01), stock
    sous verrou, zone revalidée, panier vidé.

    Le panier SERVEUR du compte est remplacé par les articles du
    panier LOCAL du visiteur (GV-3) : dans le flux « sans compte », ce
    que le visiteur voit est exactement ce qu'il commande.
    """
    telephone = normaliser_telephone(telephone_brut)
    articles = articles_normaux(articles_bruts)
    user = User.objects.filter(phone=telephone).first()
    if user is None:
        # Aucun compte = aucun code n'a jamais été émis pour ce numéro.
        raise ValidationError("Demande d'abord un code pour ce numéro.")
    verifier_otp(user, code)  # expiration / 5 codes faux / invalidation

    if point_retrait_id is None and not (adresse or "").strip():
        raise ValidationError("Indique une adresse de livraison complète.")
    # Avec un point de retrait, passer_commande recalcule l'adresse
    # depuis le relais (l'invité n'a rien à saisir).

    with transaction.atomic():
        panier = obtenir_panier(user)
        panier.articles.all().delete()  # le panier local du visiteur fait foi
        for article in articles:
            produit = Product.objects.filter(pk=article["produit_id"]).first()
            if produit is None:
                raise ValidationError(
                    "Un produit de ta commande n'existe plus — actualise "
                    "la page."
                )
            variante = None
            if article["variante_id"] is not None:
                variante = ProductVariante.objects.filter(
                    pk=article["variante_id"]
                ).first()
                if variante is None:
                    raise ValidationError(
                        "Une déclinaison de ta commande n'existe plus — "
                        "actualise la page."
                    )
            # ajouter_article revalide publication / propriété / stock ;
            # passer_commande revalide TOUT sous verrou au moment T.
            ajouter_article(
                user,
                produit,
                quantite=article["quantite"],
                variante=variante,
            )
        # passer_commande revalide TOUT sous verrou au moment T (prix,
        # stock, zone, point de retrait — qui impose aussi son adresse).
        commande = passer_commande(
            user,
            adresse=(adresse or "").strip(),
            telephone=normaliser_telephone(telephone_contact or telephone),
            note=note or "",
            zone_id=zone_id,
            point_retrait_id=point_retrait_id,
        )
    return {
        "commande": commande,
        "utilisateur": user,
        "a_mot_de_passe": bool(user.has_usable_password()),
    }


def definir_mot_de_passe(user, mot):
    """GV-5 — « éventuellement créer un compte après l'achat » : le
    compte OTP devient un compte complet (même numéro, même
    historique). Un compte qui a DÉJÀ un mot de passe passe par le
    changement de mot de passe classique (sécurité du socle).

    Les sessions ouvertes ne sont PAS révoquées : c'est l'utilisateur
    connecté qui vient de définir son mot de passe — il doit rester
    connecté (SEC-006 ne vise que les changements défensifs).
    """
    if user.has_usable_password():
        raise ValidationError(
            "Ton compte a déjà un mot de passe — utilise le changement "
            "de mot de passe."
        )
    from django.contrib.auth.password_validation import validate_password

    validate_password(mot, user)
    user.set_password(mot)
    user.save(update_fields=["password"])
    return user
