# -*- coding: utf-8 -*-
"""
LOT 35 — Vérification du vendeur sur la page /vendeur redessinée
                (TanStack Query) — numéro vérifié + vendeur vérifié.
================================================================================

CONTEXTE
  La page /vendeur a été redessinée (lot 6 « TanStack Query ») : elle n'utilise
  plus les classes h-* mais des composants dédiés (@/components/vendeur/*) et
  des hooks (@/hooks/useAuth, @/hooks/useVendeur). Le bloc « Vérification du
  vendeur » du lot 34 visait l'ANCIENNE page : ses ancres n'existent plus dans
  la nouvelle, il ne peut donc pas s'appliquer à /vendeur.

  Le lot 35 répare exactement cela : il ajoute la vérification À LA NOUVELLE
  page, via un composant dédié — sans recréer un style (directive « pas de
  style ») : uniquement les utilitaires Tailwind déjà employés par la page
  (marine / sarcelle / bordure / texte-doux) et la BanniereErreur existante.

  Le lot 35 est AUTONOME : si le lot 34 n'a pas été appliqué, il pose d'abord
  tout son socle (backend + api.ts + page profil) ; s'il l'a déjà été, ce
  socle est reconnu et laissé inchangé.

PARTIE A — SOCLE (reprise idempotente du lot 34, marqueur « Lot 34 »)
  A1. SellerProfile.statut_demande (aucune/en_attente/acceptee/rejetee)
      + motif_rejet — la demande de vérification devient traçable ;
  A2. endpoints AUTHENTIFIÉS /auth/verifier-telephone/envoyer/ et /verifier/
      (l'OTP public /auth/otp/request+verify accepte un identifiant quelconque :
      n'importe qui connaissant un username pourrait vérifier le téléphone
      d'un autre compte — ces deux endpoints travaillent uniquement sur
      request.user) ; délai anti-abus de 60 s ; envoi « SMS » via
      envoyer_sms() (console en MVP, prestataire réel en Phase 2) ;
  A3. GET /auth/statut-verification/ — badges consolidés + explications
      (CDC §14 : « expliquer précisément ce que chaque badge signifie ») ;
  A4. GET+POST /auth/vendeur/verification/ — dépôt de la pièce
      (multipart : id_type + document, 5 Mo max) ;
  A5. GET+POST /auth/admin/demandes-verification/ — traitement par l'admin
      (valider_identite / valider_boutique / rejeter + motif) ;
  A6. actions Django admin rapides sur SellerProfile ;
  A7. numéro modifié dans PATCH /auth/me/ => is_phone_verified repasse à
      False (uniquement si le profil est éditable via l'API) ;
  A8. BoutiqueSerializer expose vendeur_telephone_verifie,
      vendeur_identite_verifiee, vendeur_boutique_controlee, vendeur_verifie
      (CDC §157 accueil « vendeurs vérifiés », §162 statut de vérification).

PARTIE B — PAGE VENDEUR REDRESSINÉE (marqueur « Lot 35 »)
  B1. NOUVEAU composant src/components/vendeur/PanneauVerification.tsx :
      les 3 niveaux avec badges et explications, statut de la demande
      (+ motif si rejetée), OTP du numéro EN DIRECT (envoi + saisie du code
      sans quitter la page), formulaire de dépôt (type de pièce + upload) ;
      requêtes TanStack Query — invalidate ['statut-verification'] et
      ['profil'] après succès ;
  B2. /vendeur : le composant est inséré aux DEUX états vendeur —
      avec boutique (juste après PanneauBoutique) et avant la création de
      boutique (le numéro et l'identité peuvent être confirmés d'abord).

Badge « vendeur vérifié » = téléphone ✓ + identité ✓ + boutique contrôlée ✓.

Idempotent, sauvegardes .bak_lot35 / .bak_lot34 (n'écrase jamais une
sauvegarde existante), auto-contrôles [OK]/[WARN]/[ECHEC], mode --check
(aucune modification).

Usage : python lot35_verification_page_vendeur.py            (racine monorepo)
        python lot35_verification_page_vendeur.py --check    (contrôles seuls)
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

MARQUEUR = "Lot 35"        # blocs propres au lot 35
MARQUEUR_34 = "Lot 34"     # socle repris du lot 34 (idempotent)

COMPTES = {"ok": 0, "warn": 0, "echec": 0, "repare": 0}
ECHECS = []


def ok(msg):
    COMPTES["ok"] += 1
    print("  [OK]     " + msg)


def warn(msg):
    COMPTES["warn"] += 1
    print("  [WARN]   " + msg)


def echec(msg):
    COMPTES["echec"] += 1
    ECHECS.append(msg)
    print("  [ECHEC]  " + msg)


def repare(msg):
    COMPTES["repare"] += 1
    print("  [REPARE] " + msg)


# ---------------------------------------------------------------------------
# Utilitaires fichiers (lecture utf-8-sig tolérante, écriture LF, backup unique)
# ---------------------------------------------------------------------------

def lire(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8-sig")


def ecrire(chemin: Path, contenu: str) -> None:
    chemin.write_text(contenu, encoding="utf-8", newline="\n")


def backup(chemin: Path) -> Path:
    """Sauvegarde .bak_lot35 unique (suffixe _1, _2… jamais écrasée)."""
    candidat = chemin.with_suffix(chemin.suffix + ".bak_lot35")
    numero = 1
    while candidat.exists():
        candidat = chemin.with_suffix(
            chemin.suffix + ".bak_lot35_" + str(numero)
        )
        numero += 1
    shutil.copy2(chemin, candidat)
    return candidat


def trouver_racine() -> Path:
    """Cherche la racine du monorepo (backend + frontend) autour du script."""
    candidats = [Path(__file__).resolve().parent, Path.cwd()]
    candidats += list(Path(__file__).resolve().parents)[:6]
    candidats += list(Path.cwd().resolve().parents)[:6]
    for candidat in candidats:
        if (
            (candidat / "backend" / "apps" / "accounts" / "models.py").is_file()
            and (candidat / "frontend" / "src" / "lib" / "api.ts").is_file()
        ):
            return candidat
    return None


def remplacer(contenu, ancien, nouveau, fichier, mode_check, chemin):
    """Remplace exactement UNE occurrence — échoue bruyamment sinon."""
    occurrences = contenu.count(ancien)
    if occurrences != 1:
        echec(
            fichier + " : ancre trouvée " + str(occurrences)
            + " fois (attendu 1) : " + ancien.strip().splitlines()[0][:60] + "…"
        )
        return None
    if mode_check:
        ok(fichier + " : ancre présente pour remplacement (check)")
        return contenu
    repare(fichier + " : remplacement appliqué — " + ancien.strip().splitlines()[0][:50] + "…")
    return contenu.replace(ancien, nouveau, 1)


def ajouter_si_absent(contenu, marqueur_local, bloc, fichier, mode_check):
    """Ajoute le bloc à la fin si le marqueur n'y est pas déjà."""
    if marqueur_local in contenu:
        ok(fichier + " : bloc déjà présent — inchangé")
        return contenu
    if mode_check:
        ok(fichier + " : bloc à ajouter (check)")
        return contenu
    if not contenu.endswith("\n"):
        contenu += "\n"
    repare(fichier + " : bloc ajouté")
    return contenu + bloc


def appliquer(chemin: Path, transformation, mode_check: bool) -> bool:
    """Applique une transformation(fichier, contenu) avec backup + écriture."""
    fichier = str(chemin.relative_to(RACINE))
    if not chemin.is_file():
        echec(fichier + " : fichier introuvable")
        return False
    contenu = lire(chemin)
    if mode_check:
        resultat = transformation(contenu, True)
        return resultat is not None
    resultat = transformation(contenu, False)
    if resultat is None or resultat == contenu:
        return True
    backup(chemin)
    ecrire(chemin, resultat)
    return True


