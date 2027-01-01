"""Services de l'app payments — tout le flux de paiement protégé.

Règles appliquées (CDC §13.1 + §14) :
  - le montant provient TOUJOURS de commande.total relu en base ;
  - un paiement n'est confirmé qu'après relecture serveur-à-serveur du
    prestataire (RG-02) — le retour navigateur et l'IPN brut ne suffisent
    jamais ;
  - les transitions se font sous verrou (select_for_update) dans UNE
    transaction : impossible de payer deux fois la même commande ;
  - chaque étape laisse une trace dans EvenementPaiement (RG-06, §10) ;
  - en mode « simulation », aucun appel réseau : le flux complet reste
    testable en local, et l'endpoint de simulation est verrouillé sur
    ce mode + le propriétaire de la commande.
"""

import hashlib
import json
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse

from apps.orders.models import Order

from .models import EvenementPaiement, Paiement, _reference_paiement
from .paydunya import ErreurPrestataire, confirmer_facture, creer_facture, verifier_hash

CANALS_AUTORISES = frozenset(Paiement.Canal.values)


# --- Journalisation --------------------------------------------------------


def _journaliser(paiement, type_evenement, *, empreinte="", **detail):
    """Écrit un événement (RG-06). Le doublon d'empreinte est ignoré :
    l'IPN peut être rejoué par le prestataire sans créer de double état.

    Correctif (trouvé par la suite de tests apps.payments) : les
    événements de TRANSITION (création, confirmation, écart de montant,
    échec…) ne portent pas d'empreinte de déduplication — ils étaient
    tous écrits avec empreinte="" et se recouvraient mutuellement.
    Sans empreinte explicite, on en génère une UNIQUE par écrit :
    l'audit garde chaque étape. Les flux destinés à la déduplication
    (IPN rejoué) passent toujours une empreinte calculée."""
    if not empreinte:
        empreinte = f"{type_evenement}:{uuid.uuid4().hex[:12]}"
    EvenementPaiement.objects.get_or_create(
        paiement=paiement,
        empreinte=empreinte,
        defaults={"type": type_evenement, "detail": detail},
    )


def _empreinte_payload(payload):
    """Empreinte stable du payload brut (déduplication d'IPN identiques)."""
    brut = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()


# --- Transitions d'état (uniques et idempotentes) --------------------------


def _verrouiller(paiement_id):
    """Recharge le paiement + la commande sous verrou, dans la transaction."""
    paiement = Paiement.objects.select_for_update().select_related(
        "commande", "acheteur"
    ).get(pk=paiement_id)
    commande = (
        Order.objects.select_for_update()
        .select_related("buyer")
        .get(pk=paiement.commande_id)
    )
    return paiement, commande


def _marquer_payee(paiement, commande, *, statut_prestataire, recu_url=""):
    """Transition commune IPN / relecture / simulation → « payée » (RG-02)."""
    paiement.statut = Paiement.Statut.CONFIRMEE
    paiement.statut_prestataire = statut_prestataire
    if recu_url:
        paiement.recu_url = recu_url
    paiement.save(
        update_fields=["statut", "statut_prestataire", "recu_url", "updated_at"]
    )
    if commande.statut == Order.Statut.EN_ATTENTE_PAIEMENT:
        commande.statut = Order.Statut.PAYEE  # « Payée — fonds protégés »
        commande.save(update_fields=["statut", "updated_at"])
        # Feuille de route 2.3/3.2 : l'acheteur apprend que ses fonds
        # sont protégés — cloche in-app + relais WhatsApp éventuel.
        from apps.notifications.services import notifier  # noqa: PLC0415

        notifier(
            commande.buyer,
            "maj_commande",
            "Paiement confirmé ✅",
            f"Commande {commande.reference} payée — fonds protégés. "
            "Le vendeur prépare ton colis.",
            f"/commandes/{commande.reference}",
        )
    _journaliser(
        paiement,
        EvenementPaiement.Type.CONFIRMATION,
        statut_prestataire=statut_prestataire,
        commande=commande.reference,
        montant=str(paiement.montant),
    )


def _marquer_echec(paiement, commande, *, type_evenement, statut_prestataire="", **detail):
    """Échec ou annulation : la commande reste « en_attente_paiement » —
    l'acheteur peut retenter (nouveau paiement), rien n'est perdu."""
    paiement.statut = Paiement.Statut.ECHOUÉE if type_evenement == EvenementPaiement.Type.ECHEC else Paiement.Statut.ANNULEE
    paiement.statut_prestataire = statut_prestataire
    paiement.save(update_fields=["statut", "statut_prestataire", "updated_at"])
    _journaliser(paiement, type_evenement, commande=commande.reference, **detail)


# --- Initiation ------------------------------------------------------------


