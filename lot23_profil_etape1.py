# -*- coding: utf-8 -*-
"""
lot23_profil_etape1.py — Étape 1 / 4 de la page /profil : BACKEND uniquement.

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :
    python lot23_profil_etape1.py

Objectif (CDC §6 « gestion du profil ») : rendre le profil modifiable.

  AVANT :  GET   /api/v1/auth/me/  -> lecture seule
  APRÈS :  GET   /api/v1/auth/me/  -> lecture (renvoie aussi prénom + nom)
           PATCH /api/v1/auth/me/ -> modification de prénom, nom, email, téléphone

  Restent non modifiables (sécurité) : username, rôle, is_phone_verified, date_joined.
  Un changement de téléphone déclenchera une re-vérification OTP dans un lot ultérieur.

Le script :
  1. patche apps/accounts/serializers.py
       - UtilisateurSerializer renvoie aussi first_name / last_name
       - ajoute MonProfilSerializer (champs modifiables + validations email / téléphone)
  2. patche apps/accounts/api/views.py
       - MonProfilView passe de RetrieveAPIView à RetrieveUpdateAPIView (PATCH accepté)
  3. crée apps/accounts/test_profil.py (6 tests, fichier nouveau : aucun conflit)

Chaque fichier modifié est gardé en .bak ; le script est ré-exécutable sans effet double.

Ensuite, pour vérifier :
    python manage.py test apps.accounts
    # puis, serveur lancé :
    curl -X PATCH http://localhost:8000/api/v1/auth/me/ \
         -H "Authorization: Bearer <VOTRE_TOKEN>" \
         -H "Content-Type: application/json" \
         -d '{"first_name": "Fatou", "email": "fatou@example.com"}'
"""
import re
import shutil
import sys
from pathlib import Path

RACINE = Path.cwd()
BACKEND = RACINE / "backend"
ACCOUNTS = BACKEND / "apps" / "accounts"

if not (ACCOUNTS / "models.py").is_file():
    print("ERREUR : lancez ce script à la racine du monorepo (dossier backend/ introuvable).")
    sys.exit(1)


def sauvegarder(chemin: Path) -> None:
    bak = chemin.with_name(chemin.name + ".bak_lot23")
    shutil.copy2(chemin, bak)
    print(f"    sauvegarde : {bak.name}")


def ecrire_si_change(chemin: Path, nouveau: str, original: str, note: str) -> None:
    if nouveau != original:
        sauvegarder(chemin)
        chemin.write_text(nouveau, encoding="utf-8")
        print(f"  [OK] {note}")
    else:
        print(f"  [SKIP] {note} (rien à changer)")


# ----------------------------------------------------------------------
# 1) serializers.py : UtilisateurSerializer + MonProfilSerializer
# ----------------------------------------------------------------------
chemin = ACCOUNTS / "serializers.py"
original = chemin.read_text(encoding="utf-8")
texte = original
print("== serializers.py ==")

# 1a. UtilisateurSerializer renvoie aussi first_name / last_name
ANCIEN = 'fields = ("id", "username", "email", "phone", "role", "is_phone_verified", "date_joined")'
NOUVEAU = (
    'fields = ("id", "username", "first_name", "last_name", "email", "phone", '
    '"role", "is_phone_verified", "date_joined")'
)
deja_patched = "MonProfilSerializer" in texte
if deja_patched:
    print("  [SKIP] UtilisateurSerializer déjà étendu (idempotent).")
elif ANCIEN in texte:
    texte = texte.replace(ANCIEN, NOUVEAU, 1)
    print("  -> UtilisateurSerializer : + first_name / last_name")
else:
    print("  [WARN] ligne « fields = (...) » de UtilisateurSerializer introuvable —")
    print("         vérifiez manuellement que le GET /me/ renvoie first_name et last_name.")

# 1b. MonProfilSerializer (champs modifiables du profil)
if "class MonProfilSerializer" in texte:
    print("  [SKIP] MonProfilSerializer déjà présent.")
else:
    if not re.search(r"^import re$", texte, flags=re.MULTILINE):
        premiere_ligne_import = re.search(r"^(?:from|import) .*$", texte, flags=re.MULTILINE)
        if premiere_ligne_import:
            texte = (
                texte[: premiere_ligne_import.start()]
                + "import re\n"
                + texte[premiere_ligne_import.start() :]
            )

    texte = texte.rstrip("\n") + "\n" + '''

class MonProfilSerializer(serializers.ModelSerializer):
    """PATCH /api/v1/auth/me/ — champs du profil modifiables par l'utilisateur (CDC §6).

    Modifiables : prénom, nom, email, téléphone.
    Non modifiables ici (lecture seule) : username, rôle, statut de vérification.
    Le changement de téléphone déclenchera une re-vérification OTP dans un lot ultérieur.
    """

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone")

    def validate_email(self, value):
        return (value or "").strip().lower()

    def validate_phone(self, value):
        valeur = (value or "").strip()
        if valeur:
            autorises = set("+0123456789 ().-")
            if not (set(valeur) <= autorises and any(c.isdigit() for c in valeur)
                    and 6 <= len(valeur) <= 20):
                raise serializers.ValidationError(
                    "Numéro de téléphone invalide (ex. : +221 77 123 45 67)."
                )
        return valeur
'''
    print("  -> MonProfilSerializer ajouté (prénom, nom, email, téléphone)")