def py_compile(chemin: Path) -> None:
    try:
        subprocess.run(
            [sys.executable, "-m", "py_compile", str(chemin)],
            check=True, capture_output=True,
        )
        ok(str(chemin.relative_to(RACINE)) + " : syntaxe Python valide")
    except subprocess.CalledProcessError:
        echec(str(chemin.relative_to(RACINE)) + " : ERREUR DE SYNTAXE")


RACINE = trouver_racine()
MODE_CHECK = "--check" in sys.argv

# ===========================================================================
# PARTIE A — SOCLE BACKEND (reprise idempotente du lot 34, marqueur « Lot 34 »)
# ===========================================================================

MODELS_ANCRE = """    is_identity_verified = models.BooleanField("Identité vérifiée", default=False)
    is_store_checked = models.BooleanField("Boutique contrôlée", default=False)
    created_at = models.DateTimeField(auto_now_add=True)"""

MODELS_NOUVEAU = """    is_identity_verified = models.BooleanField("Identité vérifiée", default=False)
    is_store_checked = models.BooleanField("Boutique contrôlée", default=False)

    # --- Lot 34 : demande de vérification vendeur (CDC §14) -------------------
    class StatutDemande(models.TextChoices):
        AUCUNE = "aucune", "Aucune demande"
        EN_ATTENTE = "en_attente", "En attente de validation"
        ACCEPTEE = "acceptee", "Acceptée"
        REJETEE = "rejetee", "Rejetée"

    statut_demande = models.CharField(
        "Statut de la demande",
        max_length=20,
        choices=StatutDemande.choices,
        default=StatutDemande.AUCUNE,
    )
    motif_rejet = models.TextField("Motif du rejet", blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)"""


def patch_models(contenu, mode_check):
    if MARQUEUR_34 in contenu:
        ok("models.py : champs statut_demande/motif_rejet déjà présents — inchangés")
        return contenu
    if mode_check:
        return remplacer(contenu, MODELS_ANCRE, MODELS_NOUVEAU, "models.py", True, None)
    nouveau = remplacer(contenu, MODELS_ANCRE, MODELS_NOUVEAU, "models.py", False, None)
    return nouveau


SERVICES_BLOC = '''

# --- Lot 34 : vérification plateforme (numéro + vendeur, CDC §14) ------------

COOLDOWN_OTP_SECONDES = 60


def envoyer_sms(numero, message):
    """Envoie un SMS via le prestataire configuré (point d'entrée unique).

    MVP : impression console — aucun prestataire SMS n'est branché tant que
    la Phase 2 n'est pas engagée. En production, brancher ICI le prestataire
    réel et ne plus jamais renvoyer le code dans la réponse HTTP.
    """
    print("[SMS] -> " + str(numero) + " : " + str(message))


def emettre_otp_profil(user):
    """Émet un OTP pour vérifier LE numéro du compte connecté (anti-abus).

    Différences avec emettre_otp() (flux public inscription/connexion) :
      - délai minimum de 60 s entre deux envois (anti-spam) ;
      - le code est aussi « envoyé » par SMS via envoyer_sms().
    """
    if user.otp_code and user.otp_expires_at:
        emission = user.otp_expires_at - timedelta(minutes=OTP_DUREE_MINUTES)
        if timezone.now() < emission + timedelta(seconds=COOLDOWN_OTP_SECONDES):
            raise ValidationError(
                "Un code vient d'être envoyé — patientez une minute avant de redemander."
            )
    code = emettre_otp(user)
    envoyer_sms(
        user.phone or user.username,
        "Hoolaare Shop : votre code de vérification est " + code
        + " (valable 10 minutes).",
    )
    return code


def statut_verification(user):
    """Statut consolidé des badges de vérification (CDC §14).

    Le CDC impose d'« expliquer précisément ce que chaque badge signifie » :
    chaque niveau renvoie donc verifie + libelle + explication.
    """
    profil_vendeur = None
    if user.role == "vendeur":
        profil_vendeur = SellerProfile.objects.filter(user=user).first()
    boutique = getattr(user, "store", None) if user.role == "vendeur" else None
    telephone_verifie = bool(user.is_phone_verified)
    identite_verifiee = bool(profil_vendeur and profil_vendeur.is_identity_verified)
    boutique_controlee = bool(profil_vendeur and profil_vendeur.is_store_checked)
    return {
        "role": user.role,
        "telephone": {
            "verifie": telephone_verifie,
            "libelle": "Téléphone vérifié" if telephone_verifie else "Téléphone non vérifié",
            "explication": (
                "Votre numéro a été confirmé par code OTP — il sert aux codes de "
                "remise des colis (OTP livraison) et aux alertes de commande."
                if telephone_verifie
                else "Vérifiez votre numéro par code OTP : il servira à la remise des colis et aux alertes."
            ),
        },
        "identite": {
            "verifie": identite_verifiee,
            "libelle": "Identité vérifiée" if identite_verifiee else "Identité non vérifiée",
            "explication": "Une pièce d'identité (CNI, passeport ou registre de commerce) a été déposée puis contrôlée par l'administration.",
        },
        "boutique_controlee": {
            "verifie": boutique_controlee,
            "libelle": "Boutique contrôlée" if boutique_controlee else "Boutique non contrôlée",
            "explication": "L'administration a contrôlé la boutique : articles, localisation et conformité aux règles de la place de marché.",
        },
        "vendeur_verifie": telephone_verifie and identite_verifiee and boutique_controlee,
        "statut_demande": profil_vendeur.statut_demande if profil_vendeur else "aucune",
        "motif_rejet": (profil_vendeur.motif_rejet or "") if profil_vendeur else "",
        "id_type": (profil_vendeur.id_type or "") if profil_vendeur else "",
        "a_document": bool(profil_vendeur and bool(profil_vendeur.id_document)),
        "boutique_statut": boutique.statut if boutique else None,
        "boutique_nom": boutique.name if boutique else "",
    }


def soumettre_demande_verification(user, *, id_type, document):
    """Dépôt de la demande de vérification vendeur (niveau 2 : identité)."""
    if user.role != "vendeur":
        raise ValidationError(
            "Seuls les comptes vendeurs peuvent déposer une demande de vérification."
        )
    if not (id_type or "").strip():
        raise ValidationError(
            "Indiquez le type de pièce (CNI, passeport, registre de commerce…)."
        )
    if document is None:
        raise ValidationError("Joignez la pièce justificative (image ou PDF, 5 Mo max).")
    profil_vendeur, _ = SellerProfile.objects.get_or_create(user=user)
    profil_vendeur.id_type = id_type.strip()[:30]
    profil_vendeur.id_document = document
    profil_vendeur.statut_demande = SellerProfile.StatutDemande.EN_ATTENTE
    profil_vendeur.motif_rejet = ""
    profil_vendeur.save()
    return profil_vendeur


def decision_verification(profil_vendeur, action, motif=""):
    """Décision d'administration sur une demande de vérification.

    action ∈ {"valider_identite", "valider_boutique", "rejeter"} :
      - valider_identite -> badge niveau 2 (SellerProfile.is_identity_verified) ;
      - valider_boutique -> badge niveau 3 (is_store_checked) et, si la
        boutique existe, son statut passe à « vérifiée » (affichage public) ;
      - rejeter          -> demande rejetée + motif renvoyé au vendeur.
    """
    from apps.stores.models import Store  # import tardif : évite tout cycle

    action = (action or "").strip()
    if action == "valider_identite":
        profil_vendeur.is_identity_verified = True
        profil_vendeur.statut_demande = SellerProfile.StatutDemande.ACCEPTEE
        profil_vendeur.save()
    elif action == "valider_boutique":
        profil_vendeur.is_store_checked = True
        profil_vendeur.save()
        boutique = getattr(profil_vendeur.user, "store", None)
        if boutique is not None and boutique.statut == Store.Statut.EN_ATTENTE:
            boutique.statut = Store.Statut.VERIFIEE
            boutique.save(update_fields=["statut", "updated_at"])
    elif action == "rejeter":
        if not (motif or "").strip():
            raise ValidationError(
                "Indiquez le motif du rejet — le vendeur verra ce motif."
            )
        profil_vendeur.statut_demande = SellerProfile.StatutDemande.REJETEE
        profil_vendeur.motif_rejet = motif.strip()
        profil_vendeur.save()
    else:
        raise ValueError("Action inconnue : " + str(action))
    return profil_vendeur
'''