def initier_paiement(utilisateur, *, commande_id, canal=Paiement.Canal.AUTO):
    """Crée (ou réutilise) le paiement d'une commande de l'acheteur.

    Retour : Paiement (statut « initiée », token + url_facture remplis
    sauf si le prestataire a échoué — alors ValidationError).
    """
    if canal not in CANALS_AUTORISES:
        raise ValidationError("Canal de paiement inconnu.")
    commande = (
        Order.objects.filter(pk=commande_id, buyer=utilisateur)
        .select_related("buyer")
        .first()
    )
    if commande is None:
        raise ValidationError("Commande introuvable.")
    if commande.statut != Order.Statut.EN_ATTENTE_PAIEMENT:
        raise ValidationError(
            "Cette commande n'attend plus de paiement (statut : "
            f"{commande.get_statut_display()})."
        )

    # Réutilisation : un paiement déjà initié ET non terminal est repris
    # tel quel (idempotence à l'échelle de l'utilisateur, RG-06).
    existant = (
        Paiement.objects.filter(commande=commande)
        .exclude(statut__in=(Paiement.Statut.ECHOUÉE, Paiement.Statut.ANNULEE, Paiement.Statut.CONFIRMEE))
        .order_by("-created_at")
        .first()
    )
    if existant and existant.url_facture:
        return existant

    from django.conf import settings

    mode = settings.PAYDUNYA["MODE"]
    paiement = Paiement(
        commande=commande,
        acheteur=utilisateur,
        montant=commande.total,  # RG-01 : jamais le montant du client
        canal=canal,
        mode=mode,
    )

    if mode == Paiement.ModePrestataire.SIMULATION:
        # Token factice UNIQUE par tentative : une relance après un
        # paiement échoué crée un NOUVEAU paiement (le token fixe
        # « sim_{reference} » provoquait une violation d'unicité → 500).
        paiement.token_prestataire = (
            f"sim_{commande.reference}_{uuid.uuid4().hex[:8]}"
        )
    else:
        urls = _urls_prestataire(commande)
        try:
            token, url_facture = creer_facture(
                commande,
                commande.lignes.all(),
                url_retour=urls["retour"],
                url_annulation=urls["annulation"],
                url_callback=urls["callback"],
            )
        except ErreurPrestataire as erreur:
            raise ValidationError(
                "Le prestataire de paiement est indisponible : " + str(erreur)
            ) from erreur
        paiement.token_prestataire = token
        paiement.url_facture = url_facture

    paiement.save()
    paiement.refresh_from_db()  # created_at rempli pour la référence
    paiement.reference = _reference_paiement(paiement)
    if mode == Paiement.ModePrestataire.SIMULATION:
        # Sandbox local : URL interne pointant vers le paiement CRÉÉ
        # (l'id est nécessaire au pupitre de simulation du front).
        paiement.url_facture = (
            f"/paiement/{commande.reference}/simuler?paiement={paiement.pk}"
        )
    paiement.save(update_fields=["reference", "url_facture"])
    _journaliser(
        paiement,
        EvenementPaiement.Type.CREATION,
        canal=canal,
        mode=mode,
        montant=str(paiement.montant),
        commande=commande.reference,
    )
    return paiement


def _urls_prestataire(commande):
    """URLs de retour / annulation / callback transmises au prestataire.

    SITE_URL pointe vers le frontend (localhost:3000 en dev) : le retour
    navigateur ne fait qu'AFFICHER — la confirmation reste côté serveur
    (RG-02). Le callback est l'endpoint IPN du backend, jamais le front.
    """
    from django.conf import settings

    site = settings.SITE_URL.rstrip("/")
    base_api = settings.API_PUBLIQUE.rstrip("/")
    reference = commande.reference
    return {
        "retour": f"{site}/paiement/{reference}?retour=1",
        "annulation": f"{site}/paiement/{reference}?retour=0",
        "callback": base_api + reverse("payments:ipn"),
    }


# --- Confirmation (RG-02) --------------------------------------------------


def _verifier_et_payer(paiement, commande, *, statut_prestataire, montant_prestataire, recu_url=""):
    """Relecture : le prestataire annonce-t-il « completed » pour le bon
    montant ? Si oui → payée ; si montant divergent → rejet journalisé ;
    sinon → pending / annulation. Idempotent : un paiement terminal
    n'est jamais retraité."""
    if paiement.est_terminal:
        return paiement.statut
    if statut_prestataire == "completed":
        if montant_prestataire is None or not paiement.montant_identique(
            montant_prestataire
        ):
            _journaliser(
                paiement,
                EvenementPaiement.Type.MONTANT_ECART,
                annonce=str(montant_prestataire),
                attendu=str(paiement.montant),
            )
            raise ValidationError(
                "Montant divergent entre la commande et le prestataire — "
                "paiement refusé, support notifié."
            )
        _marquer_payee(
            paiement,
            commande,
            statut_prestataire=statut_prestataire,
            recu_url=recu_url,
        )
        return paiement.statut
    if statut_prestataire == "cancelled":
        _marquer_echec(
            paiement,
            commande,
            type_evenement=EvenementPaiement.Type.ANNULATION,
            statut_prestataire=statut_prestataire,
        )
        return paiement.statut
    # pending → rien de terminal, on reste en attente
    if paiement.statut == Paiement.Statut.INITIEE:
        paiement.statut = Paiement.Statut.EN_ATTENTE
        paiement.statut_prestataire = statut_prestataire
        paiement.save(update_fields=["statut", "statut_prestataire", "updated_at"])
    return paiement.statut


