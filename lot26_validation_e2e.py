# -*- coding: utf-8 -*-
"""
lot26_validation_e2e.py — Étape 4 / 4 : VALIDATION E2E de la gestion du profil (CDC §6).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis,
avec le backend LANCÉ (python manage.py runserver, port 8000) :
    python lot26_validation_e2e.py
Facultatif : python lot26_validation_e2e.py http://127.0.0.1:8000/api/v1

La script teste l'API comme le ferait la page /profile, en Python pur
(aucune dépendance). Il crée ses propres comptes jetables (suffixe horodaté),
donc il ne touche à aucun compte existant et peut être relancé autant de fois
que voulu.

Tests API (16 vérifications) :
   1. GET  /auth/me/ SANS token                -> 401
   2. POST /auth/register/ acheteur            -> 201
   3. POST /auth/token/    connexion           -> access token
   4. GET  /auth/me/ AVEC token                -> 200 + 8 champs attendus
      (first_name / last_name bien renvoyés par le GET : lot23)
   5. PATCH prénom / nom / email               -> 200
   6. GET  /auth/me/ après PATCH               -> persistance des valeurs
   7. PATCH email invalide                     -> 400
   8. PATCH téléphone invalide                 -> 400
   9. PATCH username + role + is_phone_verified + date_joined  -> ignorés :
      GET confirme username, role, is_phone_verified, date_joined INCHANGÉS
  10. PATCH SANS token                         -> 401
  11. POST /auth/register/ vendeur             -> 201 (role vendeur)
  12. PATCH vendeur : prénom / nom / email / téléphone -> 200
  13. GET  vendeur : persistance + role = vendeur
  14. GET  acheteur revérifié : rien n'a débordé sur l'autre compte

Puis checklist MANUELLE navigateur (5 points) pour la page /profile :
l'affichage, l'édition, les erreurs de champ, le succès, la redirection.

Récapitulatif PASS/ECHEC à la fin ; code de sortie 1 si un échec.
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/api/v1"
MOT_DE_PASSE = "Passw0rd!234"
SUFFIXE = str(int(time.time()))

RESULTATS = []
ECHECS = []


def requete(methode, chemin, corps=None, token=None):
    """Retourne (statut, corps_décodé). 4xx/5xx gérés sans lever d'exception."""
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    req = urllib.request.Request(BASE + chemin, data=donnees, method=methode)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=10) as reponse:
            texte = reponse.read().decode("utf-8")
            return reponse.status, (json.loads(texte) if texte else {})
    except urllib.error.HTTPError as erreur:
        texte = erreur.read().decode("utf-8")
        try:
            return erreur.code, (json.loads(texte) if texte else {})
        except Exception:
            return erreur.code, {}


def test(numero, description, fonction, conseil=""):
    print("\nTest " + str(numero) + " — " + description)
    try:
        ok, detail = fonction()
    except Exception as erreur:
        ok, detail = False, "exception : " + repr(erreur)
    if ok:
        print("  [OK]    " + detail)
    else:
        print("  [ECHEC] " + detail)
        if conseil:
            print("          conseil : " + conseil)
        ECHECS.append("Test " + str(numero) + " : " + description)
    RESULTATS.append(ok)
    return ok


ACH = {"username": "", "token": ""}
VEN = {"username": "", "token": ""}


# ----------------------------------------------------------------------
def t1_get_sans_token():
    statut, _ = requete("GET", "/auth/me/")
    return statut == 401, "statut " + str(statut) + " (401 attendu)"


def t2_inscription_acheteur():
    ACH["username"] = "aziz_ach_" + SUFFIXE
    statut, corps = requete("POST", "/auth/register/", {
        "username": ACH["username"],
        "password": MOT_DE_PASSE,
        "role": "acheteur",
        "email": "aziz.ach." + SUFFIXE + "@test.sn",
        "phone": "+22177" + SUFFIXE[-6:],
    })
    ok = statut == 201 and isinstance(corps, dict) and corps.get("role") == "acheteur"
    return ok, "statut " + str(statut) + ", role=" + str(corps.get("role"))


def t3_connexion_acheteur():
    statut, corps = requete("POST", "/auth/token/", {
        "username": ACH["username"], "password": MOT_DE_PASSE,
    })
    ACH["token"] = corps.get("access", "") if isinstance(corps, dict) else ""
    ok = statut == 200 and bool(ACH["token"])
    return ok, "statut " + str(statut) + ", token " + ("reçu" if ACH["token"] else "absent")