def patch_services(contenu, mode_check):
    return ajouter_si_absent(contenu, "# --- Lot 34 : vérification plateforme", SERVICES_BLOC, "services.py", mode_check)


SERIALIZEURS_ANCRE = """    def validate_email(self, value):
        return (value or "").strip().lower()"""

SERIALIZEURS_UPDATE = """    def validate_email(self, value):
        return (value or "").strip().lower()

    # --- Lot 34 : numéro modifié => téléphone redevient « non vérifié » ------
    def update(self, instance, validated_data):
        nouveau_numero = validated_data.get("phone")
        if nouveau_numero is not None and nouveau_numero != instance.phone:
            instance.is_phone_verified = False
            instance.otp_code = ""
            instance.otp_expires_at = None
        return super().update(instance, validated_data)"""

SERIALIZEURS_BLOC = '''

# --- Lot 34 : demande de vérification vendeur (CDC §14) ----------------------

TYPES_PIECE = ("CNI", "Passeport", "Registre de commerce", "Autre")


class DemandeVerificationSerializer(serializers.Serializer):
    """Dépôt de la demande de vérification vendeur (multipart/form-data)."""

    id_type = serializers.ChoiceField(choices=[(t, t) for t in TYPES_PIECE])
    id_document = serializers.FileField()

    def validate_id_document(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Pièce trop volumineuse (max 5 Mo).")
        if value.size == 0:
            raise serializers.ValidationError("Fichier vide.")
        return value
'''


def patch_serializers(contenu, mode_check):
    if MARQUEUR_34 not in contenu:
        if "MonProfilSerializer" in contenu:
            # Profil éditable via PATCH /auth/me/ : l'invalidation du numéro
            # modifié est REQUISE — ancre manquante = problème à corriger.
            if mode_check:
                remplacer(contenu, SERIALIZEURS_ANCRE, SERIALIZEURS_UPDATE, "serializers.py", True, None)
            else:
                contenu = remplacer(contenu, SERIALIZEURS_ANCRE, SERIALIZEURS_UPDATE, "serializers.py", False, None)
        else:
            # État sans profil éditable (pas de PATCH /auth/me/) : le numéro
            # ne peut pas changer via l'API, l'invalidation n'est pas requise.
            warn(
                "serializers.py : profil non éditable via l'API (pas de "
                "MonProfilSerializer) — invalidation du numéro modifié non requise ici"
            )
    else:
        ok("serializers.py : update() téléphone déjà présent")
    return ajouter_si_absent(contenu, "# --- Lot 34 : demande de vérification vendeur", SERIALIZEURS_BLOC, "serializers.py", mode_check)


PERMISSIONS_BLOC = '''

# --- Lot 34 : administration de la plateforme --------------------------------

class EstAdministrateur(BasePermission):
    """Staff Django OU compte au rôle « admin » (traitement des vérifications)."""

    message = "Réservé aux administrateurs de la plateforme."

    def has_permission(self, request, view):
        utilisateur = request.user
        return bool(
            utilisateur
            and utilisateur.is_authenticated
            and (utilisateur.is_staff or utilisateur.role == "admin")
        )
'''


def patch_permissions(contenu, mode_check):
    return ajouter_si_absent(contenu, "# --- Lot 34 : administration de la plateforme", PERMISSIONS_BLOC, "permissions.py", mode_check)


VIEWS_IMPORT_SERVICES = "from ..services import emettre_otp, trouver_utilisateur, verifier_otp"
VIEWS_IMPORT_SERVICES_NOUVEAU = """from ..services import (  # noqa: F401 — Lot 34 : vérification plateforme
    decision_verification,
    emettre_otp,
    emettre_otp_profil,
    soumettre_demande_verification,
    statut_verification,
    trouver_utilisateur,
    verifier_otp,
)"""

VIEWS_BLOC = '''

# --- Lot 34 : vérification plateforme (CDC §14) ------------------------------

from ..permissions import EstAdministrateur
from ..serializers import DemandeVerificationSerializer


class EnvoyerCodeTelephoneView(APIView):
    """POST /auth/verifier-telephone/envoyer/ — OTP pour le numéro connecté.

    Contrairement à /auth/otp/request/ (flux public inscription/connexion),
    ce endpoint authentifié n'accepte JAMAIS d'identifiant : le code part
    uniquement vers le compte connecté — impossible de vérifier le téléphone
    de quelqu'un d'autre.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not (request.user.phone or "").strip():
            return Response(
                {"detail": "Renseignez d'abord votre numéro de téléphone."},
                status=400,
            )
        try:
            code = emettre_otp_profil(request.user)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=429)
        reponse = {"detail": "Code envoyé par SMS, valable 10 minutes."}
        if settings.DEBUG:
            reponse["code_dev"] = code  # uniquement en développement
        return Response(reponse)


class VerifierCodeTelephoneView(APIView):
    """POST /auth/verifier-telephone/verifier/ — confirme le code (connecté)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = (request.data.get("code") or "").strip()
        try:
            verifier_otp(request.user, code)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response({"detail": "Téléphone vérifié.", "is_phone_verified": True})


class StatutVerificationView(APIView):
    """GET /auth/statut-verification/ — badges consolidés du compte connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(statut_verification(request.user))


class DemandeVerificationVendeurView(APIView):
    """GET/POST /auth/vendeur/verification/ — demande de vérification vendeur.

    POST (multipart/form-data) : id_type ∈ {CNI, Passeport, Registre de
    commerce, Autre} + id_document (image ou PDF, 5 Mo max).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(statut_verification(request.user))

    def post(self, request):
        if request.user.role != "vendeur":
            return Response(
                {
                    "detail": "Seuls les comptes vendeurs peuvent déposer une "
                    "demande de vérification."
                },
                status=403,
            )
        serializer = DemandeVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            soumettre_demande_verification(
                request.user,
                id_type=serializer.validated_data["id_type"],
                document=serializer.validated_data["id_document"],
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response(statut_verification(request.user), status=201)


class AdminDemandesVerificationView(APIView):
    """GET/POST /auth/admin/demandes-verification/ — traitement par l'admin.

    GET  : liste des demandes en attente de validation.
    POST : {"vendeur_id": <id>,
            "action": "valider_identite" | "valider_boutique" | "rejeter",
            "motif": "…"} (motif obligatoire pour un rejet).
    """

    permission_classes = [EstAdministrateur]

    def get(self, request):
        demandes = []
        en_attente = SellerProfile.objects.filter(
            statut_demande=SellerProfile.StatutDemande.EN_ATTENTE
        ).select_related("user")
        for profil_vendeur in en_attente:
            boutique = getattr(profil_vendeur.user, "store", None)
            demandes.append(
                {
                    "vendeur_id": profil_vendeur.user_id,
                    "username": profil_vendeur.user.username,
                    "id_type": profil_vendeur.id_type,
                    "a_document": bool(profil_vendeur.id_document),
                    "telephone_verifie": profil_vendeur.user.is_phone_verified,
                    "boutique": boutique.name if boutique else "",
                }
            )
        return Response({"demandes": demandes})

    def post(self, request):
        vendeur_id = request.data.get("vendeur_id")
        action = (request.data.get("action") or "").strip()
        motif = (request.data.get("motif") or "").strip()
        profil_vendeur = SellerProfile.objects.filter(user_id=vendeur_id).first()
        if profil_vendeur is None:
            return Response({"detail": "Profil vendeur introuvable."}, status=404)
        try:
            decision_verification(profil_vendeur, action, motif)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        except ValueError as erreur:
            return Response({"detail": str(erreur)}, status=400)
        return Response(
            {
                "detail": "Décision appliquée.",
                "statut": statut_verification(profil_vendeur.user),
            }
        )
'''


