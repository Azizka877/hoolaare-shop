# -*- coding: utf-8 -*-
"""
lot31_profil_complet.py — page /profile COMPLÈTE, alignée sur votre modèle Stitch.

RÉFÉRENCE : votre design Stitch (4 captures) — tokens extraits des images elles-mêmes :
  - héros : dégradé diagonal navy -> teal profond (#16263f -> #1d3858 -> #10444f),
    chips vitrées (rgba blanc), avatar carré arrondi à liseré teal, stats blanches à droite ;
  - page #f4f6fa, cartes blanches bordure #e7ecf3, rayon 14 px ;
  - navigation latérale (Mon profil / Mes adresses / Sécurité & protection) avec compteurs ;
  - boutons dédiés teal #0e7c7b (« Enregistrer les modifications », « Ajouter une adresse »),
    boutons secondaires blancs bordés, liens d'action teal, liens danger rouges ;
  - cartes d'adresses : la principale en #f5fcfb liseré teal + pastille « Principale »,
    les autres blanches + pastille grise ;
  - lignes de sécurité encadrées (Mot de passe / Double authentification OTP / Bientôt),
    sous-carte grise « Appareils connectés récemment ».

CE QUE LE SCRIPT FAIT (idempotent, sauvegardes .bak_lot31, fusion sans écrasement) :
  1. BACKEND (additif, tolérant) :
     - modèle `Adresse` (CDC §6) + migration `makemigrations` + `migrate` automatiques ;
     - serializers `AdresseSerializer` et `ChangementMotDePasseSerializer` ;
     - vues : /auth/adresses/ (GET+POST), /auth/adresses/<id>/ (GET+PATCH+DELETE),
       /auth/changer-mot-de-passe/ (POST), /auth/supprimer-compte/ (POST, type-to-confirm
       à la GitHub/Vercel : on tape son adresse e-mail pour confirmer) ;
     - si l'équivalent lot23 (GET+PATCH /auth/me/, MonProfilSerializer) est absent,
       il est recréé — sinon il n'est PAS touché ;
     - admin : enregistrement du modèle Adresse ;
     - SIMPLE_JWT « UPDATE_LAST_LOGIN » (tolérant) pour la date de dernière connexion.
  2. FRONTEND : page `frontend/src/app/profile/page.tsx` réécrite (100 % classes hp31-*)
     et bloc CSS « Lot 31 page profil » ajouté à la feuille importée par layout.tsx ;
     les anciens blocs « Lot 28 page profil » et « Lot 30 page profil » sont retirés
     proprement (coupure bornée, vos autres styles ne sont JAMAIS touchés).

Utilisation : à la racine du monorepo
    python lot31_profil_complet.py
Puis redémarrez le backend (Ctrl+C puis `python manage.py runserver`) et Next
(Ctrl+C puis `npm run dev`), et rechargez /profile avec Ctrl+Shift+R.
"""
import os
import re
import shutil
import subprocess
import sys

RACINE = os.getcwd()
DOSSIER_FRONT = os.path.join(RACINE, "frontend")
DOSSIER_BACK = os.path.join(RACINE, "backend")
PAGE = os.path.join(DOSSIER_FRONT, "src", "app", "profile", "page.tsx")
LAYOUT = os.path.join(DOSSIER_FRONT, "src", "app", "layout.tsx")

OK, WARN, ECHEC = "[OK]  ", "[WARN]", "[ECHEC]"
problemes = []

def entete(titre):
    print("\n--- " + titre + " ---")

def faire(chemin, label):
    if not os.path.exists(chemin):
        print(ECHEC, label, "introuvable :", chemin)
        problemes.append(label + " introuvable")
        return False
    return True

def sauvegarder(chemin):
    copie = chemin + ".bak_lot31"
    if not os.path.exists(copie):
        shutil.copy2(chemin, copie)
        print("[..]  sauvegarde ->", os.path.basename(copie))

def retirer_bloc(texte, nom_marqueur):
    """Retire le bloc borné par deux commentaires contenant nom_marqueur (début puis fin)."""
    for i in range(len(texte)):
        debut = texte.find(nom_marqueur, i)
        if debut == -1:
            return texte
        ouverture = texte.rfind("/*", 0, debut)
        if ouverture == -1:
            return texte
        fin_commentaire_1 = texte.find("*/", debut)
        if fin_commentaire_1 == -1:
            return texte
        suivant = texte.find(nom_marqueur, fin_commentaire_1 + 2)
        if suivant == -1:
            return texte
        fin_commentaire_2 = texte.find("*/", suivant)
        if fin_commentaire_2 == -1:
            return texte
        reste = texte[fin_commentaire_2 + 2:]
        reste = reste.lstrip("\n")
        return texte[:ouverture] + reste
    return texte

def ajouter_fichier(chemin, texte):
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(texte)

def lire(chemin):
    with open(chemin, "r", encoding="utf-8") as f:
        return f.read()

def ecrire(chemin, texte):
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)

# ---------------------------------------------------------------------------
# BLOCS BACKEND
# ---------------------------------------------------------------------------

MODELE_ADRESSE = r'''

# --- Lot 31 : adresses de livraison (CDC §6) --------------------------------

class Adresse(models.Model):
    """Adresse de livraison / point de retrait d'un utilisateur (CDC §6)."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="adresses",
    )
    libelle = models.CharField("Libellé", max_length=60)  # Maison, Atelier, Dépôt…
    destinataire = models.CharField("Destinataire", max_length=80)
    telephone = models.CharField("Téléphone", max_length=20)
    ville = models.CharField("Ville", max_length=60)
    quartier = models.CharField("Quartier / rue", max_length=160)
    principale = models.BooleanField("Adresse principale", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-principale", "-updated_at")
        verbose_name = "Adresse"
        verbose_name_plural = "Adresses"

    def __str__(self):
        return f"{self.libelle} — {self.ville} ({self.utilisateur.username})"
'''

MONPROFIL_SERIALIZER = r'''

# --- Lot 23/31 : profil modifiable (GET + PATCH /auth/me/) ------------------

class MonProfilSerializer(serializers.ModelSerializer):
    """Profil de l'utilisateur connecté : lecture + modification encadrée."""

    class Meta:
        model = User
        fields = (
            "id", "username", "email", "first_name", "last_name", "phone",
            "role", "is_phone_verified", "date_joined", "last_login",
        )
        read_only_fields = ("id", "username", "role", "is_phone_verified", "date_joined", "last_login")

    def validate_first_name(self, value):
        return (value or "").strip()[:60]

    def validate_last_name(self, value):
        return (value or "").strip()[:60]

    def validate_phone(self, value):
        chiffres = re.sub(r"\D", "", value or "")
        if value and (len(chiffres) < 8 or len(chiffres) > 20):
            raise serializers.ValidationError(
                "Le numéro doit contenir entre 8 et 20 chiffres."
            )
        return (value or "").strip()

    def validate_email(self, value):
        return (value or "").strip().lower()
'''

BLOC_SERIALISATEURS = r'''

# --- Lot 31 : adresses + sécurité du compte (CDC §6) -------------------------

class AdresseSerializer(serializers.ModelSerializer):
    """Adresse de livraison — l'exclusivité de l'adresse principale est gérée ici."""

    class Meta:
        model = Adresse
        fields = (
            "id", "libelle", "destinataire", "telephone",
            "ville", "quartier", "principale", "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_libelle(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("Le libellé est obligatoire.")
        return value.strip()[:60]

    def validate_destinataire(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("Le destinataire est obligatoire.")
        return value.strip()[:80]

    def validate_telephone(self, value):
        chiffres = re.sub(r"\D", "", value or "")
        if len(chiffres) < 8 or len(chiffres) > 20:
            raise serializers.ValidationError(
                "Le numéro doit contenir entre 8 et 20 chiffres."
            )
        return (value or "").strip()

    def validate_ville(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("La ville est obligatoire.")
        return value.strip()[:60]

    def validate_quartier(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("Le quartier / la rue est obligatoire.")
        return value.strip()[:160]

    def create(self, validated_data):
        user = self.context["request"].user
        if validated_data.get("principale"):
            Adresse.objects.filter(utilisateur=user).update(principale=False)
        elif not Adresse.objects.filter(utilisateur=user).exists():
            validated_data["principale"] = True  # première adresse = principale
        return Adresse.objects.create(utilisateur=user, **validated_data)

    def update(self, instance, validated_data):
        if validated_data.get("principale"):
            Adresse.objects.filter(utilisateur=instance.utilisateur).exclude(
                pk=instance.pk
            ).update(principale=False)
        return super().update(instance, validated_data)


class ChangementMotDePasseSerializer(serializers.Serializer):
    """Changement de mot de passe : ancien + nouveau + confirmation (CDC §6)."""

    ancien = serializers.CharField(write_only=True)
    nouveau = serializers.CharField(write_only=True, min_length=8)
    confirmation = serializers.CharField(write_only=True)

    def validate_ancien(self, value):
        if not self.instance.check_password(value or ""):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate_nouveau(self, value):
        validate_password(value, user=self.instance)
        return value

    def validate(self, attrs):
        if attrs.get("nouveau") != attrs.get("confirmation"):
            raise serializers.ValidationError(
                {"confirmation": "Les deux mots de passe ne correspondent pas."}
            )
        return attrs

    def save(self, **kwargs):
        self.instance.set_password(self.validated_data["nouveau"])
        self.instance.save(update_fields=["password"])
        return self.instance
'''

MONPROFIL_VUE = r'''# --- Lot 23/31 : GET + PATCH /auth/me/ (profil modifiable) -------------------

class MonProfilView(generics.RetrieveUpdateAPIView):
    """Profil de l'utilisateur connecté : lecture + mise à jour."""

    permission_classes = [IsAuthenticated]
    serializer_class = MonProfilSerializer

    def get_object(self):
        return self.request.user
'''

BLOC_VUES = r'''

# --- Lot 31 : adresses + sécurité du compte (CDC §6) -------------------------

class AdresseListCreateView(generics.ListCreateAPIView):
    """GET + POST /api/v1/auth/adresses/ — adresses de l'utilisateur connecté."""

    serializer_class = AdresseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Adresse.objects.filter(utilisateur=self.request.user)


class AdresseDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET + PATCH + DELETE /api/v1/auth/adresses/<id>/."""

    serializer_class = AdresseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Adresse.objects.filter(utilisateur=self.request.user)


class ChangementMotDePasseView(APIView):
    """POST /api/v1/auth/changer-mot-de-passe/ — ancien + nouveau + confirmation."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangementMotDePasseSerializer(
            instance=request.user, data=request.data
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Mot de passe mis à jour avec succès."})


class SuppressionCompteView(APIView):
    """POST /api/v1/auth/supprimer-compte/ — suppression définitive du compte.

    À la GitHub / Vercel : la requête doit renvoyer la propre adresse e-mail
    (ou l'identifiant si aucun e-mail) de l'utilisateur pour confirmation.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        confirmation = (request.data.get("confirmation") or "").strip().lower()
        email = (request.user.email or "").strip().lower()
        username = (request.user.username or "").strip().lower()
        attendu = email or username
        if not confirmation or confirmation != attendu:
            champ = "adresse e-mail" if email else "identifiant"
            return Response(
                {"detail": "La confirmation ne correspond pas à votre " + champ + "."},
                status=400,
            )
        try:
            request.user.delete()
        except ProtectedError:
            return Response(
                {
                    "detail": "Des données protégées référencent encore ce compte ; "
                    "contactez le support pour finaliser la suppression."
                },
                status=400,
            )
        return Response({"detail": "Compte supprimé définitivement."})
'''