CHAMPS_ATTENDUS = ("username", "email", "phone", "role", "is_phone_verified",
                   "date_joined", "first_name", "last_name")


def t4_get_complet():
    statut, corps = requete("GET", "/auth/me/", token=ACH["token"])
    manquants = [c for c in CHAMPS_ATTENDUS if c not in corps]
    if statut != 200:
        return False, "statut " + str(statut) + " (200 attendu)"
    if manquants:
        return False, "champs manquants dans le GET : " + ", ".join(manquants)
    return True, "8 champs présents, dont first_name / last_name (lot23)"


def t5_patch_acheteur():
    statut, corps = requete("PATCH", "/auth/me/", {
        "first_name": "Aziz", "last_name": "Ka", "email": "aziz.ka." + SUFFIXE + "@test.sn",
    }, token=ACH["token"])
    if statut == 405:
        return False, "statut 405 — la vue n'accepte pas PATCH"
    return statut == 200, "statut " + str(statut) + " " + json.dumps(corps, ensure_ascii=False)[:100]


def t6_persistance_acheteur():
    statut, corps = requete("GET", "/auth/me/", token=ACH["token"])
    ok = (statut == 200
          and corps.get("first_name") == "Aziz"
          and corps.get("last_name") == "Ka"
          and corps.get("email") == "aziz.ka." + SUFFIXE + "@test.sn")
    return ok, ("GET -> first_name=" + str(corps.get("first_name"))
                + ", last_name=" + str(corps.get("last_name"))
                + ", email=" + str(corps.get("email")))


def t7_email_invalide():
    statut, corps = requete("PATCH", "/auth/me/", {"email": "pas-un-email"}, token=ACH["token"])
    detail = json.dumps(corps, ensure_ascii=False)[:100] if corps else "(corps vide)"
    return statut == 400, "statut " + str(statut) + " " + detail


def t8_telephone_invalide():
    statut, corps = requete("PATCH", "/auth/me/", {"phone": "abc!!!"}, token=ACH["token"])
    detail = json.dumps(corps, ensure_ascii=False)[:100] if corps else "(corps vide)"
    return statut == 400, "statut " + str(statut) + " " + detail


def t9_champs_verrouilles():
    statut_avant, avant = requete("GET", "/auth/me/", token=ACH["token"])
    requete("PATCH", "/auth/me/", {
        "username": "pirate", "role": "vendeur",
        "is_phone_verified": True, "date_joined": "2000-01-01T00:00:00Z",
    }, token=ACH["token"])
    statut, apres = requete("GET", "/auth/me/", token=ACH["token"])
    inchanges = (
        apres.get("username") == avant.get("username")
        and apres.get("role") == avant.get("role")
        and apres.get("is_phone_verified") == avant.get("is_phone_verified")
        and apres.get("date_joined") == avant.get("date_joined")
    )
    return inchanges, ("username=" + str(apres.get("username"))
                       + ", role=" + str(apres.get("role"))
                       + ", phone_verified=" + str(apres.get("is_phone_verified"))
                       + " -> tous inchangés")


def t10_patch_sans_token():
    statut, _ = requete("PATCH", "/auth/me/", {"first_name": "X"})
    return statut == 401, "statut " + str(statut) + " (401 attendu)"


def t11_inscription_vendeur():
    VEN["username"] = "aziz_ven_" + SUFFIXE
    statut, corps = requete("POST", "/auth/register/", {
        "username": VEN["username"],
        "password": MOT_DE_PASSE,
        "role": "vendeur",
        "email": "aziz.ven." + SUFFIXE + "@test.sn",
        "phone": "+22178" + SUFFIXE[-6:],
    })
    ok = statut == 201 and isinstance(corps, dict) and corps.get("role") == "vendeur"
    return ok, "statut " + str(statut) + ", role=" + str(corps.get("role"))