def patch_views(contenu, mode_check):
    if MARQUEUR_34 not in contenu:
        # Import des modèles : deux états possibles du projet.
        if "from ..models import Adresse, User" in contenu:
            ancien = "from ..models import Adresse, User"
            nouveau = "from ..models import Adresse, SellerProfile, User  # SellerProfile : Lot 34"
        elif "from ..models import User" in contenu:
            ancien = "from ..models import User"
            nouveau = "from ..models import SellerProfile, User  # SellerProfile : Lot 34"
        else:
            ancien = nouveau = None
        if ancien is None:
            echec("api/views.py : import des modèles introuvable (…from ..models import …)")
        elif mode_check:
            remplacer(contenu, ancien, nouveau, "api/views.py (import modèles)", True, None)
        else:
            contenu = remplacer(contenu, ancien, nouveau, "api/views.py (import modèles)", False, None)
        # Import des services (identique dans tous les états).
        if VIEWS_IMPORT_SERVICES not in contenu:
            echec("api/views.py : import des services introuvable")
        elif mode_check:
            remplacer(contenu, VIEWS_IMPORT_SERVICES, VIEWS_IMPORT_SERVICES_NOUVEAU, "api/views.py (import services)", True, None)
        else:
            contenu = remplacer(contenu, VIEWS_IMPORT_SERVICES, VIEWS_IMPORT_SERVICES_NOUVEAU, "api/views.py (import services)", False, None)
    else:
        ok("api/views.py : imports Lot 34 déjà présents")
    return ajouter_si_absent(contenu, "# --- Lot 34 : vérification plateforme (CDC §14)", VIEWS_BLOC, "api/views.py", mode_check)


URLS_BLOC = '''

# --- Lot 34 : vérification plateforme (CDC §14) ------------------------------
urlpatterns += [
    path(
        "verifier-telephone/envoyer/",
        views.EnvoyerCodeTelephoneView.as_view(),
        name="verifier-telephone-envoyer",
    ),
    path(
        "verifier-telephone/verifier/",
        views.VerifierCodeTelephoneView.as_view(),
        name="verifier-telephone-verifier",
    ),
    path("statut-verification/", views.StatutVerificationView.as_view(), name="statut-verification"),
    path("vendeur/verification/", views.DemandeVerificationVendeurView.as_view(), name="vendeur-verification"),
    path(
        "admin/demandes-verification/",
        views.AdminDemandesVerificationView.as_view(),
        name="admin-demandes-verification",
    ),
]
'''


def patch_urls(contenu, mode_check):
    return ajouter_si_absent(contenu, "# --- Lot 34 : vérification plateforme", URLS_BLOC, "api/urls.py", mode_check)


ADMIN_IMPORT_ANCRE = "from apps.accounts.models import SellerProfile, User"
ADMIN_IMPORT_NOUVEAU = (
    "from apps.accounts.models import SellerProfile, User\n"
    "from apps.accounts.services import decision_verification  # Lot 34"
)
ADMIN_LIST_ANCRE = """    list_display = (
        "user", "id_type", "is_identity_verified", "is_store_checked", "created_at",
    )"""
ADMIN_LIST_NOUVEAU = """    list_display = (
        "user", "id_type", "statut_demande", "is_identity_verified", "is_store_checked",
        "created_at",
    )"""
ADMIN_ACTIONS_ANCRE = '    search_fields = ("user__username", "id_type")'
ADMIN_ACTIONS_NOUVEAU = '''    search_fields = ("user__username", "id_type")

    # --- Lot 34 : décisions rapides sur les demandes de vérification ----------
    actions = ["valider_identite", "valider_boutique", "rejeter_demandes"]

    @admin.action(description="Valider l'identité du vendeur (badge niveau 2)")
    def valider_identite(self, request, queryset):
        for profil in queryset:
            decision_verification(profil, "valider_identite")
        self.message_user(request, "Identités validées — badge niveau 2 attribué.")

    @admin.action(description="Marquer la boutique contrôlée (badge niveau 3)")
    def valider_boutique(self, request, queryset):
        for profil in queryset:
            decision_verification(profil, "valider_boutique")
        self.message_user(
            request, "Boutiques contrôlées — statut « vérifiée » appliqué si créée."
        )

    @admin.action(description="Rejeter la demande (motif par défaut)")
    def rejeter_demandes(self, request, queryset):
        for profil in queryset:
            decision_verification(
                profil, "rejeter", "Pièce non conforme — redéposez une demande."
            )
        self.message_user(request, "Demandes rejetées (motif par défaut).")'''


def patch_admin(contenu, mode_check):
    if MARQUEUR_34 not in contenu:
        if mode_check:
            remplacer(contenu, ADMIN_IMPORT_ANCRE, ADMIN_IMPORT_NOUVEAU, "admin.py", True, None)
            remplacer(contenu, ADMIN_LIST_ANCRE, ADMIN_LIST_NOUVEAU, "admin.py", True, None)
            remplacer(contenu, ADMIN_ACTIONS_ANCRE, ADMIN_ACTIONS_NOUVEAU, "admin.py", True, None)
            return contenu
        contenu = remplacer(contenu, ADMIN_IMPORT_ANCRE, ADMIN_IMPORT_NOUVEAU, "admin.py", False, None)
        contenu = remplacer(contenu, ADMIN_LIST_ANCRE, ADMIN_LIST_NOUVEAU, "admin.py", False, None)
        contenu = remplacer(contenu, ADMIN_ACTIONS_ANCRE, ADMIN_ACTIONS_NOUVEAU, "admin.py", False, None)
        repare("admin.py : actions de vérification branchées")
        return contenu
    ok("admin.py : actions Lot 34 déjà présentes")
    return contenu


# BoutiqueSerializer : patch CHIRURGICAL (jamais de réécriture complète — le
# fichier peut avoir évolué avec d'autres lots). Trois ancres indépendantes.

STORES_ANCRE_CLASSE = """class BoutiqueSerializer(serializers.ModelSerializer):
    vendeur = serializers.CharField(source="seller.username", read_only=True)"""
STORES_CLASSE_NOUVEAU = """class BoutiqueSerializer(serializers.ModelSerializer):
    vendeur = serializers.CharField(source="seller.username", read_only=True)

    # --- Lot 34 : badges de vérification du vendeur (CDC §157, §162) ---------
    vendeur_telephone_verifie = serializers.SerializerMethodField()
    vendeur_identite_verifiee = serializers.SerializerMethodField()
    vendeur_boutique_controlee = serializers.SerializerMethodField()
    vendeur_verifie = serializers.SerializerMethodField()"""

STORES_ANCRE_FIELDS = """        fields = (
            "id", "name", "slug", "description", "phone", "location",
            "logo", "banner", "statut", "is_active", "vendeur", "created_at",
        )"""
STORES_FIELDS_NOUVEAU = """        fields = (
            "id", "name", "slug", "description", "phone", "location",
            "logo", "banner", "statut", "is_active", "vendeur", "created_at",
            "vendeur_telephone_verifie", "vendeur_identite_verifiee",
            "vendeur_boutique_controlee", "vendeur_verifie",
        )"""