BLOC_URLS = r'''

# --- Lot 31 : adresses + sécurité du compte (CDC §6) ------------------------
urlpatterns += [
    path("adresses/", views.AdresseListCreateView.as_view(), name="adresses"),
    path("adresses/<int:pk>/", views.AdresseDetailView.as_view(), name="adresse-detail"),
    path(
        "changer-mot-de-passe/",
        views.ChangementMotDePasseView.as_view(),
        name="changer-mot-de-passe",
    ),
    path(
        "supprimer-compte/",
        views.SuppressionCompteView.as_view(),
        name="supprimer-compte",
    ),
]
'''

BLOC_ADMIN = r'''

# --- Lot 31 : adresses (CDC §6) ---
from .models import Adresse

admin.site.register(Adresse)
'''

PATCH_IMPORT_SERIALIZERS = ("AdresseSerializer", "ChangementMotDePasseSerializer", "MonProfilSerializer")

# ---------------------------------------------------------------------------
# LA PAGE /PROFILE (100 % hp31-*, appui sur src/lib/api.ts)
# ---------------------------------------------------------------------------

PAGE_TSX = r'''"use client";

import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";
import {
  ErreurApi,
  Utilisateur,
  apiFetch,
  demanderOtp,
  effacerTokens,
  profil,
  verifierOtp,
} from "../../lib/api";

type InfosProfil = Utilisateur & {
  first_name?: string | null;
  last_name?: string | null;
  date_joined?: string | null;
  last_login?: string | null;
};

interface Adresse {
  id: number;
  libelle: string;
  destinataire: string;
  telephone: string;
  ville: string;
  quartier: string;
  principale: boolean;
}

type Onglet = "profil" | "adresses" | "securite";
type ErreursChamps = Record<string, string>;
type EtatPage = "chargement" | "pret" | "nonConnecte" | "erreur";

interface FormAdresse {
  id?: number;
  libelle: string;
  destinataire: string;
  telephone: string;
  ville: string;
  quartier: string;
  principale: boolean;
}

const VILLES = [
  "Dakar", "Thiès", "M'Bour", "Saint-Louis", "Ziguinchor",
  "Kaolack", "Touba", "Diourbel", "Louga", "Autre",
];

function lireErreurs400(corps: unknown): { champs: ErreursChamps; globale: string } {
  const champs: ErreursChamps = {};
  let globale = "";
  if (corps && typeof corps === "object" && !Array.isArray(corps)) {
    for (const [cle, valeur] of Object.entries(corps as Record<string, unknown>)) {
      const message = Array.isArray(valeur) ? String(valeur[0]) : String(valeur);
      if (cle === "detail" || cle === "non_field_errors") {
        if (!globale) globale = message;
      } else {
        champs[cle] = message;
      }
    }
  }
  return { champs, globale };
}

function formaterDate(valeur?: string | null): string {
  if (!valeur) return "";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return "";
  return date.toLocaleDateString("fr-FR", {
    day: "numeric", month: "long", year: "numeric",
  });
}

function libelleConnexion(valeur?: string | null): string {
  if (!valeur) return "—";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return "—";
  const aujourdhui = new Date();
  const hier = new Date();
  hier.setDate(hier.getDate() - 1);
  const memeJour = (a: Date, b: Date) =>
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate();
  if (memeJour(date, aujourdhui)) return "Aujourd'hui";
  if (memeJour(date, hier)) return "Hier";
  return formaterDate(valeur);
}

function initiales(u: InfosProfil): string {
  const p = (u.first_name || "").trim();
  const n = (u.last_name || "").trim();
  const lettres = ((p[0] || "") + (n[0] || "")).toUpperCase();
  if (lettres) return lettres;
  return (u.username || "..").slice(0, 2).toUpperCase();
}

function masqueTelephone(numero?: string | null): string {
  const net = (numero || "").replace(/\s+/g, "");
  if (!net) return "votre numéro";
  if (net.length <= 5) return net;
  return net.slice(0, 5) + " *** ** **";
}

function infosAppareil(): { navigateur: string; systeme: string } {
  if (typeof navigator === "undefined") return { navigateur: "Navigateur", systeme: "" };
  const ua = navigator.userAgent;
  let navigateur = "Navigateur";
  if (ua.includes("Edg/")) navigateur = "Edge";
  else if (ua.includes("OPR/")) navigateur = "Opera";
  else if (ua.includes("Chrome/")) navigateur = "Chrome";
  else if (ua.includes("Firefox/")) navigateur = "Firefox";
  else if (ua.includes("Safari/")) navigateur = "Safari";
  let systeme = "";
  if (ua.includes("Windows")) systeme = "Windows";
  else if (ua.includes("Android")) systeme = "Android";
  else if (ua.includes("iPhone") || ua.includes("iPad")) systeme = "iOS";
  else if (ua.includes("Mac OS")) systeme = "macOS";
  else if (ua.includes("Linux")) systeme = "Linux";
  return { navigateur, systeme };
}

function Icone(props: { nom: string; taille?: number }) {
  const taille = props.taille || 18;
  const traits = {
    width: taille,
    height: taille,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  if (props.nom === "utilisateur") {
    return (
      <svg {...traits}>
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
        <circle cx="12" cy="7" r="4" />
      </svg>
    );
  }
  if (props.nom === "epingle") {
    return (
      <svg {...traits}>
        <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0Z" />
        <circle cx="12" cy="10" r="3" />
      </svg>
    );
  }
  if (props.nom === "bouclier") {
    return (
      <svg {...traits}>
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
      </svg>
    );
  }
  if (props.nom === "cle") {
    return (
      <svg {...traits}>
        <circle cx="7.5" cy="15.5" r="4.5" />
        <path d="m21 2-9.6 9.6" />
        <path d="m15.5 7.5 3 3L22 7l-3-3" />
      </svg>
    );
  }
  if (props.nom === "smartphone") {
    return (
      <svg {...traits}>
        <rect x="5" y="2" width="14" height="20" rx="2" ry="2" />
        <line x1="12" y1="18" x2="12.01" y2="18" />
      </svg>
    );
  }
  if (props.nom === "courriel") {
    return (
      <svg {...traits}>
        <rect x="2" y="4" width="20" height="16" rx="2" />
        <path d="m22 7-10 6L2 7" />
      </svg>
    );
  }
  if (props.nom === "plus") {
    return (
      <svg {...traits}>
        <line x1="12" y1="5" x2="12" y2="19" />
        <line x1="5" y1="12" x2="19" y2="12" />
      </svg>
    );
  }
  if (props.nom === "coche") {
    return (
      <svg {...traits}>
        <path d="M20 6 9 17l-5-5" />
      </svg>
    );
  }
  if (props.nom === "alerte") {
    return (
      <svg {...traits}>
        <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
        <line x1="12" y1="9" x2="12" y2="13" />
        <line x1="12" y1="17" x2="12.01" y2="17" />
      </svg>
    );
  }
  if (props.nom === "chevron") {
    return (
      <svg {...traits}>
        <path d="m9 18 6-6-6-6" />
      </svg>
    );
  }
  if (props.nom === "ordinateur") {
    return (
      <svg {...traits}>
        <rect x="2" y="3" width="20" height="14" rx="2" ry="2" />
        <line x1="8" y1="21" x2="16" y2="21" />
        <line x1="12" y1="17" x2="12" y2="21" />
      </svg>
    );
  }
  return null;
}

export default function PageProfil() {
  const [etat, setEtat] = useState<EtatPage>("chargement");
  const [messageErreur, setMessageErreur] = useState("");
  const [infos, setInfos] = useState<InfosProfil | null>(null);
  const [adresses, setAdresses] = useState<Adresse[]>([]);
  const [onglet, setOnglet] = useState<Onglet>("profil");

  // Onglet Profil
  const [form, setForm] = useState({ prenom: "", nom: "", email: "", telephone: "" });
  const [erreursInfos, setErreursInfos] = useState<ErreursChamps>({});
  const [erreurGlobaleInfos, setErreurGlobaleInfos] = useState("");
  const [succesInfos, setSuccesInfos] = useState("");
  const [infosEnCours, setInfosEnCours] = useState(false);

  // Onglet Adresses
  const [formAdresse, setFormAdresse] = useState<FormAdresse | null>(null);
  const [erreursAdresse, setErreursAdresse] = useState<ErreursChamps>({});
  const [messageAdresses, setMessageAdresses] = useState("");
  const [adresseEnCours, setAdresseEnCours] = useState(false);
  const [suppressionAdresse, setSuppressionAdresse] = useState<number | null>(null);
  const minuteurSuppression = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Onglet Sécurité
  const [panneauMdp, setPanneauMdp] = useState(false);
  const [mdp, setMdp] = useState({ ancien: "", nouveau: "", confirmation: "" });
  const [erreursMdp, setErreursMdp] = useState<ErreursChamps>({});
  const [erreurGlobaleMdp, setErreurGlobaleMdp] = useState("");
  const [succesMdp, setSuccesMdp] = useState("");
  const [mdpEnCours, setMdpEnCours] = useState(false);

  const [panneauOtp, setPanneauOtp] = useState(false);
  const [messageOtp, setMessageOtp] = useState("");
  const [codeDev, setCodeDev] = useState("");
  const [codeOtp, setCodeOtp] = useState("");
  const [erreurOtp, setErreurOtp] = useState("");
  const [otpEnCours, setOtpEnCours] = useState(false);

  const [panneauSuppression, setPanneauSuppression] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [erreurSuppression, setErreurSuppression] = useState("");
  const [suppressionEnCours, setSuppressionEnCours] = useState(false);

  async function chargerAdresses(): Promise<boolean> {
    try {
      const reponse = await apiFetch("/auth/adresses/");
      if (!reponse.ok) throw new ErreurApi(reponse.status, "Chargement impossible.");
      setAdresses((await reponse.json()) as Adresse[]);
      return true;
    } catch {
      setMessageAdresses("Impossible de charger les adresses depuis le serveur.");
      return false;
    }
  }

  async function charger(): Promise<boolean> {
    setMessageErreur("");
    try {
      const u: InfosProfil = await profil();
      setInfos(u);
      setForm({
        prenom: u.first_name || "",
        nom: u.last_name || "",
        email: u.email || "",
        telephone: u.phone || "",
      });
      const reponse = await apiFetch("/auth/adresses/");
      if (reponse.ok) setAdresses((await reponse.json()) as Adresse[]);
      setEtat("pret");
      return true;
    } catch (e) {
      if (e instanceof ErreurApi && e.statut === 401) {
        setEtat("nonConnecte");
      } else {
        setMessageErreur(
          e instanceof Error ? e.message : "Le serveur ne répond pas."
        );
        setEtat("erreur");
      }
      return false;
    }
  }

  useEffect(() => {
    charger();
    return () => {
      if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (etat === "chargement") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur">
          <div className="hp31-carte hp31-attente">Chargement de votre compte…</div>
        </div>
      </div>
    );
  }

  if (etat === "nonConnecte") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur hp31-conteneur-etroit">
          <div className="hp31-carte hp31-etat">
            <span className="hp31-icone-rond"><Icone nom="utilisateur" /></span>
            <h2>Connectez-vous pour accéder à votre compte</h2>
            <p>Gérez vos informations, vos adresses de livraison et votre sécurité.</p>
            <Link href="/connexion" className="hp31-btn">Se connecter</Link>
          </div>
        </div>
      </div>
    );
  }

  if (etat === "erreur") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur hp31-conteneur-etroit">
          <div className="hp31-carte hp31-etat">
            <span className="hp31-icone-rond hp31-icone-rouge"><Icone nom="alerte" /></span>
            <h2>Impossible de joindre le serveur</h2>
            <p>{messageErreur}</p>
            <button className="hp31-btn" onClick={() => charger()}>Réessayer</button>
          </div>
        </div>
      </div>
    );
  }

  const u = infos as InfosProfil;
  const appareil = infosAppareil();
  const aujourdhui = formaterDate(new Date().toISOString());
  const nomComplet = ((u.first_name || "") + " " + (u.last_name || "")).trim();

  const criteres = [
    { nom: "Téléphone vérifié", ok: u.is_phone_verified },
    { nom: "Adresse de livraison", ok: adresses.length > 0 },
    { nom: "E-mail renseigné", ok: Boolean((u.email || "").trim()) },
  ];
  const pourcentage = Math.round(
    (criteres.filter((c) => c.ok).length / criteres.length) * 100
  );

  const formInitial = JSON.stringify({
    prenom: u.first_name || "",
    nom: u.last_name || "",
    email: u.email || "",
    telephone: u.phone || "",
  });
  const formulaireModifie = JSON.stringify(form) !== formInitial;

  const attenduConfirmation = (u.email || "").trim().toLowerCase() ||
    ("@" + (u.username || "").toLowerCase());

  async function enregistrerProfil(e: FormEvent) {
    e.preventDefault();
    setInfosEnCours(true);
    setErreursInfos({});
    setErreurGlobaleInfos("");
    setSuccesInfos("");
    try {
      const reponse = await apiFetch("/auth/me/", {
        method: "PATCH",
        body: JSON.stringify({
          first_name: form.prenom,
          last_name: form.nom,
          email: form.email,
          phone: form.telephone,
        }),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreursInfos(analyse.champs);
        setErreurGlobaleInfos(analyse.globale || "Modification refusée.");
        return;
      }
      const misAJour = corps as InfosProfil;
      setInfos(misAJour);
      setSuccesInfos("Modifications enregistrées.");
    } catch (err) {
      setErreurGlobaleInfos(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setInfosEnCours(false);
    }
  }

  function annulerProfil() {
    if (!infos) return;
    setForm({
      prenom: infos.first_name || "",
      nom: infos.last_name || "",
      email: infos.email || "",
      telephone: infos.phone || "",
    });
    setErreursInfos({});
    setErreurGlobaleInfos("");
    setSuccesInfos("");
  }

  function ouvrirFormulaireAdresse(a: Adresse | null) {
    setErreursAdresse({});
    setMessageAdresses("");
    if (a) {
      setFormAdresse({
        id: a.id,
        libelle: a.libelle,
        destinataire: a.destinataire,
        telephone: a.telephone,
        ville: a.ville,
        quartier: a.quartier,
        principale: a.principale,
      });
    } else {
      setFormAdresse({
        libelle: "",
        destinataire: nomComplet || u.username,
        telephone: u.phone || "",
        ville: "Dakar",
        quartier: "",
        principale: adresses.length === 0,
      });
    }
  }

  async function enregistrerAdresse(e: FormEvent) {
    e.preventDefault();
    if (!formAdresse) return;
    setAdresseEnCours(true);
    setErreursAdresse({});
    setMessageAdresses("");
    const corps = {
      libelle: formAdresse.libelle,
      destinataire: formAdresse.destinataire,
      telephone: formAdresse.telephone,
      ville: formAdresse.ville,
      quartier: formAdresse.quartier,
      principale: formAdresse.principale,
    };
    try {
      const reponse = formAdresse.id
        ? await apiFetch("/auth/adresses/" + formAdresse.id + "/", {
            method: "PATCH",
            body: JSON.stringify(corps),
          })
        : await apiFetch("/auth/adresses/", {
            method: "POST",
            body: JSON.stringify(corps),
          });
      const analyse = lireErreurs400(await reponse.json().catch(() => null));
      if (!reponse.ok) {
        setErreursAdresse(analyse.champs);
        setMessageAdresses(analyse.globale || "Adresse refusée — vérifiez les champs.");
        return;
      }
      setFormAdresse(null);
      await chargerAdresses();
      await charger();
    } catch (err) {
      setMessageAdresses(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setAdresseEnCours(false);
    }
  }

  async function definirPrincipale(a: Adresse) {
    setMessageAdresses("");
    try {
      const reponse = await apiFetch("/auth/adresses/" + a.id + "/", {
        method: "PATCH",
        body: JSON.stringify({ principale: true }),
      });
      if (!reponse.ok) {
        setMessageAdresses("Impossible de changer l'adresse principale.");
        return;
      }
      await chargerAdresses();
    } catch {
      setMessageAdresses("Le serveur ne répond pas.");
    }
  }

  function supprimerAdresse(a: Adresse) {
    setMessageAdresses("");
    if (suppressionAdresse !== a.id) {
      setSuppressionAdresse(a.id);
      if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
      minuteurSuppression.current = setTimeout(() => setSuppressionAdresse(null), 5000);
      return;
    }
    if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
    setSuppressionAdresse(null);
    apiFetch("/auth/adresses/" + a.id + "/", { method: "DELETE" })
      .then((reponse) => {
        if (!reponse.ok) {
          setMessageAdresses("Impossible de supprimer cette adresse.");
          return null;
        }
        return chargerAdresses();
      })
      .then(() => charger())
      .catch(() => setMessageAdresses("Le serveur ne répond pas."));
  }

  async function enregistrerMdp(e: FormEvent) {
    e.preventDefault();
    setMdpEnCours(true);
    setErreursMdp({});
    setErreurGlobaleMdp("");
    setSuccesMdp("");
    try {
      const reponse = await apiFetch("/auth/changer-mot-de-passe/", {
        method: "POST",
        body: JSON.stringify(mdp),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreursMdp(analyse.champs);
        setErreurGlobaleMdp(analyse.globale || "Changement refusé.");
        return;
      }
      setSuccesMdp("Mot de passe mis à jour avec succès.");
      setMdp({ ancien: "", nouveau: "", confirmation: "" });
    } catch (err) {
      setErreurGlobaleMdp(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setMdpEnCours(false);
    }
  }

  async function demanderCode() {
    setOtpEnCours(true);
    setErreurOtp("");
    setMessageOtp("");
    try {
      const donnees = await demanderOtp(u.username);
      setMessageOtp(donnees.detail);
      setCodeDev(donnees.code_dev || "");
    } catch (err) {
      setErreurOtp(
        err instanceof ErreurApi ? err.message : "Impossible d'émettre le code."
      );
    } finally {
      setOtpEnCours(false);
    }
  }

  async function validerCode() {
    setOtpEnCours(true);
    setErreurOtp("");
    try {
      const message = await verifierOtp(u.username, codeOtp);
      setMessageOtp(message);
      setCodeDev("");
      setCodeOtp("");
      await charger();
    } catch (err) {
      setErreurOtp(
        err instanceof ErreurApi ? err.message : "Code refusé — vérifiez et réessayez."
      );
    } finally {
      setOtpEnCours(false);
    }
  }

  async function supprimerCompte() {
    setSuppressionEnCours(true);
    setErreurSuppression("");
    try {
      const reponse = await apiFetch("/auth/supprimer-compte/", {
        method: "POST",
        body: JSON.stringify({ confirmation: confirmation.trim() }),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreurSuppression(
          analyse.globale || "Suppression refusée — vérifiez la confirmation."
        );
        return;
      }
      effacerTokens();
      window.location.assign("/");
    } catch (err) {
      setErreurSuppression(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setSuppressionEnCours(false);
    }
  }

  return (
    <div className="hp31-page">
      <div className="hp31-conteneur">
        <header className="hp31-hero">
          <div className="hp31-hero-principal">
            <div className="hp31-hero-avatar">
              {initiales(u)}
              {u.is_phone_verified ? (
                <span className="hp31-hero-avatar-badge"><Icone nom="coche" taille={11} /></span>
              ) : null}
            </div>
            <div className="hp31-hero-infos">
              <div className="hp31-hero-titre-ligne">
                <h1>{nomComplet || u.username}</h1>
                <span className="hp31-pilule-hero">@{u.username}</span>
                <span className="hp31-pilule-hero hp31-pilule-role">
                  {(u.role || "acheteur").toUpperCase()}
                </span>
              </div>
              <p className="hp31-hero-texte">
                Gérez vos informations personnelles, vos adresses de livraison
                et la sécurité de votre compte.
              </p>
              <div className="hp31-hero-chips">
                <span className={"hp31-chip" + (u.is_phone_verified ? "" : " hp31-chip-attention")}>
                  <Icone nom="smartphone" taille={14} />
                  {u.is_phone_verified ? "Téléphone vérifié" : "Téléphone non vérifié"}
                </span>
                <span className="hp31-chip">
                  <Icone nom="bouclier" taille={14} /> Fonds protégés par OTP
                </span>
                <span className="hp31-chip">
                  <Icone nom="coche" taille={14} /> Compte actif
                </span>
              </div>
            </div>
          </div>
          <div className="hp31-hero-stats">
            <div>
              <strong>{formaterDate(u.date_joined) || "—"}</strong>
              <span>Membre depuis</span>
            </div>
            <div>
              <strong>{libelleConnexion(u.last_login)}</strong>
              <span>Dernière connexion</span>
            </div>
            <div>
              <strong>{String(adresses.length)}</strong>
              <span>Adresse{adresses.length > 1 ? "s" : ""} enregistrée{adresses.length > 1 ? "s" : ""}</span>
            </div>
          </div>
        </header>

        <div className="hp31-grille">
          <aside className="hp31-colonne">
            <nav className="hp31-carte hp31-nav" aria-label="Sections du compte">
              <button
                type="button"
                className={onglet === "profil" ? "hp31-nav-item hp31-actif" : "hp31-nav-item"}
                onClick={() => setOnglet("profil")}
              >
                <Icone nom="utilisateur" />
                <span>Mon profil</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={onglet === "adresses" ? "hp31-nav-item hp31-actif" : "hp31-nav-item"}
                onClick={() => setOnglet("adresses")}
              >
                <Icone nom="epingle" />
                <span>Mes adresses</span>
                <span className="hp31-nav-compteur">{adresses.length}</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={onglet === "securite" ? "hp31-nav-item hp31-actif" : "hp31-nav-item"}
                onClick={() => setOnglet("securite")}
              >
                <Icone nom="bouclier" />
                <span>Sécurité &amp; protection</span>
                <span className={u.is_phone_verified ? "hp31-nav-pill hp31-nav-pill-otp" : "hp31-nav-pill hp31-nav-pill-attention"}>
                  {u.is_phone_verified ? "OTP" : "À activer"}
                </span>
                <Icone nom="chevron" taille={15} />
              </button>
            </nav>

            <section className="hp31-carte hp31-confiance">
              <div className="hp31-confiance-entete">
                <h2>Confiance &amp; vérification</h2>
                <strong>{pourcentage} %</strong>
              </div>
              <p className="hp31-confiance-sous">
                Complétez votre profil pour commander en toute confiance.
              </p>
              <div className="hp31-barre">
                <span style={{ width: pourcentage + "%" }} />
              </div>
              <ul>
                {criteres.map((critere) => (
                  <li key={critere.nom}>
                    <span className={critere.ok ? "hp31-cercle-ok" : "hp31-cercle-vide"}>
                      {critere.ok ? <Icone nom="coche" taille={11} /> : null}
                    </span>
                    <span className="hp31-critere-nom">{critere.nom}</span>
                    <span className={critere.ok ? "hp31-critere-etat hp31-etat-ok" : "hp31-critere-etat hp31-etat-attente"}>
                      {critere.ok ? "Validé" : "À faire"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </aside>

          <main className="hp31-contenu">
            {onglet === "profil" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Informations personnelles</h2>
                    <p>Ces informations identifient votre compte Hoolaare.</p>
                  </div>
                  <span className="hp31-pilule-neutre">Profil Hoolaare</span>
                </div>
                <form onSubmit={enregistrerProfil} noValidate>
                  <div className="hp31-form-grille">
                    <div>
                      <label htmlFor="hp31-prenom">Prénom</label>
                      <input
                        id="hp31-prenom"
                        value={form.prenom}
                        onChange={(e) => setForm({ ...form, prenom: e.target.value })}
                        placeholder="Votre prénom"
                      />
                      {erreursInfos.first_name && (
                        <p className="hp31-erreur-champ">{erreursInfos.first_name}</p>
                      )}
                    </div>
                    <div>
                      <label htmlFor="hp31-nom">Nom</label>
                      <input
                        id="hp31-nom"
                        value={form.nom}
                        onChange={(e) => setForm({ ...form, nom: e.target.value })}
                        placeholder="Votre nom"
                      />
                      {erreursInfos.last_name && (
                        <p className="hp31-erreur-champ">{erreursInfos.last_name}</p>
                      )}
                    </div>
                    <div>
                      <label htmlFor="hp31-email">Adresse e-mail</label>
                      <div className="hp31-champ-icone">
                        <span><Icone nom="courriel" taille={15} /></span>
                        <input
                          id="hp31-email"
                          type="email"
                          value={form.email}
                          onChange={(e) => setForm({ ...form, email: e.target.value })}
                          placeholder="vous@exemple.sn"
                        />
                      </div>
                      {erreursInfos.email && (
                        <p className="hp31-erreur-champ">{erreursInfos.email}</p>
                      )}
                    </div>
                    <div>
                      <div className="hp31-label-ligne">
                        <label htmlFor="hp31-telephone">Téléphone mobile</label>
                        <span className={u.is_phone_verified ? "hp31-note-verifie" : "hp31-note-attention"}>
                          {u.is_phone_verified ? "Vérifié" : "Non vérifié"}
                        </span>
                      </div>
                      <div className="hp31-champ-icone">
                        <span><Icone nom="smartphone" taille={15} /></span>
                        <input
                          id="hp31-telephone"
                          value={form.telephone}
                          onChange={(e) => setForm({ ...form, telephone: e.target.value })}
                          placeholder="+221 77 000 00 00"
                        />
                      </div>
                      {erreursInfos.phone && (
                        <p className="hp31-erreur-champ">{erreursInfos.phone}</p>
                      )}
                    </div>
                    <div className="hp31-champ-large">
                      <label htmlFor="hp31-username">Identifiant</label>
                      <input id="hp31-username" value={"@" + u.username} disabled readOnly />
                      <p className="hp31-note-champ">Votre identifiant est votre nom d&apos;utilisateur public — non modifiable.</p>
                    </div>
                  </div>
                  {succesInfos && <p className="hp31-succes-ligne">{succesInfos}</p>}
                  {erreurGlobaleInfos && <p className="hp31-erreur-globale">{erreurGlobaleInfos}</p>}
                  <div className="hp31-form-footer">
                    <span>Membre depuis le {formaterDate(u.date_joined) || "—"}</span>
                    <div className="hp31-boutons-droite">
                      <button type="button" className="hp31-btn-blanc" onClick={annulerProfil}>
                        Annuler
                      </button>
                      <button className="hp31-btn" disabled={!formulaireModifie || infosEnCours}>
                        {infosEnCours ? "Enregistrement…" : "Enregistrer les modifications"}
                      </button>
                    </div>
                  </div>
                </form>
              </section>
            )}

            {onglet === "adresses" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Adresses de livraison</h2>
                    <p>Lieux de livraison et points de retrait de vos commandes.</p>
                  </div>
                  <button className="hp31-btn" onClick={() => ouvrirFormulaireAdresse(null)}>
                    <Icone nom="plus" taille={15} /> Ajouter une adresse
                  </button>
                </div>

                {formAdresse && (
                  <form className="hp31-form-adresse" onSubmit={enregistrerAdresse} noValidate>
                    <h3>{formAdresse.id ? "Modifier l'adresse" : "Nouvelle adresse"}</h3>
                    <div className="hp31-form-grille">
                      <div>
                        <label htmlFor="hp31-ad-libelle">Libellé</label>
                        <input
                          id="hp31-ad-libelle"
                          value={formAdresse.libelle}
                          onChange={(e) => setFormAdresse({ ...formAdresse, libelle: e.target.value })}
                          placeholder="Maison, Atelier, Dépôt…"
                        />
                        {erreursAdresse.libelle && <p className="hp31-erreur-champ">{erreursAdresse.libelle}</p>}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-destinataire">Destinataire</label>
                        <input
                          id="hp31-ad-destinataire"
                          value={formAdresse.destinataire}
                          onChange={(e) => setFormAdresse({ ...formAdresse, destinataire: e.target.value })}
                          placeholder="Nom du destinataire"
                        />
                        {erreursAdresse.destinataire && <p className="hp31-erreur-champ">{erreursAdresse.destinataire}</p>}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-telephone">Téléphone</label>
                        <input
                          id="hp31-ad-telephone"
                          value={formAdresse.telephone}
                          onChange={(e) => setFormAdresse({ ...formAdresse, telephone: e.target.value })}
                          placeholder="+221 77 000 00 00"
                        />
                        {erreursAdresse.telephone && <p className="hp31-erreur-champ">{erreursAdresse.telephone}</p>}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-ville">Ville</label>
                        <select
                          id="hp31-ad-ville"
                          value={formAdresse.ville}
                          onChange={(e) => setFormAdresse({ ...formAdresse, ville: e.target.value })}
                        >
                          {VILLES.map((ville) => (
                            <option key={ville} value={ville}>{ville}</option>
                          ))}
                        </select>
                        {erreursAdresse.ville && <p className="hp31-erreur-champ">{erreursAdresse.ville}</p>}
                      </div>
                      <div className="hp31-champ-large">
                        <label htmlFor="hp31-ad-quartier">Quartier / rue</label>
                        <input
                          id="hp31-ad-quartier"
                          value={formAdresse.quartier}
                          onChange={(e) => setFormAdresse({ ...formAdresse, quartier: e.target.value })}
                          placeholder="Rue 14 X Avenue Blaise Diagne, Médina…"
                        />
                        {erreursAdresse.quartier && <p className="hp31-erreur-champ">{erreursAdresse.quartier}</p>}
                      </div>
                    </div>
                    <label className="hp31-interrupteur-ligne">
                      <input
                        type="checkbox"
                        checked={formAdresse.principale}
                        onChange={(e) => setFormAdresse({ ...formAdresse, principale: e.target.checked })}
                      />
                      <span>Définir comme adresse principale</span>
                    </label>
                    {messageAdresses && <p className="hp31-erreur-globale">{messageAdresses}</p>}
                    <div className="hp31-boutons-droite hp31-form-footer-fin">
                      <button type="button" className="hp31-btn-blanc" onClick={() => setFormAdresse(null)}>
                        Annuler
                      </button>
                      <button className="hp31-btn" disabled={adresseEnCours}>
                        {adresseEnCours ? "Enregistrement…" : "Enregistrer l'adresse"}
                      </button>
                    </div>
                  </form>
                )}

                {adresses.length === 0 && !formAdresse ? (
                  <div className="hp31-vide">
                    <span className="hp31-icone-rond"><Icone nom="epingle" /></span>
                    <p>Aucune adresse enregistrée pour le moment.</p>
                    <p className="hp31-vide-sous">Ajoutez-en une pour accélérer vos prochaines commandes.</p>
                  </div>
                ) : (
                  <div className="hp31-grille-adresses">
                    {adresses.map((a) => (
                      <article
                        key={a.id}
                        className={"hp31-carte-adresse" + (a.principale ? " hp31-carte-adresse-principale" : "")}
                      >
                        <header>
                          <h3>{a.libelle}</h3>
                          <span className={a.principale ? "hp31-pilule-principale" : "hp31-pilule-neutre"}>
                            {a.principale ? "Principale" : "Adresse"}
                          </span>
                        </header>
                        <p>{a.destinataire}</p>
                        <p>{a.quartier} — {a.ville}</p>
                        <footer>
                          <strong>{a.telephone}</strong>
                          <div className="hp31-actions-adresse">
                            {!a.principale && (
                              <button type="button" onClick={() => definirPrincipale(a)}>
                                Définir principale
                              </button>
                            )}
                            <button type="button" onClick={() => ouvrirFormulaireAdresse(a)}>
                              Modifier
                            </button>
                            <button
                              type="button"
                              className={suppressionAdresse === a.id ? "hp31-lien-rouge-fort" : "hp31-lien-rouge"}
                              onClick={() => supprimerAdresse(a)}
                            >
                              {suppressionAdresse === a.id ? "Confirmer la suppression" : "Supprimer"}
                            </button>
                          </div>
                        </footer>
                      </article>
                    ))}
                  </div>
                )}

                {!formAdresse && messageAdresses && (
                  <p className="hp31-erreur-globale">{messageAdresses}</p>
                )}
              </section>
            )}

            {onglet === "securite" && (
              <>
                <section className="hp31-carte">
                  <div className="hp31-carte-entete">
                    <div>
                      <h2>Sécurité &amp; protection du compte</h2>
                      <p>Sécurisez vos connexions et vos transactions.</p>
                    </div>
                  </div>

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond"><Icone nom="cle" /></span>
                    <div className="hp31-ligne-texte">
                      <h3>Mot de passe</h3>
                      <p>Modifiez régulièrement votre mot de passe pour protéger votre compte.</p>
                    </div>
                    <button
                      type="button"
                      className="hp31-btn-blanc"
                      onClick={() => { setPanneauMdp(!panneauMdp); setPanneauOtp(false); }}
                    >
                      Modifier le mot de passe
                    </button>
                  </div>

                  {panneauMdp && (
                    <form className="hp31-panneau" onSubmit={enregistrerMdp} noValidate>
                      <div className="hp31-form-grille">
                        <div>
                          <label htmlFor="hp31-mdp-ancien">Mot de passe actuel</label>
                          <input
                            id="hp31-mdp-ancien"
                            type="password"
                            value={mdp.ancien}
                            onChange={(e) => setMdp({ ...mdp, ancien: e.target.value })}
                            autoComplete="current-password"
                          />
                          {erreursMdp.ancien && <p className="hp31-erreur-champ">{erreursMdp.ancien}</p>}
                        </div>
                        <div>
                          <label htmlFor="hp31-mdp-nouveau">Nouveau mot de passe</label>
                          <input
                            id="hp31-mdp-nouveau"
                            type="password"
                            value={mdp.nouveau}
                            onChange={(e) => setMdp({ ...mdp, nouveau: e.target.value })}
                            autoComplete="new-password"
                          />
                          {erreursMdp.nouveau && <p className="hp31-erreur-champ">{erreursMdp.nouveau}</p>}
                        </div>
                        <div>
                          <label htmlFor="hp31-mdp-confirmation">Confirmer le nouveau mot de passe</label>
                          <input
                            id="hp31-mdp-confirmation"
                            type="password"
                            value={mdp.confirmation}
                            onChange={(e) => setMdp({ ...mdp, confirmation: e.target.value })}
                            autoComplete="new-password"
                          />
                          {erreursMdp.confirmation && <p className="hp31-erreur-champ">{erreursMdp.confirmation}</p>}
                        </div>
                      </div>
                      {succesMdp && <p className="hp31-succes-ligne">{succesMdp}</p>}
                      {erreurGlobaleMdp && <p className="hp31-erreur-globale">{erreurGlobaleMdp}</p>}
                      <div className="hp31-boutons-droite">
                        <button
                          type="button"
                          className="hp31-btn-blanc"
                          onClick={() => { setPanneauMdp(false); setErreursMdp({}); setErreurGlobaleMdp(""); setSuccesMdp(""); }}
                        >
                          Annuler
                        </button>
                        <button className="hp31-btn" disabled={mdpEnCours}>
                          {mdpEnCours ? "Mise à jour…" : "Mettre à jour"}
                        </button>
                      </div>
                    </form>
                  )}

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond"><Icone nom="smartphone" /></span>
                    <div className="hp31-ligne-texte">
                      <h3>
                        Double authentification (OTP SMS)
                        <span className={u.is_phone_verified ? "hp31-pilule-validee" : "hp31-pilule-attente"}>
                          {u.is_phone_verified ? "Activée" : "À activer"}
                        </span>
                      </h3>
                      <p>
                        Un code unique est envoyé au {masqueTelephone(u.phone)} à chaque
                        nouvelle connexion.
                      </p>
                    </div>
                    <button
                      type="button"
                      className="hp31-btn-blanc"
                      onClick={() => { setPanneauOtp(!panneauOtp); setPanneauMdp(false); }}
                    >
                      {u.is_phone_verified ? "Gérer" : "Vérifier maintenant"}
                    </button>
                  </div>

                  {panneauOtp && (
                    <div className="hp31-panneau">
                      <p className="hp31-panneau-texte">
                        Recevez un code à 6 chiffres, puis saisissez-le pour vérifier
                        votre numéro de téléphone.
                      </p>
                      <div className="hp31-boutons-droite">
                        <button className="hp31-btn-blanc" onClick={demanderCode} disabled={otpEnCours}>
                          {otpEnCours ? "Envoi…" : "Recevoir un code"}
                        </button>
                      </div>
                      {messageOtp && <p className="hp31-succes-ligne">{messageOtp}</p>}
                      {codeDev && (
                        <p className="hp31-note-dev">
                          Mode développement — code OTP : <strong>{codeDev}</strong>
                        </p>
                      )}
                      {codeDev && (
                        <div className="hp31-otp-ligne">
                          <input
                            value={codeOtp}
                            onChange={(e) => setCodeOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                            placeholder="Code à 6 chiffres"
                            inputMode="numeric"
                            maxLength={6}
                          />
                          <button className="hp31-btn" onClick={validerCode} disabled={otpEnCours || codeOtp.length !== 6}>
                            Valider le code
                          </button>
                        </div>
                      )}
                      {erreurOtp && <p className="hp31-erreur-globale">{erreurOtp}</p>}
                    </div>
                  )}

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond hp31-icone-neutre"><Icone nom="bouclier" /></span>
                    <div className="hp31-ligne-texte">
                      <h3>
                        Confirmation OTP avant retrait Wave / Orange Money
                        <span className="hp31-pilule-bientot">Bientôt</span>
                      </h3>
                      <p>Empêche tout changement de numéro de versement sans validation par SMS.</p>
                    </div>
                    <span className="hp31-interrupteur hp31-interrupteur-off" aria-hidden="true">
                      <span />
                    </span>
                  </div>

                  <div className="hp31-appareils">
                    <h3>Appareils connectés récemment</h3>
                    <div className="hp31-ligne-appareil">
                      <span className="hp31-icone-rond"><Icone nom="ordinateur" /></span>
                      <div>
                        <strong>{appareil.navigateur}{appareil.systeme ? " · " + appareil.systeme : ""}</strong>
                        <span className="hp31-lien-teal">Session actuelle</span>
                      </div>
                      <time>{aujourdhui}</time>
                    </div>
                    <p className="hp31-appareils-note">
                      Les autres sessions apparaîtront ici prochainement.
                    </p>
                  </div>
                </section>

                <section className="hp31-carte hp31-carte-danger">
                  <div className="hp31-carte-entete">
                    <div className="hp31-danger-entete">
                      <span className="hp31-icone-rond hp31-icone-rouge"><Icone nom="alerte" /></span>
                      <div>
                        <h2>Supprimer le compte</h2>
                        <p>La suppression est définitive et irréversible.</p>
                      </div>
                    </div>
                    {!panneauSuppression && (
                      <button
                        type="button"
                        className="hp31-btn-rouge-bord"
                        onClick={() => { setPanneauSuppression(true); setErreurSuppression(""); }}
                      >
                        Supprimer mon compte
                      </button>
                    )}
                  </div>
                  <p className="hp31-danger-texte">
                    Comme sur GitHub ou Vercel, cette action efface définitivement votre
                    compte : informations personnelles, adresses et données associées.
                    Elle ne peut pas être annulée.
                  </p>
                  {panneauSuppression && (
                    <div className="hp31-panneau-danger">
                      <label htmlFor="hp31-confirmation">
                        Tapez <strong>{attenduConfirmation}</strong> pour confirmer
                      </label>
                      <input
                        id="hp31-confirmation"
                        value={confirmation}
                        onChange={(e) => setConfirmation(e.target.value)}
                        placeholder={u.email ? "Votre adresse e-mail" : "@" + u.username}
                      />
                      <div className="hp31-boutons-droite">
                        <button
                          type="button"
                          className="hp31-btn-blanc"
                          onClick={() => { setPanneauSuppression(false); setConfirmation(""); setErreurSuppression(""); }}
                        >
                          Annuler
                        </button>
                        <button
                          className="hp31-btn-rouge"
                          disabled={confirmation.trim().toLowerCase() !== attenduConfirmation || suppressionEnCours}
                          onClick={supprimerCompte}
                        >
                          {suppressionEnCours ? "Suppression…" : "Je confirme la suppression définitive"}
                        </button>
                      </div>
                      {erreurSuppression && <p className="hp31-erreur-globale">{erreurSuppression}</p>}
                    </div>
                  )}
                </section>
              </>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}
'''