ecrire_si_change(chemin, texte, original, "serializers.py enregistré")

# ----------------------------------------------------------------------
# 2) api/views.py : MonProfilView -> RetrieveUpdateAPIView
# ----------------------------------------------------------------------
chemin = ACCOUNTS / "api" / "views.py"
original = chemin.read_text(encoding="utf-8")
texte = original
print("== api/views.py ==")

NOUVELLE_VUE = '''class MonProfilView(generics.RetrieveUpdateAPIView):
    """GET /api/v1/auth/me/ — profil · PATCH /api/v1/auth/me/ — modification (CDC §6)."""

    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method in ("PATCH", "PUT"):
            return MonProfilSerializer
        return UtilisateurSerializer

'''

trouve = re.search(
    r"^class MonProfilView\(.*?(?=^\n?class |\Z)", texte, flags=re.MULTILINE | re.DOTALL
)
if not trouve:
    print("  [WARN] classe MonProfilView introuvable — vérifiez manuellement (vue renommée ?).")
elif "RetrieveUpdateAPIView" in trouve.group(0):
    print("  [SKIP] MonProfilView accepte déjà PATCH (idempotent).")
else:
    texte = texte[: trouve.start()] + NOUVELLE_VUE + texte[trouve.end() :]
    print("  -> MonProfilView : PATCH /api/v1/auth/me/ accepté")

# import de MonProfilSerializer dans la section des imports (avant la 1re classe)
if "MonProfilSerializer" in texte.split("class ")[0]:
    print("  [SKIP] import MonProfilSerializer déjà présent.")
elif "MonProfilSerializer" not in texte and not trouve:
    print("  [WARN] import impossible : ni vue trouvée, ni import existant — vérifiez manuellement.")
else:
    m_paren = re.search(r"from \.\.serializers import \(([^)]*)\)", texte, flags=re.DOTALL)
    if m_paren:
        noms = m_paren.group(1).rstrip().rstrip(",")
        if "MonProfilSerializer" not in noms:
            noms += ",\n    MonProfilSerializer,\n"
            texte = texte[: m_paren.start(1)] + noms + texte[m_paren.end(1) :]
            print("  -> import : MonProfilSerializer ajouté au bloc « from ..serializers import (...) »")
    else:
        m_ligne = re.search(r"^from \.\.serializers import (.+)$", texte, flags=re.MULTILINE)
        if m_ligne:
            noms = m_ligne.group(1).strip().rstrip(",")
            texte = (
                texte[: m_ligne.start(1)] + noms + ", MonProfilSerializer" + texte[m_ligne.end(1) :]
            )
            print("  -> import : MonProfilSerializer ajouté à la ligne « from ..serializers import »")
        else:
            texte = "from ..serializers import MonProfilSerializer\n" + texte
            print("  -> import : nouvelle ligne « from ..serializers import MonProfilSerializer »")

ecrire_si_change(chemin, texte, original, "api/views.py enregistré (PATCH /me/ actif)")

# ----------------------------------------------------------------------
# 3) test_profil.py : 6 tests automatiques (fichier nouveau, aucun conflit)
# ----------------------------------------------------------------------
chemin = ACCOUNTS / "test_profil.py"
print("== test_profil.py ==")
CONTENU_TEST = '''"""Lot 23 — Étape 1 : PATCH /api/v1/auth/me/ (profil modifiable).

Lancement : python manage.py test apps.accounts
"""
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

User = get_user_model()


class MonProfilTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="fatou",
            email="fatou@example.com",
            password="MotDePasse123!",
            phone="+221 77 000 00 00",
        )
        self.client.force_authenticate(self.user)

    def test_me_renvoie_le_profil_complet(self):
        reponse = self.client.get("/api/v1/auth/me/")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["username"], "fatou")
        self.assertIn("first_name", reponse.data)
        self.assertIn("last_name", reponse.data)

    def test_patch_met_a_jour_prenom_nom_email(self):
        reponse = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "Fatou", "last_name": "Diop", "email": "fatou.diop@example.com"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Fatou")
        self.assertEqual(self.user.last_name, "Diop")
        self.assertEqual(self.user.email, "fatou.diop@example.com")

    def test_patch_ne_change_ni_username_ni_role(self):
        reponse = self.client.patch(
            "/api/v1/auth/me/",
            {"username": "pirate", "role": "admin"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "fatou")
        self.assertEqual(self.user.role, "acheteur")

    def test_patch_email_invalide_rejete(self):
        reponse = self.client.patch("/api/v1/auth/me/", {"email": "pas-un-email"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_telephone_invalide_rejete(self):
        reponse = self.client.patch("/api/v1/auth/me/", {"phone": "abc##!"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_acces_sans_token_refuse(self):
        client_anonyme = APIClient()
        self.assertEqual(
            client_anonyme.get("/api/v1/auth/me/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            client_anonyme.patch("/api/v1/auth/me/", {}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
'''
chemin.write_text(CONTENU_TEST, encoding="utf-8")
print("  [OK] test_profil.py écrit (6 tests)")

print()
print("=" * 64)
print("Étape 1 terminée. Vérifications côté backend :")
print("  1. python manage.py test apps.accounts")
print("  2. serveur lancé : PATCH /api/v1/auth/me/ avec un token valide")
print("Champs modifiables : first_name, last_name, email, phone")
print("Non modifiables    : username, role, is_phone_verified, date_joined")
print("=" * 64)