STORES_ANCRE_RO = '        read_only_fields = ("id", "slug", "statut", "is_active", "vendeur", "created_at")'
STORES_RO_NOUVEAU = """        read_only_fields = (
            "id", "slug", "statut", "is_active", "vendeur", "created_at",
            "vendeur_telephone_verifie", "vendeur_identite_verifiee",
            "vendeur_boutique_controlee", "vendeur_verifie",
        )

    def _profil_vendeur(self, objet):
        return getattr(objet.seller, "seller_profile", None)

    def get_vendeur_telephone_verifie(self, objet):
        return bool(objet.seller.is_phone_verified)

    def get_vendeur_identite_verifiee(self, objet):
        profil = self._profil_vendeur(objet)
        return bool(profil and profil.is_identity_verified)

    def get_vendeur_boutique_controlee(self, objet):
        profil = self._profil_vendeur(objet)
        return bool(profil and profil.is_store_checked)

    def get_vendeur_verifie(self, objet):
        profil = self._profil_vendeur(objet)
        return bool(
            objet.seller.is_phone_verified
            and profil
            and profil.is_identity_verified
            and profil.is_store_checked
        )"""


def patch_stores_serializers(contenu, mode_check):
    if "vendeur_verifie" in contenu:
        ok("stores/serializers.py : badges vendeur déjà exposés — inchangé")
        return contenu
    if "class BoutiqueSerializer" not in contenu:
        warn("stores/serializers.py : BoutiqueSerializer introuvable — badges publics non ajoutés")
        return contenu
    echecs_locaux = []
    if mode_check:
        for nom, ancre in (("classe", STORES_ANCRE_CLASSE), ("fields", STORES_ANCRE_FIELDS), ("read_only", STORES_ANCRE_RO)):
            if contenu.count(ancre) != 1:
                echecs_locaux.append(nom)
        if echecs_locaux:
            warn(
                "stores/serializers.py : ancres d'origine incomplètes ("
                + ", ".join(echecs_locaux)
                + ") — badges publics non ajoutés automatiquement"
            )
        else:
            ok("stores/serializers.py : 3 ancres présentes (check)")
        return contenu
    nouveau = contenu
    for ancien, remplacement, nom in (
        (STORES_ANCRE_CLASSE, STORES_CLASSE_NOUVEAU, "classe"),
        (STORES_ANCRE_FIELDS, STORES_FIELDS_NOUVEAU, "fields"),
        (STORES_ANCRE_RO, STORES_RO_NOUVEAU, "read_only"),
    ):
        if nouveau.count(ancien) != 1:
            warn("stores/serializers.py : ancre " + nom + " absente — badges publics incomplets")
            return nouveau
        nouveau = nouveau.replace(ancien, remplacement, 1)
    repare("stores/serializers.py : badges vendeur exposés (téléphone/identité/boutique/vendeur vérifié)")
    return nouveau

# ===========================================================================
# PARTIE A(suite) — SOCLE FRONTEND (reprise idempotente du lot 34)
# ===========================================================================

API_TS_BLOC = '''

// --- Lot 34 : vérification plateforme (numéro + vendeur) ---------------------

export interface NiveauVerification {
  verifie: boolean;
  libelle: string;
  explication: string;
}

export interface StatutVerification {
  role: string;
  telephone: NiveauVerification;
  identite: NiveauVerification;
  boutique_controlee: NiveauVerification;
  vendeur_verifie: boolean;
  statut_demande: string;
  motif_rejet: string;
  id_type: string;
  a_document: boolean;
  boutique_statut: string | null;
  boutique_nom: string;
}

// Code OTP pour SON propre numéro (endpoint authentifié — Lot 34).
export async function envoyerCodeTelephone(): Promise<{ detail: string; code_dev?: string }> {
  return apiJson<{ detail: string; code_dev?: string }>(
    "/auth/verifier-telephone/envoyer/",
    { method: "POST" }
  );
}

export async function verifierCodeTelephone(code: string): Promise<string> {
  const donnees = await apiJson<{ detail: string }>(
    "/auth/verifier-telephone/verifier/",
    { method: "POST", body: JSON.stringify({ code: code }) }
  );
  return donnees.detail;
}

export async function statutVerification(): Promise<StatutVerification> {
  return apiJson<StatutVerification>("/auth/statut-verification/");
}

// Dépôt de la demande de vérification vendeur (multipart : pièce justificative).
export async function demanderVerificationVendeur(
  idType: string,
  fichier: File
): Promise<StatutVerification> {
  const formulaire = new FormData();
  formulaire.append("id_type", idType);
  formulaire.append("id_document", fichier);
  return apiJson<StatutVerification>("/auth/vendeur/verification/", {
    method: "POST",
    body: formulaire,
  });
}
'''


def patch_api_ts(contenu, mode_check):
    return ajouter_si_absent(contenu, "// --- Lot 34 : vérification plateforme", API_TS_BLOC, "lib/api.ts", mode_check)


PROFIL_IMPORT_ANCRE = """import {
  ErreurApi,
  Utilisateur,
  apiFetch,
  demanderOtp,
  effacerTokens,
  profil,
  verifierOtp,
} from "../../lib/api";"""

PROFIL_IMPORT_NOUVEAU = """import {
  ErreurApi,
  StatutVerification,
  Utilisateur,
  apiFetch,
  effacerTokens,
  envoyerCodeTelephone,
  profil,
  statutVerification,
  verifierCodeTelephone,
} from "../../lib/api";"""

PROFIL_ETAT_ANCRE = "  const [otpEnCours, setOtpEnCours] = useState(false);"
PROFIL_ETAT_NOUVEAU = """  const [otpEnCours, setOtpEnCours] = useState(false);

  // Lot 34 : badges de vérification vendeur (téléphone / identité / boutique)
  const [statutVerif, setStatutVerif] = useState<StatutVerification | null>(null);"""

PROFIL_CHARGER_ANCRE = """      const reponse = await apiFetch("/auth/adresses/");
      if (reponse.ok) setAdresses((await reponse.json()) as Adresse[]);
      setEtat("pret");
      return true;"""

PROFIL_CHARGER_NOUVEAU = """      const reponse = await apiFetch("/auth/adresses/");
      if (reponse.ok) setAdresses((await reponse.json()) as Adresse[]);
      if (u.role === "vendeur") {
        try {
          setStatutVerif(await statutVerification());
        } catch {
          setStatutVerif(null);
        }
      } else {
        setStatutVerif(null);
      }
      setEtat("pret");
      return true;"""

PROFIL_OTP_DEMANDE_ANCRE = "      const donnees = await demanderOtp(u.username);"
PROFIL_OTP_DEMANDE_NOUVEAU = "      const donnees = await envoyerCodeTelephone();"
PROFIL_OTP_VERIF_ANCRE = "      const message = await verifierOtp(u.username, codeOtp);"
PROFIL_OTP_VERIF_NOUVEAU = "      const message = await verifierCodeTelephone(codeOtp);"

PROFIL_CRITERES_ANCRE = """  const criteres = [
    { nom: "Téléphone vérifié", ok: u.is_phone_verified },
    { nom: "Adresse de livraison", ok: adresses.length > 0 },
    { nom: "E-mail renseigné", ok: Boolean((u.email || "").trim()) },
  ];"""

PROFIL_CRITERES_NOUVEAU = """  const criteres = [
    { nom: "Téléphone vérifié", ok: u.is_phone_verified },
    { nom: "Adresse de livraison", ok: adresses.length > 0 },
    { nom: "E-mail renseigné", ok: Boolean((u.email || "").trim()) },
  ];
  if (u.role === "vendeur" && statutVerif) {
    criteres.push(
      { nom: "Identité vérifiée", ok: statutVerif.identite.verifie },
      { nom: "Boutique contrôlée", ok: statutVerif.boutique_controlee.verifie }
    );
  }"""

PROFIL_CHIP_ANCRE = """                <span className="hp31-chip">
                  <Icone nom="coche" taille={14} /> Compte actif
                </span>"""