CSS_BLOC = r'''
/* ===================== Lot 31 page profil — début ===================== */

.hp31-page {
  --hp31-fond: #f4f6fa;
  --hp31-carte: #ffffff;
  --hp31-bordure: #e7ecf3;
  --hp31-texte: #1b3050;
  --hp31-texte-2: #47586f;
  --hp31-mute: #8593a8;
  --hp31-teal: #0e7c7b;
  --hp31-teal-fonce: #0b6766;
  --hp31-teal-clair: #f5fcfb;
  --hp31-teal-bordure: #c9e8e3;
  --hp31-navy: #16263f;
  --hp31-navy-2: #1d3858;
  --hp31-teal-nuit: #10444f;
  --hp31-rouge: #dc2626;
  --hp31-rouge-fonce: #b91c1c;
  --hp31-rouge-fond: #fef2f2;
  --hp31-rouge-bordure: #fecaca;
  --hp31-ambre: #b45309;
  --hp31-ambre-fond: #fef3c7;

  background: var(--hp31-fond);
  min-height: 100vh;
  color: var(--hp31-texte);
  font-size: 14px;
}

.hp31-conteneur {
  max-width: 1140px;
  margin: 0 auto;
  padding: 24px 20px 64px;
}

.hp31-conteneur-etroit { max-width: 640px; }

/* --- Héros ------------------------------------------------------------ */
.hp31-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  padding: 28px 30px;
  border-radius: 18px;
  background: linear-gradient(105deg, var(--hp31-navy) 0%, var(--hp31-navy-2) 48%, var(--hp31-teal-nuit) 100%);
  color: #ffffff;
}

.hp31-hero-principal { display: flex; align-items: center; gap: 20px; min-width: 0; }

.hp31-hero-avatar {
  position: relative;
  width: 74px;
  height: 74px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 18px;
  background: rgba(10, 46, 56, 0.55);
  border: 2px solid #2aa9a5;
  color: #7fe0db;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.hp31-hero-avatar-badge {
  position: absolute;
  right: -7px;
  bottom: -7px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--hp31-teal);
  border: 2px solid rgba(255, 255, 255, 0.9);
  color: #ffffff;
}

.hp31-hero-titre-ligne { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }

.hp31-hero-infos h1 {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.2px;
  color: #ffffff;
}

.hp31-pilule-hero {
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.18);
  font-size: 12px;
  font-weight: 600;
  color: #e7f0f2;
}

.hp31-pilule-role { color: #9be3dd; border-color: rgba(42, 169, 165, 0.5); }

.hp31-hero-texte {
  margin: 8px 0 12px;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.72);
  max-width: 520px;
}

.hp31-hero-chips { display: flex; flex-wrap: wrap; gap: 8px; }

.hp31-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.16);
  font-size: 12.5px;
  font-weight: 600;
  color: #eaf4f4;
}

.hp31-chip svg { color: #7fe0db; }
.hp31-chip-attention { color: #ffe4b5; border-color: rgba(254, 243, 199, 0.35); }
.hp31-chip-attention svg { color: #fcd34d; }

.hp31-hero-stats { display: flex; gap: 34px; flex-shrink: 0; text-align: right; }

.hp31-hero-stats strong { display: block; font-size: 20px; font-weight: 700; color: #ffffff; }
.hp31-hero-stats span { display: block; margin-top: 3px; font-size: 11.5px; color: rgba(255, 255, 255, 0.62); }

/* --- Grille générale --------------------------------------------------- */
.hp31-grille {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 22px;
  align-items: start;
  margin-top: 22px;
}

.hp31-colonne { display: flex; flex-direction: column; gap: 18px; }

/* --- Cartes ------------------------------------------------------------ */
.hp31-carte {
  background: var(--hp31-carte);
  border: 1px solid var(--hp31-bordure);
  border-radius: 14px;
  padding: 22px 24px;
}

.hp31-carte-entete {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.hp31-carte-entete h2 { margin: 0; font-size: 16.5px; font-weight: 700; color: var(--hp31-texte); }
.hp31-carte-entete p { margin: 4px 0 0; font-size: 12.5px; color: var(--hp31-mute); }

.hp31-pilule-neutre {
  padding: 4px 10px;
  border-radius: 999px;
  background: #eef2f7;
  color: var(--hp31-texte-2);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
}

/* --- Navigation latérale ------------------------------------------------ */
.hp31-nav { padding: 10px; display: flex; flex-direction: column; gap: 4px; }

.hp31-nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 11px 12px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--hp31-texte-2);
  font-size: 13.5px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
}

.hp31-nav-item svg:first-child { color: var(--hp31-mute); }
.hp31-nav-item > span:nth-of-type(1), .hp31-nav-item > span:only-of-type { flex: 1; }
.hp31-nav-item > svg:last-child { color: #c3cddc; margin-left: auto; }
.hp31-nav-item:hover { background: #f4f7fa; }

.hp31-nav-item.hp31-actif { background: #eef7f6; color: var(--hp31-teal-fonce); font-weight: 600; }
.hp31-nav-item.hp31-actif svg { color: var(--hp31-teal); }

.hp31-nav-compteur {
  flex: 0 0 auto;
  margin-left: auto;
  min-width: 22px;
  padding: 2px 7px;
  border-radius: 999px;
  background: #eef2f7;
  color: var(--hp31-texte-2);
  font-size: 11.5px;
  font-weight: 700;
  text-align: center;
}

.hp31-nav-item.hp31-actif .hp31-nav-compteur { background: #d5efec; color: var(--hp31-teal-fonce); }

.hp31-nav-pill {
  flex: 0 0 auto;
  margin-left: auto;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
}

.hp31-nav-pill-otp { background: #d5efec; color: var(--hp31-teal-fonce); }
.hp31-nav-pill-attention { background: var(--hp31-ambre-fond); color: var(--hp31-ambre); }
.hp31-nav-item.hp31-actif .hp31-nav-pill { margin-left: auto; }

/* --- Confiance ----------------------------------------------------------- */
.hp31-confiance-entete { display: flex; align-items: center; justify-content: space-between; }
.hp31-confiance-entete h2 { margin: 0; font-size: 14.5px; font-weight: 700; }
.hp31-confiance-entete strong { color: var(--hp31-teal); font-size: 14px; font-weight: 700; }
.hp31-confiance-sous { margin: 4px 0 12px; font-size: 12px; color: var(--hp31-mute); }

.hp31-barre { height: 6px; border-radius: 999px; background: var(--hp31-bordure); overflow: hidden; }
.hp31-barre span { display: block; height: 100%; border-radius: 999px; background: var(--hp31-teal); transition: width 0.3s ease; }

.hp31-confiance ul { list-style: none; margin: 14px 0 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.hp31-confiance li { display: flex; align-items: center; gap: 9px; font-size: 12.5px; }

.hp31-cercle-ok, .hp31-cercle-vide {
  width: 18px; height: 18px; flex: 0 0 auto;
  border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
}
.hp31-cercle-ok { background: var(--hp31-teal); color: #ffffff; }
.hp31-cercle-vide { border: 1.5px dashed #c3cddc; }
.hp31-critere-nom { flex: 1; color: var(--hp31-texte-2); }
.hp31-critere-etat { font-size: 11.5px; font-weight: 600; }
.hp31-etat-ok { color: var(--hp31-teal); }
.hp31-etat-attente { color: var(--hp31-ambre); }

/* --- Formulaires ---------------------------------------------------------- */
.hp31-form-grille { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 18px; }
.hp31-champ-large { grid-column: 1 / -1; }

.hp31-form-grille label, .hp31-form-adresse label, .hp31-panneau label, .hp31-panneau-danger label {
  display: block;
  margin-bottom: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: #33455f;
}

.hp31-label-ligne { display: flex; align-items: center; justify-content: space-between; }
.hp31-note-verifie { font-size: 11.5px; font-weight: 600; color: var(--hp31-teal); }
.hp31-note-attention { font-size: 11.5px; font-weight: 600; color: var(--hp31-ambre); }

.hp31-form-grille input, .hp31-form-adresse input, .hp31-form-adresse select,
.hp31-panneau input, .hp31-panneau-danger input {
  width: 100%;
  padding: 11px 12px;
  border: 1px solid #d8e0ea;
  border-radius: 10px;
  background: #ffffff;
  color: var(--hp31-texte);
  font-size: 14px;
  font-family: inherit;
}

.hp31-form-grille input::placeholder, .hp31-form-adresse input::placeholder,
.hp31-panneau input::placeholder, .hp31-panneau-danger input::placeholder { color: #a8b4c4; }

.hp31-form-grille input:focus, .hp31-form-adresse input:focus, .hp31-form-adresse select:focus,
.hp31-panneau input:focus, .hp31-panneau-danger input:focus {
  outline: none;
  border-color: var(--hp31-teal);
  box-shadow: 0 0 0 3px rgba(14, 124, 123, 0.12);
}

.hp31-form-grille input:disabled {
  background: #f1f4f8;
  color: #8494ab;
  cursor: not-allowed;
}

.hp31-champ-icone { position: relative; }
.hp31-champ-icone > span {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--hp31-teal-vif, #0e7c83);
  color: #0e7c83;
  display: inline-flex;
}
.hp31-champ-icone input { padding-left: 36px; }

.hp31-note-champ { margin: 6px 0 0; font-size: 12px; color: var(--hp31-mute); }
.hp31-erreur-champ { margin: 6px 0 0; font-size: 12px; font-weight: 500; color: var(--hp31-rouge); }
.hp31-erreur-globale { margin: 12px 0 0; font-size: 12.5px; font-weight: 600; color: var(--hp31-rouge); }
.hp31-succes-ligne { margin: 12px 0 0; font-size: 12.5px; font-weight: 600; color: var(--hp31-teal); }

.hp31-form-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--hp31-bordure);
}

.hp31-form-footer > span { font-size: 12.5px; color: var(--hp31-mute); }

/* --- Boutons ---------------------------------------------------------------- */
.hp31-btn, .hp31-btn-blanc, .hp31-btn-rouge, .hp31-btn-rouge-bord {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 10px 16px;
  border-radius: 10px;
  font-size: 13.5px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  border: 1px solid transparent;
  text-decoration: none;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.hp31-btn { background: var(--hp31-teal); color: #ffffff; }
.hp31-btn:hover { background: var(--hp31-teal-fonce); }

.hp31-btn-blanc { background: #ffffff; color: #33455f; border-color: #d8e0ea; }
.hp31-btn-blanc:hover { border-color: #b8c4d4; background: #f8fafc; }

.hp31-btn-rouge { background: var(--hp31-rouge); color: #ffffff; }
.hp31-btn-rouge:hover { background: var(--hp31-rouge-fonce); }

.hp31-btn-rouge-bord { background: #ffffff; color: var(--hp31-rouge); border-color: var(--hp31-rouge-bordure); }
.hp31-btn-rouge-bord:hover { background: var(--hp31-rouge-fond); }

.hp31-btn:disabled, .hp31-btn-blanc:disabled, .hp31-btn-rouge:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.hp31-boutons-droite { display: flex; justify-content: flex-end; gap: 10px; margin-top: 16px; }
.hp31-form-footer-fin { margin-top: 0; }

/* --- Adresses ------------------------------------------------------------------ */
.hp31-form-adresse {
  background: #f8fafc;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 18px;
  margin-bottom: 18px;
}

.hp31-form-adresse h3 { margin: 0 0 14px; font-size: 14px; font-weight: 700; }

.hp31-interrupteur-ligne {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 14px;
  font-size: 13px;
  font-weight: 500;
  color: var(--hp31-texte-2);
  cursor: pointer;
}

.hp31-interrupteur-ligne input { width: auto; accent-color: var(--hp31-teal); }

.hp31-grille-adresses { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }

.hp31-carte-adresse {
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.hp31-carte-adresse-principale { background: var(--hp31-teal-clair); border-color: var(--hp31-teal-bordure); }

.hp31-carte-adresse header { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.hp31-carte-adresse h3 { margin: 0; font-size: 14px; font-weight: 700; }
.hp31-carte-adresse p { margin: 0; font-size: 12.5px; color: var(--hp31-texte-2); }

.hp31-pilule-principale {
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--hp31-teal);
  color: #ffffff;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
  white-space: nowrap;
}

.hp31-carte-adresse footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 8px;
}

.hp31-carte-adresse footer strong { font-size: 13px; letter-spacing: 0.3px; }

.hp31-actions-adresse { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }

.hp31-actions-adresse button {
  border: 0;
  background: transparent;
  padding: 0;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--hp31-teal);
  cursor: pointer;
}

.hp31-actions-adresse button:hover { text-decoration: underline; }

.hp31-lien-rouge { color: #c2a2a2 !important; }
.hp31-lien-rouge-fort { color: var(--hp31-rouge) !important; }

.hp31-vide { padding: 30px 16px; text-align: center; color: var(--hp31-texte-2); }
.hp31-vide .hp31-icone-rond { margin: 0 auto 12px; }
.hp31-vide p { margin: 0; font-size: 13.5px; }
.hp31-vide-sous { margin-top: 4px !important; font-size: 12.5px !important; color: var(--hp31-mute) !important; }

/* --- Sécurité --------------------------------------------------------------------- */
.hp31-ligne-securite {
  display: flex;
  align-items: center;
  gap: 14px;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 14px 16px;
  margin-bottom: 12px;
}

.hp31-icone-rond {
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #eef7f6;
  color: var(--hp31-teal);
}

.hp31-icone-neutre { background: #eef2f7; color: var(--hp31-mute); }
.hp31-icone-rouge { background: var(--hp31-rouge-fond); color: var(--hp31-rouge); }

.hp31-ligne-texte { flex: 1; min-width: 0; }
.hp31-ligne-texte h3 { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 0; font-size: 14px; font-weight: 600; }
.hp31-ligne-texte p { margin: 4px 0 0; font-size: 12.5px; color: var(--hp31-mute); }

.hp31-pilule-validee {
  padding: 2px 9px;
  border-radius: 999px;
  background: #d5efec;
  color: var(--hp31-teal-fonce);
  font-size: 10.5px;
  font-weight: 700;
}

.hp31-pilule-attente {
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--hp31-ambre-fond);
  color: var(--hp31-ambre);
  font-size: 10.5px;
  font-weight: 700;
}

.hp31-pilule-bientot {
  padding: 2px 9px;
  border-radius: 999px;
  background: #eef2f7;
  color: var(--hp31-mute);
  font-size: 10.5px;
  font-weight: 700;
}

.hp31-interrupteur {
  position: relative;
  width: 44px;
  height: 24px;
  flex: 0 0 auto;
  border-radius: 999px;
  background: var(--hp31-teal);
}

.hp31-interrupteur span {
  position: absolute;
  top: 3px;
  right: 3px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #ffffff;
}

.hp31-interrupteur-off { background: #cbd5e1; }
.hp31-interrupteur-off span { right: auto; left: 3px; }

.hp31-panneau {
  background: #f8fafc;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 12px;
}

.hp31-panneau-texte { margin: 0 0 12px; font-size: 12.5px; color: var(--hp31-texte-2); }
.hp31-note-dev {
  margin: 10px 0 0;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--hp31-ambre-fond);
  color: var(--hp31-ambre);
  font-size: 12px;
}

.hp31-otp-ligne { display: flex; gap: 10px; margin-top: 12px; }
.hp31-otp-ligne input { max-width: 220px; letter-spacing: 3px; font-weight: 600; }

.hp31-appareils {
  background: #f6f8fb;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  margin-top: 16px;
}

.hp31-appareils h3 { margin: 0 0 12px; font-size: 13.5px; font-weight: 700; }

.hp31-ligne-appareil { display: flex; align-items: center; gap: 12px; }

.hp31-ligne-appareil > div { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.hp31-ligne-appareil strong { font-size: 13px; font-weight: 600; }
.hp31-lien-teal { font-size: 12px; font-weight: 600; color: var(--hp31-teal); }
.hp31-ligne-appareil time { font-size: 12px; color: var(--hp31-mute); }

.hp31-appareils-note { margin: 10px 0 0; font-size: 12px; color: var(--hp31-mute); }

/* --- Danger ------------------------------------------------------------------------ */
.hp31-carte-danger { border-color: var(--hp31-rouge-bordure); }

.hp31-danger-entete { display: flex; align-items: center; gap: 12px; }
.hp31-danger-entete .hp31-icone-rond { background: var(--hp31-rouge-fond); color: var(--hp31-rouge); }

.hp31-danger-texte { margin: 0; font-size: 12.5px; color: var(--hp31-texte-2); max-width: 640px; }

.hp31-panneau-danger {
  background: var(--hp31-rouge-fond);
  border: 1px solid var(--hp31-rouge-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  margin-top: 14px;
}

.hp31-panneau-danger label { color: var(--hp31-rouge-fonce); }
.hp31-panneau-danger label strong { letter-spacing: 0.3px; }

/* --- États de page ------------------------------------------------------------------- */
.hp31-attente { text-align: center; color: var(--hp31-mute); padding: 40px 20px; }

.hp31-etat {
  text-align: center;
  padding: 44px 32px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.hp31-etat .hp31-icone-rond { width: 46px; height: 46px; border-radius: 14px; margin-bottom: 8px; }
.hp31-etat h2 { margin: 0; font-size: 17px; font-weight: 700; }
.hp31-etat p { margin: 0; font-size: 13px; color: var(--hp31-mute); }
.hp31-etat .hp31-btn { margin-top: 14px; }

/* --- Responsive ------------------------------------------------------------------------ */
@media (max-width: 900px) {
  .hp31-grille { grid-template-columns: 1fr; }
  .hp31-hero { flex-direction: column; align-items: flex-start; }
  .hp31-hero-stats { text-align: left; gap: 24px; flex-wrap: wrap; }
  .hp31-form-grille { grid-template-columns: 1fr; }
  .hp31-grille-adresses { grid-template-columns: 1fr; }
  .hp31-carte { padding: 18px 16px; }
  .hp31-form-footer { flex-direction: column; align-items: flex-start; }
  .hp31-ligne-securite { flex-wrap: wrap; }
  .hp31-carte-entete { flex-wrap: wrap; }
}

/* ===================== Lot 31 page profil — fin ====================== */
'''