def t12_connexion_et_patch_vendeur():
    statut, corps = requete("POST", "/auth/token/", {
        "username": VEN["username"], "password": MOT_DE_PASSE,
    })
    if statut != 200:
        return False, "connexion vendeur : statut " + str(statut)
    VEN["token"] = corps.get("access", "")
    statut, rep = requete("PATCH", "/auth/me/", {
        "first_name": "Fatou", "last_name": "Diop",
        "email": "fatou.diop." + SUFFIXE + "@test.sn", "phone": "+2217712345678",
    }, token=VEN["token"])
    return statut == 200, "PATCH vendeur : statut " + str(statut)


def t13_persistance_vendeur():
    statut, corps = requete("GET", "/auth/me/", token=VEN["token"])
    ok = (statut == 200
          and corps.get("first_name") == "Fatou"
          and corps.get("last_name") == "Diop"
          and corps.get("phone") == "+2217712345678"
          and corps.get("role") == "vendeur")
    return ok, ("GET -> first_name=" + str(corps.get("first_name"))
                + ", phone=" + str(corps.get("phone"))
                + ", role=" + str(corps.get("role")))


def t14_comptes_isoles():
    statut, corps = requete("GET", "/auth/me/", token=ACH["token"])
    ok = (statut == 200
          and corps.get("first_name") == "Aziz"
          and corps.get("username") != VEN["username"])
    return ok, "acheteur intact : first_name=" + str(corps.get("first_name"))


# ----------------------------------------------------------------------
print("=" * 64)
print("lot26 — validation E2E du profil (CDC §6) contre " + BASE)
print("=" * 64)

# Backend joignable ?
try:
    with urllib.request.urlopen(BASE + "/catalog/categories/", timeout=5) as r:
        pass
except urllib.error.HTTPError:
    pass  # le serveur répond (statut secondaire ici)
except Exception as erreur:
    print("Backend injoignable sur " + BASE + " (" + repr(erreur) + ")")
    print("Lance d'abord :  cd backend && python manage.py runserver")
    sys.exit(1)

test(1, "GET /me/ sans token -> refusé", t1_get_sans_token)
test(2, "Inscription d'un acheteur jetable", t2_inscription_acheteur)
test(3, "Connexion de l'acheteur (JWT)", t3_connexion_acheteur)
test(4, "GET /me/ renvoie le profil complet (8 champs)",
     t4_get_complet,
     "si champs manquants : lot23 incomplet (UtilisateurSerializer sans "
     "first_name/last_name) ou serveur non redémarré après lot23")
test(5, "PATCH prénom / nom / email", t5_patch_acheteur,
     "si 405 : lot23 non appliqué ou serveur non redémarré")
test(6, "Persistance après PATCH (GET relit les valeurs)", t6_persistance_acheteur)
test(7, "Email invalide -> 400", t7_email_invalide)
test(8, "Téléphone invalide -> 400", t8_telephone_invalide)
test(9, "username / role / vérification / date : verrouillés", t9_champs_verrouilles)
test(10, "PATCH sans token -> refusé", t10_patch_sans_token)
test(11, "Inscription d'un vendeur jetable", t11_inscription_vendeur)
test(12, "PATCH vendeur (4 champs dont téléphone)", t12_connexion_et_patch_vendeur)
test(13, "Persistance côté vendeur", t13_persistance_vendeur)
test(14, "Isolation : l'acheteur n'a pas été modifié", t14_comptes_isoles)

# ----------------------------------------------------------------------
total = len(RESULTATS)
reussis = sum(1 for r in RESULTATS if r)
print()
print("=" * 64)
print("RESULTAT : " + str(reussis) + "/" + str(total) + " tests réussis")
if ECHECS:
    print("ÉCHECS :")
    for e in ECHECS:
        print("  - " + e)
    print("-> corrige les points ci-dessus AVANT de push.")
else:
    print("API du profil : tout est conforme au CDC §6.")
print("-" * 64)
print("Checklist MANUELLE navigateur (npm run dev port 3000 + backend lancé) :")
print("  1. déconnecté + /profile        -> redirection vers /connexion")
print("  2. connecté + /profile          -> fiche : initiales, badges, 5 champs")
print("  3. menu des autres pages        -> lien « Mon profil » présent")
print("  4. Modifier -> téléphone « abc » -> Enregistrer -> erreur rouge sous le champ")
print("  5. Modifier -> valeurs valides  -> Enregistrer -> « Profil mis à jour. »")
print("     puis /commandes et retour /profile : les nouvelles valeurs tiennent")
print("=" * 64)
sys.exit(1 if ECHECS else 0)