PROFIL_CHIP_NOUVEAU = """                <span className="hp31-chip">
                  <Icone nom="coche" taille={14} /> Compte actif
                </span>
                {u.role === "vendeur" && statutVerif ? (
                  <span
                    className={"hp31-chip" + (statutVerif.vendeur_verifie ? "" : " hp31-chip-attention")}
                  >
                    <Icone nom="bouclier" taille={14} />
                    {statutVerif.vendeur_verifie
                      ? "Vendeur vérifié"
                      : "Vendeur en cours de vérification"}
                  </span>
                ) : null}"""

PROFIL_PATCHES = [
    ("imports", PROFIL_IMPORT_ANCRE, PROFIL_IMPORT_NOUVEAU),
    ("états", PROFIL_ETAT_ANCRE, PROFIL_ETAT_NOUVEAU),
    ("chargement statut", PROFIL_CHARGER_ANCRE, PROFIL_CHARGER_NOUVEAU),
    ("OTP : demande", PROFIL_OTP_DEMANDE_ANCRE, PROFIL_OTP_DEMANDE_NOUVEAU),
    ("OTP : vérification", PROFIL_OTP_VERIF_ANCRE, PROFIL_OTP_VERIF_NOUVEAU),
    ("critères vendeur", PROFIL_CRITERES_ANCRE, PROFIL_CRITERES_NOUVEAU),
    ("chip vendeur", PROFIL_CHIP_ANCRE, PROFIL_CHIP_NOUVEAU),
]


def patch_profile_page(contenu, mode_check):
    """Patch profil — TOLÉRANT : si les ancres ont bougé, simple [WARN]."""
    if MARQUEUR_34 in contenu:
        ok("profile/page.tsx : patchs vérification déjà présents — inchangés")
        return contenu
    manquants = []
    for nom, ancien, _ in PROFIL_PATCHES:
        nombre = contenu.count(ancien)
        if nombre != 1:
            manquants.append(nom + " (" + str(nombre) + ")")
    if manquants:
        warn(
            "profile/page.tsx : ancres absentes [" + ", ".join(manquants)
            + "] — patch profil ignoré (la vérification reste accessible sur /vendeur)"
        )
        return contenu
    if mode_check:
        ok("profile/page.tsx : les 7 ancres sont présentes (check)")
        return contenu
    for nom, ancien, nouveau in PROFIL_PATCHES:
        contenu = contenu.replace(ancien, nouveau, 1)
    repare("profile/page.tsx : OTP authentifié + badges vendeur (chips + critères)")
    return contenu


# ===========================================================================
# PARTIE B — PAGE VENDEUR REDRESSINÉE (marqueur « Lot 35 »)
# ===========================================================================