# ---------------------------------------------------------------------------
# PATCHS BACKEND
# ---------------------------------------------------------------------------

def patch_models():
    entete("Backend — models.py (modèle Adresse)")
    chemin = os.path.join(DOSSIER_BACK, "apps", "accounts", "models.py")
    if not faire(chemin, "models.py"):
        return
    texte = lire(chemin)
    if "\nclass Adresse(" in texte:
        print(OK, "modèle Adresse déjà présent — rien à faire")
        return
    sauvegarder(chemin)
    ajouter_fichier(chemin, MODELE_ADRESSE)
    print(OK, "modèle Adresse ajouté (CDC §6)")

def patch_serializers():
    entete("Backend — serializers.py (MonProfil, Adresses, Mot de passe)")
    chemin = os.path.join(DOSSIER_BACK, "apps", "accounts", "serializers.py")
    if not faire(chemin, "serializers.py"):
        return
    texte = lire(chemin)
    if "\nimport re" not in texte and not texte.startswith("import re"):
        sauvegarder(chemin)
        ecrire(chemin, "import re\n\n" + texte)
        print(OK, "import re ajouté aux serializers")
        texte = lire(chemin)
    a_maj = False
    if "class MonProfilSerializer" not in texte:
        sauvegarder(chemin)
        ajouter_fichier(chemin, MONPROFIL_SERIALIZER)
        print(OK, "MonProfilSerializer ajouté (équivalent lot23, GET+PATCH /auth/me/)")
        texte = lire(chemin)
        a_maj = True
    else:
        print(OK, "MonProfilSerializer déjà présent — inchangé")
    if "class AdresseSerializer" not in texte:
        if not a_maj:
            sauvegarder(chemin)
        ajouter_fichier(chemin, BLOC_SERIALISATEURS)
        print(OK, "AdresseSerializer + ChangementMotDePasseSerializer ajoutés")
        texte = lire(chemin)
    else:
        print(OK, "serializers lot31 déjà présents — inchangés")
    m = re.search(r"^from \.models import (.+)$", texte, re.M)
    if m and "Adresse" not in m.group(1):
        noms = sorted(set([n.strip() for n in m.group(1).split(",")] + ["Adresse"]))
        texte = texte[:m.start()] + "from .models import " + ", ".join(noms) + texte[m.end():]
        ecrire(chemin, texte)
        print(OK, "import Adresse ajouté aux serializers")