@transaction.atomic
def traiter_ipn(*, token, hash_recu, payload):
    """Traite une notification PayDunya (POST /api/v1/payments/ipn/).

    Sécurité en profondeur :
      1. journalisation brute immédiate (trace d'audit, même d'un
         attaquant) ;
      2. vérification du hash master_key (rejet d'un payload forgé) ;
      3. relecture serveur-à-serveur avec NOS clés privées — un IPN
         falsifié ne peut JAMAIS payer une commande (RG-02) ;
      4. comparaison du montant au total de la commande (source de
         vérité backend, CDC §13.1) ;
      5. transitions idempotentes (RG-06).

    Retour : (paiement | None, code, message) — code parmi :
    "traite" | "deja_traite" | "token_inconnu" | "hash_invalide" |
    "facture_inconnue". La vue traduit en 200 / 400 / 403.
    """
    paiement = Paiement.objects.filter(token_prestataire=token).select_related(
        "commande", "acheteur"
    ).first()
    empreinte = _empreinte_payload(payload or {})
    if paiement is None:
        # Trace orpheline : on ne peut pas l'attacher, on la note
        # uniquement dans les logs serveur (pas d'objet à référencer).
        return None, "token_inconnu", "Token inconnu."
    _journaliser(
        paiement,
        EvenementPaiement.Type.IPN_RECU,
        empreinte=empreinte,
        payload=payload,
    )
    if not verifier_hash(hash_recu, token):
        # Empreinte dérivée DISTINCTE : « (empreinte + ":hash")[:64] »
        # rendait la chaîne originale (un SHA-256 fait 64 caractères) —
        # l'événement « IPN rejeté » n'était jamais journalisé.
        _journaliser(
            paiement,
            EvenementPaiement.Type.IPN_REJETE,
            empreinte=(empreinte[:56] + ":hash"),
            motif="hash invalide",
        )
        return paiement, "hash_invalide", "Signature invalide."

    _, commande = _verrouiller(paiement.pk)
    if paiement.est_terminal:
        return paiement, "deja_traite", "Déjà traité (idempotent)."
    annonce = confirmer_facture(token)
    if annonce is None:
        return paiement, "facture_inconnue", "Facture inconnue du prestataire."
    statut = _verifier_et_payer(
        paiement,
        commande,
        statut_prestataire=annonce["statut"],
        montant_prestataire=annonce["total_amount"],
        recu_url=annonce["receipt_url"],
    )
    return paiement, "traite", statut


@transaction.atomic
def relire_prestataire(paiement_id):
    """Relecture serveur-à-serveur déclenchée par le back (RG-02) :
    appelée quand l'acheteur revient de la page PayDunya ou quand le
    frontend interroge le statut. Même sécurité que l'IPN, sans hash.
    """
    paiement, commande = _verrouiller(paiement_id)
    if paiement.est_terminal or paiement.mode == Paiement.ModePrestataire.SIMULATION:
        return paiement
    try:
        annonce = confirmer_facture(paiement.token_prestataire)
    except ErreurPrestataire as erreur:
        _journaliser(
            paiement,
            EvenementPaiement.Type.LECTURE,
            erreur=str(erreur)[:300],
        )
        return paiement
    if annonce is None:
        return paiement
    statut = _verifier_et_payer(
        paiement,
        commande,
        statut_prestataire=annonce["statut"],
        montant_prestataire=annonce["total_amount"],
        recu_url=annonce["receipt_url"],
    )
    _journaliser(paiement, EvenementPaiement.Type.LECTURE, resultat=statut)
    return paiement


@transaction.atomic
def confirmer_simulation(paiement_id, utilisateur, *, resultat):
    """Sandbox local : l'acheteur « paye » sans prestataire réel.

    Verrouillage triple (aucune porte vers la production) :
      - settings.PAYDUNYA["MODE"] == "simulation" sinon 403 ;
      - l'utilisateur doit être l'acheteur du paiement ;
      - le paiement ne doit pas être terminal.
    """
    from django.conf import settings

    if settings.PAYDUNYA["MODE"] != Paiement.ModePrestataire.SIMULATION:
        raise ValidationError(
            "La simulation n'est disponible qu'en mode sandbox local."
        )
    paiement = Paiement.objects.filter(pk=paiement_id, acheteur=utilisateur).first()
    if paiement is None:
        raise ValidationError("Paiement introuvable.")
    _, commande = _verrouiller(paiement.pk)
    if paiement.est_terminal:
        return paiement
    empreinte = f"simulation:{resultat}"
    if resultat == "succes":
        _marquer_payee(
            paiement,
            commande,
            statut_prestataire="completed",
        )
        _journaliser(
            paiement,
            EvenementPaiement.Type.SIMULATION,
            empreinte=empreinte,
            resultat="succes",
        )
    elif resultat == "echec":
        _marquer_echec(
            paiement,
            commande,
            type_evenement=EvenementPaiement.Type.ECHEC,
            statut_prestataire="cancelled",
            empreinte=empreinte,
        )
    else:
        raise ValidationError("Résultat de simulation inconnu.")
    return paiement