PANNEAU_VERIFICATION_TSX = r'''"use client";

// Lot 35 — panneau « Vérification du vendeur » pour la page /vendeur
// (redessinée avec TanStack Query). Consomme les endpoints du lot 34 :
//   GET  /auth/statut-verification/          — badges consolidés + explications ;
//   POST /auth/verifier-telephone/envoyer/   — code OTP du numéro (60 s anti-abus) ;
//   POST /auth/verifier-telephone/verifier/  — confirmation du code ;
//   POST /auth/vendeur/verification/         — dépôt de la pièce (multipart).
// Aucun nouveau style (directive « pas de style ») : uniquement les utilitaires
// Tailwind déjà employés par la page (marine / sarcelle / bordure /
// texte-doux) et la BanniereErreur existante.

import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  demanderVerificationVendeur,
  envoyerCodeTelephone,
  statutVerification,
  verifierCodeTelephone,
} from "@/lib/api";
import type { StatutVerification } from "@/lib/api";
import { BanniereErreur } from "@/components/auth/Champ";

const TYPES_PIECE = ["CNI", "Passeport", "Registre de commerce", "Autre"];

const LIBELLES_BOUTIQUE: Record<string, string> = {
  en_attente: "En attente de validation",
  verifiee: "Vérifiée",
  rejetee: "Rejetée",
  suspendue: "Suspendue",
};

const LIBELLES_DEMANDE: Record<string, string> = {
  aucune: "Aucune demande",
  en_attente: "En attente de validation",
  acceptee: "Acceptée",
  rejetee: "Rejetée",
};

function Coche() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2.4}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-3.5 w-3.5"
      aria-hidden="true"
    >
      <path d="M4.5 12.75l6 6 9-13.5" />
    </svg>
  );
}

function Pastille({
  variante,
  children,
}: {
  variante: "ok" | "attente";
  children: ReactNode;
}) {
  if (variante === "ok") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-sarcelle-50 px-3 py-1 text-xs font-bold text-sarcelle-700">
        <Coche />
        {children}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
      {children}
    </span>
  );
}

export default function PanneauVerification() {
  const client = useQueryClient();

  const statutQ = useQuery({
    queryKey: ["statut-verification"],
    queryFn: statutVerification,
    retry: false,
  });

  const [code, setCode] = useState("");
  const [codeEnvoye, setCodeEnvoye] = useState(false);
  const [noteDev, setNoteDev] = useState("");
  const [message, setMessage] = useState("");
  const [erreur, setErreur] = useState("");
  const [typePiece, setTypePiece] = useState("CNI");
  const [fichier, setFichier] = useState<File | null>(null);
  const [jetonFichier, setJetonFichier] = useState(0);

  const envoyerCode = useMutation({
    mutationFn: envoyerCodeTelephone,
    onSuccess: (donnees) => {
      setErreur("");
      setMessage("Code envoyé par SMS — saisis-le ci-dessous (valable 10 minutes).");
      setNoteDev(donnees.code_dev ?? "");
      setCodeEnvoye(true);
    },
    onError: (err) => {
      setMessage("");
      setErreur(err instanceof Error ? err.message : "Échec de l'envoi du code.");
    },
  });

  const confirmerCode = useMutation({
    mutationFn: () => verifierCodeTelephone(code),
    onSuccess: () => {
      setErreur("");
      setMessage("Numéro vérifié — merci !");
      setCode("");
      setNoteDev("");
      setCodeEnvoye(false);
      client.invalidateQueries({ queryKey: ["statut-verification"] });
      client.invalidateQueries({ queryKey: ["profil"] });
    },
    onError: (err) => {
      setMessage("");
      setErreur(err instanceof Error ? err.message : "Code refusé.");
    },
  });

  const deposerDemande = useMutation({
    mutationFn: () => {
      if (!fichier) {
        throw new Error("Choisis ta pièce justificative (image ou PDF, 5 Mo max).");
      }
      return demanderVerificationVendeur(typePiece, fichier);
    },
    onSuccess: (donnees) => {
      setErreur("");
      setMessage(
        "Demande envoyée — l'équipe va contrôler ta pièce. La décision apparaîtra ici."
      );
      setFichier(null);
      setJetonFichier((n) => n + 1);
      client.setQueryData<StatutVerification>(["statut-verification"], donnees);
    },
    onError: (err) => {
      setMessage("");
      setErreur(err instanceof Error ? err.message : "Échec de l'envoi de la demande.");
    },
  });

  if (statutQ.isPending) {
    return (
      <section
        className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
        aria-hidden="true"
      >
        <div className="h-6 w-56 animate-pulse rounded-xl bg-marine-50" />
        <div className="mt-4 h-20 animate-pulse rounded-2xl bg-marine-50" />
      </section>
    );
  }

  // Visiteur, compte non vendeur ou backend éteint : le panneau s'efface.
  if (statutQ.isError || !statutQ.data || statutQ.data.role !== "vendeur") {
    return null;
  }

  const statut = statutQ.data;
  const telephoneOk = statut.telephone.verifie;
  const identiteOk = statut.identite.verifie;
  const boutiqueOk = statut.boutique_controlee.verifie;

  return (
    <section className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-extrabold text-marine-900">
          Vérification du vendeur
        </h2>
        {statut.vendeur_verifie ? (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-sarcelle-600 px-3 py-1 text-xs font-bold text-white">
            <Coche /> Vendeur vérifié
          </span>
        ) : statut.statut_demande === "en_attente" ? (
          <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
            Vérification en cours
          </span>
        ) : (
          <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
            Vendeur non vérifié
          </span>
        )}
      </div>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Trois niveaux, expliqués : le badge public « vendeur vérifié » exige les
        trois — il rassure les acheteurs et débloque l&apos;insigne « Vérifiée »
        sur ta boutique.
      </p>

      {message ? (
        <div className="mt-4 rounded-2xl bg-sarcelle-50 p-4 text-sm font-medium text-sarcelle-800">
          {message}
        </div>
      ) : null}
      {erreur ? (
        <div className="mt-4">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}
      {statut.statut_demande === "rejetee" && statut.motif_rejet ? (
        <div className="mt-4 rounded-2xl border border-bordure bg-marine-50 p-4 text-sm text-marine-700">
          <span className="font-bold">Demande rejetée — {statut.motif_rejet}</span>
          <span className="mt-1 block text-xs">
            Corrige le point indiqué puis redépose ta pièce ci-dessous.
          </span>
        </div>
      ) : null}

      <div className="mt-5 space-y-4">
        {/* 1. Numéro de téléphone — vérification OTP en direct */}
        <div className="rounded-2xl border border-bordure p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <p className="text-sm font-bold text-marine-900">
                  1. Numéro de téléphone
                </p>
                {telephoneOk ? (
                  <Pastille variante="ok">Vérifié</Pastille>
                ) : (
                  <Pastille variante="attente">Non vérifié</Pastille>
                )}
              </div>
              <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                {statut.telephone.explication}
              </p>
            </div>
            {!telephoneOk && !codeEnvoye ? (
              <button
                type="button"
                onClick={() => envoyerCode.mutate()}
                disabled={envoyerCode.isPending}
                className="shrink-0 rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {envoyerCode.isPending ? "Envoi…" : "Recevoir le code"}
              </button>
            ) : null}
          </div>
          {codeEnvoye ? (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <input
                inputMode="numeric"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                placeholder="Code à 6 chiffres"
                className="w-40 rounded-xl border border-bordure bg-white px-3 py-2 text-center text-sm font-bold tracking-[0.2em] text-marine-900 focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
              />
              <button
                type="button"
                onClick={() => confirmerCode.mutate()}
                disabled={confirmerCode.isPending || code.length !== 6}
                className="rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {confirmerCode.isPending ? "Vérification…" : "Confirmer"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setCodeEnvoye(false);
                  setCode("");
                  setNoteDev("");
                }}
                className="rounded-xl border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
              >
                Annuler
              </button>
              {noteDev ? (
                <span className="text-xs text-texte-doux">
                  Mode développement — code :{" "}
                  <span className="font-bold text-marine-900">{noteDev}</span>
                </span>
              ) : null}
            </div>
          ) : null}
        </div>

        {/* 2. Identité vérifiée — dépôt de pièce, décision par l'équipe */}
        <div className="rounded-2xl border border-bordure p-4 sm:p-5">
          <div className="flex items-center gap-2">
            <p className="text-sm font-bold text-marine-900">2. Identité vérifiée</p>
            {identiteOk ? (
              <Pastille variante="ok">Vérifiée</Pastille>
            ) : (
              <Pastille variante="attente">Non vérifiée</Pastille>
            )}
          </div>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            {statut.identite.explication}
            {statut.id_type ? " (pièce déposée : " + statut.id_type + ")" : ""}
          </p>
          {statut.statut_demande === "en_attente" && !identiteOk ? (
            <p className="mt-2 text-xs font-bold text-marine-700">
              Demande déposée (
              {LIBELLES_DEMANDE[statut.statut_demande] ?? statut.statut_demande})
              — la décision apparaîtra ici.
            </p>
          ) : null}
          {!identiteOk && statut.statut_demande !== "en_attente" ? (
            <form
              className="mt-4 space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                deposerDemande.mutate();
              }}
            >
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={typePiece}
                  onChange={(e) => setTypePiece(e.target.value)}
                  className="rounded-xl border border-bordure bg-white px-3 py-2 text-sm font-medium text-marine-900 focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
                >
                  {TYPES_PIECE.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
                <input
                  key={jetonFichier}
                  type="file"
                  accept="image/*,application/pdf"
                  onChange={(e) =>
                    setFichier(e.target.files ? e.target.files[0] : null)
                  }
                  className="block w-full max-w-xs text-xs text-texte-doux file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-marine-50 file:px-3 file:py-2 file:text-xs file:font-bold file:text-marine-700"
                />
              </div>
              {fichier ? (
                <p className="text-xs text-texte-doux">Fichier choisi : {fichier.name}</p>
              ) : null}
              <button
                type="submit"
                disabled={deposerDemande.isPending}
                className="rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {deposerDemande.isPending ? "Envoi…" : "Déposer ma demande de vérification"}
              </button>
            </form>
          ) : null}
        </div>

        {/* 3. Boutique contrôlée — décision par l'équipe après création */}
        <div className="rounded-2xl border border-bordure p-4 sm:p-5">
          <div className="flex items-center gap-2">
            <p className="text-sm font-bold text-marine-900">3. Boutique contrôlée</p>
            {boutiqueOk ? (
              <Pastille variante="ok">Contrôlée</Pastille>
            ) : (
              <Pastille variante="attente">Non contrôlée</Pastille>
            )}
          </div>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            {statut.boutique_controlee.explication}
          </p>
          {!statut.boutique_nom ? (
            <p className="mt-2 text-xs text-texte-doux">
              Crée d&apos;abord ta boutique : ce niveau sera contrôlé après sa
              création.
            </p>
          ) : statut.boutique_statut ? (
            <p className="mt-2 text-xs text-texte-doux">
              Statut de ta boutique :{" "}
              <span className="font-bold text-marine-900">
                {LIBELLES_BOUTIQUE[statut.boutique_statut] ?? statut.boutique_statut}
              </span>
            </p>
          ) : null}
        </div>
      </div>
    </section>
  );
}
'''


def installer_panneau(mode_check):
    """Crée (ou remplace proprement) components/vendeur/PanneauVerification.tsx."""
    chemin = FRONTEND / "components" / "vendeur" / "PanneauVerification.tsx"
    relatif = str(chemin.relative_to(RACINE))
    if chemin.is_file():
        contenu = lire(chemin)
        if MARQUEUR in contenu:
            ok(relatif + " : déjà présent — inchangé")
            return True
        backup(chemin)
        if mode_check:
            warn(relatif + " : existe sans marque Lot 35 — sera remplacé (run)")
            return True
        ecrire(chemin, PANNEAU_VERIFICATION_TSX)
        repare(relatif + " : remplacé par la version Lot 35 (sauvegarde créée)")
        return True
    if mode_check:
        ok(relatif + " : sera créé (check)")
        return True
    chemin.parent.mkdir(parents=True, exist_ok=True)
    ecrire(chemin, PANNEAU_VERIFICATION_TSX)
    repare(relatif + " : créé")
    return True


MARQUEUR_PANNEAU = (
    'import PanneauVerification from "@/components/vendeur/PanneauVerification";'
)

VENDEUR_IMPORT_ANCRE = 'import { BanniereErreur } from "@/components/auth/Champ";'
VENDEUR_IMPORT_NOUVEAU = (
    VENDEUR_IMPORT_ANCRE
    + "\n"
    + MARQUEUR_PANNEAU
)

VENDEUR_BOUTIQUE_ANCRE = """          <PanneauBoutique
            boutique={boutique}
            onModifier={() => setEditionBoutique(true)}
          />"""
VENDEUR_BOUTIQUE_NOUVEAU = VENDEUR_BOUTIQUE_ANCRE + """

          {/* Lot 35 — vérification du vendeur : numéro + identité + boutique */}
          <PanneauVerification />"""