def block_classe(texte, nom_classe):
    """Retourne (debut, fin) du bloc `class nom_classe ...` jusqu'à la classe suivante."""
    m = re.search(r"^class\s+" + nom_classe + r"\b", texte, re.M)
    if not m:
        return None
    debut = m.start()
    m2 = re.search(r"^\nclass\s+\w+", texte[m.end():], re.M)
    fin = m.end() + m2.start() + 1 if m2 else len(texte)
    return (debut, fin)

def patch_views():
    entete("Backend — api/views.py (MonProfil modifiable + 4 vues lot31)")
    chemin = os.path.join(DOSSIER_BACK, "apps", "accounts", "api", "views.py")
    if not faire(chemin, "api/views.py"):
        return
    texte = lire(chemin)
    a_maj = False

    # 1. MonProfilView : doit être RetrieveUpdateAPIView avec MonProfilSerializer
    bornes = block_classe(texte, "MonProfilView")
    if bornes is None:
        sauvegarder(chemin)
        ajouter_fichier(chemin, "\n\n" + MONPROFIL_VUE)
        print(OK, "MonProfilView ajouté")
        texte = lire(chemin)
        a_maj = True
    elif "RetrieveUpdateAPIView" not in texte[bornes[0]:bornes[1]]:
        sauvegarder(chemin)
        texte = texte[:bornes[0]] + MONPROFIL_VUE + texte[bornes[1]:]
        ecrire(chemin, texte)
        print(OK, "MonProfilView remplacé par la version GET+PATCH (lot23/31)")
        texte = lire(chemin)
        a_maj = True
    else:
        print(OK, "MonProfilView déjà modifiable — inchangé")

    # 2. import serializers : garantir les 3 classes
    m = re.search(r"^from \.\.serializers import (.+)$", texte, re.M)
    if m:
        noms = [n.strip() for n in m.group(1).split(",")]
        manquants = [n for n in PATCH_IMPORT_SERIALIZERS if n not in noms]
        if manquants:
            if not a_maj:
                sauvegarder(chemin)
            nouveaux = sorted(set(noms + [n for n in PATCH_IMPORT_SERIALIZERS]))
            texte = texte[:m.start()] + "from ..serializers import " + ", ".join(nouveaux) + texte[m.end():]
            ecrire(chemin, texte)
            print(OK, "import serializers complété :", ", ".join(manquants))
            texte = lire(chemin)
            a_maj = True
        else:
            print(OK, "import serializers déjà complet")
    else:
        print(WARN, "ligne « from ..serializers import … » non reconnue — à vérifier")
        problemes.append("import serializers")

    # 3. import Adresse + ProtectedError
    m_modeles = re.search(r"^from \.\.models import (.+)$", texte, re.M)
    if m_modeles:
        noms_modeles = [n.strip() for n in m_modeles.group(1).split(",")]
        if "Adresse" not in noms_modeles:
            if not a_maj:
                sauvegarder(chemin)
            nouveaux_modeles = sorted(set(noms_modeles + ["Adresse"]))
            texte = (
                texte[:m_modeles.start()]
                + "from ..models import " + ", ".join(nouveaux_modeles)
                + texte[m_modeles.end():]
            )
            ecrire(chemin, texte)
            print(OK, "import Adresse ajouté aux vues")
            texte = lire(chemin)
            a_maj = True
        else:
            print(OK, "import Adresse déjà présent dans les vues")
    else:
        print(WARN, "ligne « from ..models import … » non reconnue dans les vues")
        problemes.append("import modeles vues")
    if "ProtectedError" not in texte:
        if not a_maj:
            sauvegarder(chemin)
        texte = texte.replace(
            "from django.core.exceptions import ValidationError",
            "from django.core.exceptions import ValidationError\nfrom django.db.models import ProtectedError",
            1,
        )
        ecrire(chemin, texte)
        print(OK, "import ProtectedError ajouté")
        texte = lire(chemin)
        a_maj = True

    # 4. les 4 vues lot31
    if "class AdresseListCreateView" not in texte:
        if not a_maj:
            sauvegarder(chemin)
        ajouter_fichier(chemin, BLOC_VUES)
        print(OK, "vues adresses + mot de passe + suppression ajoutées")
    else:
        print(OK, "vues lot31 déjà présentes — inchangées")

def patch_urls():
    entete("Backend — api/urls.py (4 nouvelles routes)")
    chemin = os.path.join(DOSSIER_BACK, "apps", "accounts", "api", "urls.py")
    if not faire(chemin, "api/urls.py"):
        return
    texte = lire(chemin)
    if "adresses/" in texte:
        print(OK, "routes lot31 déjà présentes — inchangées")
        return
    sauvegarder(chemin)
    ajouter_fichier(chemin, BLOC_URLS)
    print(OK, "routes ajoutées : /auth/adresses/, /auth/adresses/<id>/, changer-mot-de-passe/, supprimer-compte/")

def patch_admin():
    entete("Backend — admin.py (modèle Adresse)")
    chemin = os.path.join(DOSSIER_BACK, "apps", "accounts", "admin.py")
    if not faire(chemin, "admin.py"):
        return
    texte = lire(chemin)
    if "Adresse" in texte:
        print(OK, "admin déjà à jour — inchangé")
        return
    sauvegarder(chemin)
    ajouter_fichier(chemin, BLOC_ADMIN)
    print(OK, "Adresse enregistrée dans l'admin")

def patch_settings():
    entete("Backend — settings (SIMPLE_JWT UPDATE_LAST_LOGIN, tolérant)")
    cible = None
    for nom in ("dev.py", "base.py"):
        chemin = os.path.join(DOSSIER_BACK, "config", "settings", nom)
        if os.path.exists(chemin) and "SIMPLE_JWT" in lire(chemin):
            cible = chemin
            break
    if cible is None:
        print(WARN, "bloc SIMPLE_JWT introuvable — la date de connexion sera masquée")
        problemes.append("SIMPLE_JWT")
        return
    texte = lire(cible)
    if "UPDATE_LAST_LOGIN" in texte:
        print(OK, "UPDATE_LAST_LOGIN déjà présent — inchangé")
        return
    sauvegarder(cible)
    ajouter_fichier(cible, '\n\n# --- Lot 30/31 : date réelle de dernière connexion (page profil) ---\nSIMPLE_JWT["UPDATE_LAST_LOGIN"] = True\n')
    print(OK, "UPDATE_LAST_LOGIN ajouté à", os.path.basename(cible))