VENDEUR_CREATION_ANCRE = "      {/* 3 bis. Vendeur sans boutique : création */}"
VENDEUR_CREATION_NOUVEAU = """      {/* Lot 35 — vérification du vendeur, visible avant la création de
      boutique : le numéro et l'identité peuvent être confirmés d'abord */}
      {!chargement && estVendeur && !boutique ? <PanneauVerification /> : null}

""" + VENDEUR_CREATION_ANCRE

VENDEUR_PATCHES = [
    ("import", VENDEUR_IMPORT_ANCRE, VENDEUR_IMPORT_NOUVEAU),
    ("panneau avec boutique", VENDEUR_BOUTIQUE_ANCRE, VENDEUR_BOUTIQUE_NOUVEAU),
    ("panneau avant création", VENDEUR_CREATION_ANCRE, VENDEUR_CREATION_NOUVEAU),
]


def patch_vendeur_page(contenu, mode_check):
    if MARQUEUR_PANNEAU in contenu:
        ok("vendeur/page.tsx : PanneauVerification déjà branché — inchangé")
        return contenu
    manquants = []
    for nom, ancien, _ in VENDEUR_PATCHES:
        nombre = contenu.count(ancien)
        if nombre != 1:
            manquants.append(nom + " (" + str(nombre) + ")")
    if manquants:
        for item in manquants:
            echec("vendeur/page.tsx : ancre " + item + " — la page a peut-être été modifiée à la main")
        return None if not mode_check else contenu
    if mode_check:
        ok("vendeur/page.tsx : les 3 ancres sont présentes (check)")
        return contenu
    for nom, ancien, nouveau in VENDEUR_PATCHES:
        contenu = contenu.replace(ancien, nouveau, 1)
    repare("vendeur/page.tsx : panneau Vérification branché aux deux états vendeur")
    return contenu


# ===========================================================================
# EXÉCUTION
# ===========================================================================

BACKEND = RACINE / "backend" / "apps" if RACINE else None
FRONTEND = RACINE / "frontend" / "src" if RACINE else None


def purger_cache_next():
    if MODE_CHECK:
        return
    cache = RACINE / "frontend" / ".next"
    if cache.exists():
        shutil.rmtree(cache, ignore_errors=True)
        repare("cache Next (.next) purgé")


SCHÉMAS_DB_VALIDES = (
    "sqlite", "postgres", "postgresql", "pgsql", "postgis", "mysql",
    "mysql2", "mysql-connector", "mysqlgis", "oracle", "oraclegis",
    "mssql", "mssqlms", "cockroach", "redshift", "spatialite",
    "timescale", "timescalegis",
)


def environnement_migrations():
    """Environnement des migrations : DATABASE_URL conservé si lisible."""
    env = os.environ.copy()
    url = env.get("DATABASE_URL", "")
    scheme = url.split(":", 1)[0].lower() if url else ""
    if url and scheme not in SCHÉMAS_DB_VALIDES:
        warn(
            "DATABASE_URL au schéma inconnu (« " + scheme + ":… ») —"
            " migrations sur SQLite local pour ce lot"
        )
        env["DATABASE_URL"] = "sqlite:///" + str(RACINE / "backend" / "db.sqlite3")
    return env


def lancer_migrations():
    if MODE_CHECK:
        return
    manage = RACINE / "backend" / "manage.py"
    env_migrations = environnement_migrations()
    print("\n== Migrations Django ==")
    for commande in (
        [sys.executable, str(manage), "makemigrations", "accounts"],
        [sys.executable, str(manage), "migrate"],
        [sys.executable, str(manage), "check"],
    ):
        try:
            resultat = subprocess.run(
                commande, cwd=str(RACINE / "backend"), env=env_migrations,
                capture_output=True, text=True, timeout=180,
            )
            if resultat.returncode == 0:
                ok(" ".join(commande[2:]) + " — OK")
                if commande[2] == "makemigrations" and resultat.stdout.strip():
                    print("        " + resultat.stdout.strip().splitlines()[0][:90])
            else:
                echec(
                    " ".join(commande[2:]) + " a échoué : "
                    + (resultat.stderr or resultat.stdout).strip()[-400:]
                )
        except Exception as erreur:  # noqa: BLE001
            echec("migrations : " + str(erreur))


def main():
    print("=" * 78)
    print("LOT 35 — Vérification du vendeur sur la page /vendeur redessinée")
    print("=" * 78)
    if RACINE is None:
        echec("racine du monorepo introuvable (backend/apps/accounts + frontend/src/lib/api.ts)")
        return 1
    print("Racine : " + str(RACINE))
    if MODE_CHECK:
        print("MODE --check : aucun fichier n'est modifié.")

    print("\n== PARTIE A — socle backend (reprise idempotente du lot 34) ==")
    fichiers_backend = [
        (BACKEND / "accounts" / "models.py", patch_models),
        (BACKEND / "accounts" / "services.py", patch_services),
        (BACKEND / "accounts" / "serializers.py", patch_serializers),
        (BACKEND / "accounts" / "permissions.py", patch_permissions),
        (BACKEND / "accounts" / "api" / "views.py", patch_views),
        (BACKEND / "accounts" / "api" / "urls.py", patch_urls),
        (BACKEND / "accounts" / "admin.py", patch_admin),
        (BACKEND / "stores" / "serializers.py", patch_stores_serializers),
    ]
    for chemin, transformation in fichiers_backend:
        if appliquer(chemin, transformation, MODE_CHECK) and not MODE_CHECK:
            py_compile(chemin)

    print("\n== PARTIE B — frontend (aucun nouveau style) ==")
    appliquer(FRONTEND / "lib" / "api.ts", patch_api_ts, MODE_CHECK)
    appliquer(FRONTEND / "app" / "profile" / "page.tsx", patch_profile_page, MODE_CHECK)
    installer_panneau(MODE_CHECK)
    appliquer(FRONTEND / "app" / "vendeur" / "page.tsx", patch_vendeur_page, MODE_CHECK)

    purger_cache_next()
    lancer_migrations()

    print("\n== Bilan ==")
    print(
        "  OK: " + str(COMPTES["ok"])
        + "  REPARE: " + str(COMPTES["repare"])
        + "  WARN: " + str(COMPTES["warn"])
        + "  ECHEC: " + str(COMPTES["echec"])
    )
    if COMPTES["echec"]:
        print("\nÉCHECS :")
        for item in ECHECS:
            print("  - " + item)
        return 1

    print("\nCe que tu vois maintenant sur /vendeur :")
    print("  - carte « Vérification du vendeur » avec les 3 niveaux expliqués :")
    print("    1. Numéro de téléphone  -> OTP en direct (Recevoir le code / Confirmer)")
    print("    2. Identité vérifiée    -> dépôt de pièce (CNI, passeport, RC, autre)")
    print("    3. Boutique contrôlée   -> décision de l'équipe après création")
    print("  - badge « Vendeur vérifié » dès que les trois niveaux sont validés.")
    print("\nEndpoints utilisés (déjà livrés par ce lot si besoin) :")
    print("  POST /api/v1/auth/verifier-telephone/envoyer/     (authentifié)")
    print("  POST /api/v1/auth/verifier-telephone/verifier/    (authentifié)")
    print("  GET  /api/v1/auth/statut-verification/            (authentifié)")
    print("  GET+POST /api/v1/auth/vendeur/verification/       (authentifié, multipart)")
    print("  GET+POST /api/v1/auth/admin/demandes-verification/ (admin)")
    print("\nPour traiter les demandes : admin Django -> Profils vendeurs ->")
    print("actions « Valider l'identité », « Marquer la boutique contrôlée », « Rejeter ».")
    print("\nRedémarre ensuite les serveurs : backend manage.py runserver + npm run dev")
    return 0


if __name__ == "__main__":
    sys.exit(main())