def migrations():
    entete("Backend — migrations (makemigrations + migrate)")
    manage = os.path.join(DOSSIER_BACK, "manage.py")
    if not os.path.exists(manage):
        print(WARN, "manage.py introuvable — lancez manuellement :")
        print("      cd backend && python manage.py makemigrations accounts && python manage.py migrate")
        problemes.append("migrations manuelles")
        return
    echec = False
    for commande in (
        [sys.executable, "manage.py", "makemigrations", "accounts"],
        [sys.executable, "manage.py", "migrate"],
    ):
        try:
            resultat = subprocess.run(
                commande, cwd=DOSSIER_BACK, capture_output=True, text=True, timeout=300
            )
            if resultat.returncode == 0:
                print(OK, " ".join(commande[2:]), "— terminé")
            else:
                print(WARN, "échec de :", " ".join(commande[2:]))
                detail = (resultat.stderr or "").strip().splitlines()
                for ligne in detail[:4]:
                    print("      " + ligne)
                problemes.append("migration")
                echec = True
        except Exception as erreur:
            print(WARN, "impossible d'exécuter", " ".join(commande[2:]), ":", erreur)
            problemes.append("migration")
            echec = True
    if echec:
        print("      -> lancez ensuite : cd backend && python manage.py makemigrations accounts && python manage.py migrate")

# ---------------------------------------------------------------------------
# PATCHS FRONTEND
# ---------------------------------------------------------------------------

def patch_feuille():
    entete("Frontend — feuille de style (bloc Lot 31 page profil)")
    if not faire(LAYOUT, "layout.tsx"):
        return None
    layout = lire(LAYOUT)
    m = re.search(r'import\s+["\']\./([\w\-.]+\.css)["\']', layout)
    if not m:
        print(ECHEC, "aucune import CSS reconnu dans layout.tsx")
        problemes.append("layout.css")
        return None
    feuille = os.path.join(os.path.dirname(LAYOUT), m.group(1))
    if not faire(feuille, m.group(1)):
        return None
    texte = lire(feuille)
    avant = len(texte)
    texte = retirer_bloc(texte, "Lot 28 page profil")
    texte = retirer_bloc(texte, "Lot 30 page profil")
    retire = avant - len(texte)
    # retrait de tout bloc lot31 déjà présent (réinséré une seule fois juste après)
    motif = re.compile(
        r"/\* =+ Lot 31 page profil — début =+ \*/.*?/\* =+ Lot 31 page profil — fin =+ \*/\n?",
        re.S,
    )
    nb_lot31 = len(motif.findall(texte))
    texte = motif.sub("", texte)
    texte = texte.rstrip() + "\n\n" + CSS_BLOC.rstrip() + "\n"
    sauvegarder(feuille)
    ecrire(feuille, texte)
    if retire:
        print(OK, "ancien(s) bloc(s) lot28/lot30 retiré(s) (", retire, "caractères )")
    if nb_lot31:
        print(OK, str(nb_lot31), "bloc(s) lot31 déjà présent(s) dédoublonné(s)")
    print(OK, "bloc « Lot 31 page profil » ajouté à", m.group(1))
    return feuille

def patch_page():
    entete("Frontend — page /profile (réécriture complète)")
    os.makedirs(os.path.dirname(PAGE), exist_ok=True)
    if os.path.exists(PAGE):
        sauvegarder(PAGE)
    ecrire(PAGE, PAGE_TSX)
    print(OK, "profile/page.tsx réécrite (héros Stitch, sidebar, adresses, sécurité, suppression)")

# ---------------------------------------------------------------------------
# AUTO-CONTRÔLE
# ---------------------------------------------------------------------------

def verifications():
    entete("Auto-contrôle")
    points = []

    def verifier(condition, label):
        print(OK if condition else ECHEC, label)
        if not condition:
            problemes.append(label)

    if os.path.exists(PAGE):
        page = lire(PAGE)
        verifier("hp31-hero" in page, "page.tsx : héros hp31 présent")
        verifier("supprimer-compte" in page, "page.tsx : suppression de compte branchée")
        verifier("changer-mot-de-passe" in page, "page.tsx : changement de mot de passe branché")
        verifier("/auth/adresses/" in page, "page.tsx : adresses branchées")
    else:
        verifier(False, "page.tsx existe")

    feuille = os.path.join(DOSSIER_FRONT, "src", "app", "globals.css")
    candidats = [feuille]
    if os.path.exists(LAYOUT):
        m = re.search(r'import\s+["\']\./([\w\-.]+\.css)["\']', lire(LAYOUT))
        if m:
            candidats.insert(0, os.path.join(os.path.dirname(LAYOUT), m.group(1)))
    trouve_css = any("Lot 31 page profil" in lire(c) for c in candidats if os.path.exists(c))
    verifier(trouve_css, "bloc CSS « Lot 31 page profil » présent dans la feuille")

    models = os.path.join(DOSSIER_BACK, "apps", "accounts", "models.py")
    if os.path.exists(models):
        verifier("class Adresse(" in lire(models), "models.py : modèle Adresse")
    serializers = os.path.join(DOSSIER_BACK, "apps", "accounts", "serializers.py")
    if os.path.exists(serializers):
        texte = lire(serializers)
        verifier("class AdresseSerializer" in texte, "serializers.py : AdresseSerializer")
        verifier("class ChangementMotDePasseSerializer" in texte, "serializers.py : ChangementMotDePasseSerializer")
    vues = os.path.join(DOSSIER_BACK, "apps", "accounts", "api", "views.py")
    if os.path.exists(vues):
        texte = lire(vues)
        verifier("class AdresseListCreateView" in texte, "views.py : AdresseListCreateView")
        verifier("class SuppressionCompteView" in texte, "views.py : SuppressionCompteView")
        verifier("class ChangementMotDePasseView" in texte, "views.py : ChangementMotDePasseView")
        verifier("RetrieveUpdateAPIView" in texte, "views.py : MonProfilView modifiable (GET+PATCH)")
    urls = os.path.join(DOSSIER_BACK, "apps", "accounts", "api", "urls.py")
    if os.path.exists(urls):
        texte = lire(urls)
        verifier("adresses/" in texte, "urls.py : routes adresses")
        verifier("supprimer-compte/" in texte, "urls.py : route supprimer-compte")

def main():
    print("==============================================")
    print("  lot31 — page /profile complète (Stitch)")
    print("==============================================")
    if not os.path.isdir(DOSSIER_FRONT) or not os.path.isdir(DOSSIER_BACK):
        print(ECHEC, "lancez ce script À LA RACINE du monorepo (dossiers frontend/ et backend/ attendus).")
        sys.exit(1)

    patch_models()
    patch_serializers()
    patch_views()
    patch_urls()
    patch_admin()
    patch_settings()
    patch_feuille()
    patch_page()
    verifications()
    migrations()

    print("\n==============================================")
    if problemes:
        print("TERMINE AVEC AVERTISSEMENTS :", len(problemes))
        for p in problemes:
            print("  -", p)
        print("Relancez ce script après correction si besoin (il est idempotent).")
    else:
        print("TOUT EST [OK].")
    print("\nEnsuite :")
    print("  1. cd backend   && python manage.py runserver")
    print("  2. cd frontend  && npm run dev")
    print("  3. ouvrez http://localhost:3000/profile  (Ctrl+Shift+R)")
    print("==============================================")

if __name__ == "__main__":
    main()