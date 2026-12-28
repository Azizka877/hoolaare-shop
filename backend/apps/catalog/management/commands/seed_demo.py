# -*- coding: utf-8 -*-
"""Jeu de données de démonstration Hoolaare Shop — 5 boutiques, 14 produits.

Écrit pour les modèles EXACTS du repo (apps/stores/models.py, apps/catalog/models.py,
apps/accounts/models.py) :

  - Store.seller        = OneToOneField -> accounts.User (limit role=vendeur)
  - Store.statut        = "en_attente" / "verifiee" / "rejetee" / "suspendue"
  - Category.name/slug  = UNIQUE tous les deux (le slug vide de « Mode » est réparé)
  - Product.statut      = "brouillon" / "publie" / "archive"  (défaut brouillon !)
  - Product.etat        = "neuf" / "occasion"
  - Product.slug        = SlugField blank=True, NON unique -> on le remplit quand même
  - ProductMedia        = images produits dans un modèle SÉPARÉ (related_name="media")
                          file = FileField (upload_to="produits/%Y/%m/")

Le seed est IDEMPOTENT : il réutilise et RÉPARE les lignes existantes
(boutique déjà créée par un run précédent, catégorie « Mode » sans slug,
produits restés en brouillon) au lieu de planter sur les contraintes unique.

Lancement :  python manage.py seed_demo [--skip-images]
Les images sont téléchargées puis envoyées dans le storage configuré
(disque en dev, bucket B2 en prod) via ProductMedia.file.save().
"""

import urllib.request

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.accounts.models import SellerProfile, User
from apps.catalog.models import Category, Product, ProductMedia
from apps.stores.models import Store

# Pillow est facultatif ici : ProductMedia.file est un FileField (pas besoin),
# mais Store.logo/banner sont des ImageField -> Pillow requis pour ceux-là.
try:
    from PIL import Image

    A_PILLOW = True
except ImportError:  # pragma: no cover
    A_PILLOW = False

CDN = "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/"

MOT_DE_PASSE_DEMO = "Hoolaare2026!"

# ---------------------------------------------------------------------------
# Données de démonstration (prix en FCFA, images vérifiées accessibles 200 OK)
# ---------------------------------------------------------------------------

CATEGORIES = [
    {"name": "Mode", "icon": "shirt"},
    {"name": "Électronique", "icon": "smartphone"},
    {"name": "Beauté & Santé", "icon": "sparkles"},
    {"name": "Maison & Déco", "icon": "lamp"},
    {"name": "Alimentation", "icon": "utensils"},
]

BOUTIQUES = [
    {
        "nom": "Dakar Couture",
        "slug": "dakar-couture",
        "email": "demo1@hoolaare.sn",
        "username": "vendeur1",
        "phone": "+221 77 123 45 67",
        "location": "Médina, Dakar",
        "description": (
            "Atelier de couture traditionnel dans la Médina : bazin brodé main, "
            "wax taillé sur mesure et accessoires faits maison. Livraison Dakar "
            "et régions en 48h."
        ),
        "produits": [
            {
                "title": "Bazin riche brodé main",
                "prix": "25000.00",
                "etat": "neuf",
                "stock": 12,
                "categorie": "Mode",
                "description": (
                    "Bazin riche imported 5 yards, broderie réalisée à la main par "
                    "nos artisans de la Médina. Idéal pour les grandes cérémonies "
                    "(mariage, baptême). Retouches offertes."
                ),
                "mots_cles": "bazin, boubou, cérémonie, brodé, mariage",
                "image": "cbcc1b943776.jpg",
            },
            {
                "title": "Ensemble wax tailleur femme",
                "prix": "18500.00",
                "etat": "neuf",
                "stock": 20,
                "categorie": "Mode",
                "description": (
                    "Ensemble deux pièces en vrai wax hollandais, coupe cintrée "
                    "taillée sur mesure. Tissu wax authentique, couleurs garanties "
                    "au lavage."
                ),
                "mots_cles": "wax, pagne, ensemble, femme, tailleur",
                "image": "ba7d94f4af5d.jpeg",
            },
            {
                "title": "Boubou grand modèle homme",
                "prix": "32000.00",
                "etat": "neuf",
                "stock": 8,
                "categorie": "Mode",
                "description": (
                    "Grand boubou homme en bazin getzner, finitions à la main. "
                    "Toutes tailles du S au XXL, livraison avec housse de "
                    "protection offerte."
                ),
                "mots_cles": "boubou, homme, bazin, grand modèle",
                "image": "464be8f21583.jpg",
            },
            {
                "title": "Collier perles wolof fait main",
                "prix": "7500.00",
                "etat": "neuf",
                "stock": 30,
                "categorie": "Mode",
                "description": (
                    "Collier en perles artisanales monté main, motifs wolof "
                    "traditionnels. Chaque pièce est unique."
                ),
                "mots_cles": "collier, perles, bijou, artisanat",
                "image": "0edafa464e05.jpg",
            },
            {
                "title": "Sandales cuir artisanal",
                "prix": "9000.00",
                "etat": "neuf",
                "stock": 25,
                "categorie": "Mode",
                "description": (
                    "Sandales en cuir véritable tannées à Thiès, semelle "
                    "renforcée cousue main. Du 39 au 45."
                ),
                "mots_cles": "sandales, cuir, chaussures, artisanal",
                "image": "54730efc65d7.jpg",
            },
        ],
    },
    {
        "nom": "TechSow",
        "slug": "techsow",
        "email": "demo2@hoolaare.sn",
        "username": "vendeur2",
        "phone": "+221 78 234 56 78",
        "location": "Sacré-Cœur 3, Dakar",
        "description": (
            "Boutique high-tech : smartphones, audio et solutions d'énergie "
            "solaire portables. Produits garantis 6 mois, facture fournie."
        ),
        "produits": [
            {
                "title": "Téléphone double SIM 128 Go",
                "prix": "89900.00",
                "etat": "neuf",
                "stock": 15,
                "categorie": "Électronique",
                "description": (
                    "Smartphone 6.6 pouces, 4 Go RAM / 128 Go, double SIM, "
                    "batterie 5000 mAh. Garantie 6 mois, compatible réseaux "
                    "Orange et Free Sénégal."
                ),
                "mots_cles": "téléphone, smartphone, double sim, 128 go",
                "image": "b4e6715dd9ce.png",
            },
            {
                "title": "Écouteurs Bluetooth sans fil",
                "prix": "12000.00",
                "etat": "neuf",
                "stock": 40,
                "categorie": "Électronique",
                "description": (
                    "Écouteurs true wireless, autonomie 24h avec le boîtier, "
                    "réduction de bruit passive, micro intégré pour les appels."
                ),
                "mots_cles": "écouteurs, bluetooth, sans fil, audio",
                "image": "601ada842cd4.jpg",
            },
            {
                "title": "Station d'énergie portable 300W",
                "prix": "145000.00",
                "etat": "neuf",
                "stock": 5,
                "categorie": "Électronique",
                "description": (
                    "Station d'énergie 80000 mAh avec panneau solaire : fait "
                    "tourner TV, frigo compact et ordinateurs. Parfaite contre "
                    "les coupures et pour les champs."
                ),
                "mots_cles": "énergie, solaire, batterie, génératrice, panneau",
                "image": "4dac2f3081f9.jpg",
            },
        ],
    },
    {
        "nom": "Karité & Sens",
        "slug": "karite-sens",
        "email": "demo3@hoolaare.sn",
        "username": "vendeur3",
        "phone": "+221 76 345 67 89",
        "location": "Thiès",
        "description": (
            "Cosmétiques naturels 100% sénégalais : savon noir, beurre de "
            "karité brut et huiles pressées à froid. Coopérative de femmes de "
            "Thiès."
        ),
        "produits": [
            {
                "title": "Savon noir africain artisanal",
                "prix": "2500.00",
                "etat": "neuf",
                "stock": 60,
                "categorie": "Beauté & Santé",
                "description": (
                    "Savon noir traditionnel à base de cendres de cabosses de "
                    "cacao et huile de palmiste. Purifie la peau, recommandé "
                    "contre l'acné. Pain de 250g."
                ),
                "mots_cles": "savon noir, savon, cosmétique, naturel",
                "image": "67a0ecfa034f.jpg",
            },
            {
                "title": "Beurre de karité pur 250g",
                "prix": "3500.00",
                "etat": "neuf",
                "stock": 50,
                "categorie": "Beauté & Santé",
                "description": (
                    "Beurre de karité brut non raffiné, récolte et transformation "
                    "par la coopérative de Thiès. Peau, cheveux et bébé."
                ),
                "mots_cles": "karité, beurre, hydratant, naturel",
                "image": "5908f75279d8.jpg",
            },
            {
                "title": "Huile de baobab pressée à froid",
                "prix": "6000.00",
                "etat": "neuf",
                "stock": 35,
                "categorie": "Beauté & Santé",
                "description": (
                    "Huile de baobab vierge, pressée à froid, 100 ml. Régénérante "
                    "pour la peau et les cheveux, riche en vitamines A, D, E et F."
                ),
                "mots_cles": "baobab, huile, cosmétique, pressée à froid",
                "image": "ace4dbd12f03.jpg",
            },
        ],
    },
    {
        "nom": "Kaay Déco",
        "slug": "kaay-deco",
        "email": "demo4@hoolaare.sn",
        "username": "vendeur4",
        "phone": "+221 77 456 78 90",
        "location": "Ouakam, Dakar",
        "description": (
            "Artisanat déco : paniers tressés, nattes et objets en raphia pour "
            "une maison qui sent bon le Sénégal."
        ),
        "produits": [
            {
                "title": "Panier tressé wolof",
                "prix": "8000.00",
                "etat": "neuf",
                "stock": 18,
                "categorie": "Maison & Déco",
                "description": (
                    "Panier de rangement tressé main en raphia et jonc, motifs "
                    "wolof colorés. Diamètre 40 cm, hauteur 35 cm. Pièce unique."
                ),
                "mots_cles": "panier, tressé, déco, raphia, rangement",
                "image": "cd7bb8dc9357.jpg",
            },
        ],
    },
    {
        "nom": "Téranga Épicerie",
        "slug": "teranga-epicerie",
        "email": "demo5@hoolaare.sn",
        "username": "vendeur5",
        "phone": "+221 70 567 89 01",
        "location": "Yoff, Dakar",
        "description": (
            "Épicerie fine sénégalaise : café Touba, bissap, thé et épices du "
            "marché. Tout est frais, tout sent la Téranga."
        ),
        "produits": [
            {
                "title": "Café Touba moulu 500g",
                "prix": "3000.00",
                "etat": "neuf",
                "stock": 45,
                "categorie": "Alimentation",
                "description": (
                    "Café Touba authentique moulu avec djar (poivre de Selim), "
                    "torréfaction artisanale. Sachet de 500g bien scellé."
                ),
                "mots_cles": "café touba, café, djar, kossam",
                "image": "dac399c7c9ca.jpg",
            },
            {
                "title": "Bissap séché 300g",
                "prix": "2000.00",
                "etat": "neuf",
                "stock": 55,
                "categorie": "Alimentation",
                "description": (
                    "Fleurs d'hibiscus séchées au soleil, récolte de la vallée. "
                    "Idéal pour le jus de bissap maison : 100g pour 2 litres."
                ),
                "mots_cles": "bissap, hibiscus, jus, boisson",
                "image": "41160fa6f04e.jpeg",
            },
        ],
    },
]


class Command(BaseCommand):
    help = "Crée (et répare) 5 boutiques démo + 14 produits avec vraies images."

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-images",
            action="store_true",
            help="Ne télécharge pas les images (crée les fiches sans médias).",
        )

    # ------------------------------------------------------------------
    # Utilitaires
    # ------------------------------------------------------------------

    def _slug_unique(self, model, base, exclude_pk=None):
        """Renvoie un slug libre pour `model` même si `base` est déjà pris."""
        candidat = slugify(base) or "demo"
        if not model.objects.filter(slug=candidat).exclude(pk=exclude_pk).exists():
            return candidat
        n = 2
        while model.objects.filter(slug=f"{candidat}-{n}").exclude(pk=exclude_pk).exists():
            n += 1
        return f"{candidat}-{n}"

    def _repare_categories_sans_slug(self):
        """Passe 0 : répare les catégories existantes au slug vide (cas « Mode »)."""
        n = 0
        for cat in Category.objects.filter(slug=""):
            cat.slug = self._slug_unique(Category, cat.name or f"categorie-{cat.pk}", exclude_pk=cat.pk)
            cat.save(update_fields=["slug"])
            n += 1
            self.stdout.write(self.style.WARNING(f"  catégorie #{cat.pk} « {cat.name} » : slug réparé -> « {cat.slug} »"))
        if n:
            self.stdout.write(f"Réparation : {n} catégorie(s) sans slug corrigée(s).")

    def _telecharge(self, url):
        """Télécharge une image ; renvoie (bytes, nom_fichier) ou None."""
        try:
            requete = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (seed-demo)"})
            with urllib.request.urlopen(requete, timeout=45) as reponse:
                contenu = reponse.read()
            nom = url.rsplit("/", 1)[-1] or "image.jpg"
            return contenu, nom
        except Exception as erreur:
            self.stdout.write(self.style.WARNING(f"  téléchargement échoué ({url}) : {erreur}"))
            return None

    def _image_secours(self, produit, indice):
        """Dernier recours sans réseau : JPEG uni généré par Pillow, sinon None."""
        if not A_PILLOW:
            return None
        palette = [(193, 39, 45), (0, 108, 91), (240, 166, 22), (46, 49, 146), (229, 169, 107)]
        couleur = palette[indice % len(palette)]
        image = Image.new("RGB", (800, 800), couleur)
        import io

        tampon = io.BytesIO()
        image.save(tampon, format="JPEG", quality=85)
        return tampon.getvalue(), f"{slugify(produit.title)}.jpg"

    # ------------------------------------------------------------------
    # Passes principales
    # ------------------------------------------------------------------

    def _seed_categories(self):
        self.stdout.write("== Catégories ==")
        for donnees in CATEGORIES:
            cat, creee = Category.objects.get_or_create(
                name=donnees["name"],
                defaults={
                    "slug": self._slug_unique(Category, donnees["name"]),
                    "icon": donnees["icon"],
                    "is_active": True,
                },
            )
            if creee:
                self.stdout.write(f"  + catégorie « {cat.name} » (slug={cat.slug})")
            else:
                # réparation au cas où : slug vide / is_active off
                changements = []
                if not cat.slug:
                    cat.slug = self._slug_unique(Category, cat.name, exclude_pk=cat.pk)
                    changements.append("slug")
                if not cat.is_active:
                    cat.is_active = True
                    changements.append("is_active")
                if changements:
                    cat.save()
                    self.stdout.write(f"  ~ catégorie « {cat.name} » réparée ({', '.join(changements)})")
                else:
                    self.stdout.write(f"  = catégorie « {cat.name} » déjà là")

    def _user_vendeur(self, boutique):
        """Trouve ou crée un compte vendeur SANS boutique existante."""
        email = boutique["email"]
        user = User.objects.filter(email=email).first()
        if user is None:
            user = User.objects.filter(username=email).first()
        # Un vendeur = une boutique : si ce compte a déjà une autre boutique,
        # on en crée un neuf avec un username dérivé.
        if user is not None and getattr(user, "store", None) is not None:
            user = None
        if user is None:
            username = boutique["username"]
            n = 2
            while User.objects.filter(username=username).exists():
                username = f"{boutique['username']}{n}"
                n += 1
            user = User.objects.create_user(
                username=username,
                email=email,
                password=MOT_DE_PASSE_DEMO,
                first_name="Démo",
                last_name=boutique["nom"],
                role="vendeur",
                phone=boutique["phone"],
                is_phone_verified=True,
            )
            self.stdout.write(f"  + vendeur « {user.username} » <{email}>")
        else:
            # réparation : rôle / téléphone vérifié / mot de passe de démo connu
            changements = []
            if user.role != "vendeur":
                user.role = "vendeur"
                changements.append("role=vendeur")
            if not user.is_phone_verified:
                user.is_phone_verified = True
                changements.append("is_phone_verified")
            if changements:
                user.save(update_fields=["role", "is_phone_verified"])
                self.stdout.write(f"  ~ vendeur « {user.username} » réparé ({', '.join(changements)})")
            user.set_password(MOT_DE_PASSE_DEMO)
            user.save(update_fields=["password"])
        # Profil vendeur vérifié (badge identité / boutique contrôlée)
        profil, creee = SellerProfile.objects.get_or_create(
            user=user,
            defaults={
                "is_identity_verified": True,
                "is_store_checked": True,
                "statut_demande": "acceptee",
            },
        )
        if not creee and not (profil.is_identity_verified and profil.is_store_checked):
            profil.is_identity_verified = True
            profil.is_store_checked = True
            profil.statut_demande = "acceptee"
            profil.save()
        return user

    def _seed_boutiques(self):
        self.stdout.write("== Boutiques ==")
        resultat = {}
        for boutique in BOUTIQUES:
            store = Store.objects.filter(slug=boutique["slug"]).first() or Store.objects.filter(
                name=boutique["nom"]
            ).first()
            if store is None:
                user = self._user_vendeur(boutique)
                store = Store.objects.create(
                    seller=user,
                    name=boutique["nom"],
                    slug=self._slug_unique(Store, boutique["slug"]),
                    description=boutique["description"],
                    phone=boutique["phone"],
                    location=boutique["location"],
                    statut="verifiee",
                    is_active=True,
                )
                self.stdout.write(self.style.SUCCESS(f"  + boutique « {store.name} » (slug={store.slug}, vendeur={store.seller.username})"))
            else:
                changements = []
                if store.statut != "verifiee":
                    store.statut = "verifiee"
                    changements.append("statut=verifiee")
                if not store.is_active:
                    store.is_active = True
                    changements.append("is_active")
                if not store.slug:
                    store.slug = self._slug_unique(Store, boutique["slug"], exclude_pk=store.pk)
                    changements.append("slug")
                if not store.description:
                    store.description = boutique["description"]
                    changements.append("description")
                if not store.phone:
                    store.phone = boutique["phone"]
                    changements.append("phone")
                if not store.location:
                    store.location = boutique["location"]
                    changements.append("location")
                if changements:
                    store.save()
                    self.stdout.write(self.style.SUCCESS(f"  ~ boutique « {store.name} » réparée ({', '.join(changements)})"))
                else:
                    self.stdout.write(f"  = boutique « {store.name} » déjà là, à jour")
                # garantit que le vendeur est un compte démo utilisable
                self._user_vendeur_v2(store.seller, boutique)
            resultat[boutique["nom"]] = store
        return resultat

    def _user_vendeur_v2(self, user, boutique):
        """Répare un compte vendeur DÉJÀ rattaché à la boutique démo."""
        changements = []
        if user.role != "vendeur":
            user.role = "vendeur"
            changements.append("role")
        if not user.is_phone_verified:
            user.is_phone_verified = True
            changements.append("is_phone_verified")
        if changements:
            user.save(update_fields=["role", "is_phone_verified"])
            self.stdout.write(f"  ~ vendeur « {user.username} » réparé ({', '.join(changements)})")
        user.set_password(MOT_DE_PASSE_DEMO)
        user.save(update_fields=["password"])
        profil, creee = SellerProfile.objects.get_or_create(
            user=user,
            defaults={"is_identity_verified": True, "is_store_checked": True, "statut_demande": "acceptee"},
        )
        if not creee and not (profil.is_identity_verified and profil.is_store_checked):
            profil.is_identity_verified = True
            profil.is_store_checked = True
            profil.save()

    def _seed_produits(self, boutiques, skip_images):
        self.stdout.write("== Produits ==")
        compteur = {"cree": 0, "rep": 0, "ok": 0, "media": 0}
        indice_image_secours = 0
        for boutique in BOUTIQUES:
            store = boutiques[boutique["nom"]]
            for donnees in boutique["produits"]:
                categorie = Category.objects.get(name=donnees["categorie"])
                produit = Product.objects.filter(store=store, title=donnees["title"]).first()
                if produit is None:
                    produit = Product.objects.create(
                        store=store,
                        category=categorie,
                        title=donnees["title"],
                        slug=self._slug_unique(Product, donnees["title"]),
                        description=donnees["description"],
                        mots_cles=donnees["mots_cles"],
                        price=donnees["prix"],
                        etat=donnees["etat"],
                        stock=donnees["stock"],
                        is_available=True,
                        statut="publie",
                    )
                    compteur["cree"] += 1
                    self.stdout.write(self.style.SUCCESS(f"  + produit « {produit.title} » ({produit.price} FCFA)"))
                else:
                    changements = []
                    if produit.statut != "publie":
                        produit.statut = "publie"
                        changements.append("statut=publie")
                    if not produit.is_available:
                        produit.is_available = True
                        changements.append("is_available")
                    if not produit.slug:
                        produit.slug = self._slug_unique(Product, produit.title, exclude_pk=produit.pk)
                        changements.append("slug")
                    if produit.category_id != categorie.pk:
                        produit.category = categorie
                        changements.append("categorie")
                    if changements:
                        produit.save()
                        compteur["rep"] += 1
                        self.stdout.write(self.style.SUCCESS(f"  ~ produit « {produit.title} » réparé ({', '.join(changements)})"))
                    else:
                        compteur["ok"] += 1
                        self.stdout.write(f"  = produit « {produit.title} » déjà là")
                if skip_images:
                    continue
                if produit.media.exists():
                    self.stdout.write(f"    médias déjà présents ({produit.media.count()}) -> image conservée")
                    continue
                contenu = self._telecharge(CDN + donnees["image"])
                if contenu is None:
                    secours = self._image_secours(produit, indice_image_secours)
                    indice_image_secours += 1
                    if secours is None:
                        self.stdout.write(self.style.WARNING(f"    !! « {produit.title} » créé SANS image"))
                        continue
                    contenu = secours
                octets, nom_fichier = contenu
                media = ProductMedia(
                    product=produit,
                    media_type="image",
                    position=0,
                    metadata={"source": "seed_demo", "taille_octets": len(octets)},
                )
                media.file.save(nom_fichier, ContentFile(octets), save=True)
                compteur["media"] += 1
                self.stdout.write(self.style.SUCCESS(f"    image envoyée : {media.file.name} ({len(octets)//1024} Ko)"))
        self.stdout.write(
            self.style.SUCCESS(
                f"Produits : {compteur['cree']} créé(s), {compteur['rep']} réparé(s), "
                f"{compteur['ok']} déjà à jour, {compteur['media']} image(s) envoyée(s)."
            )
        )

    def _bannieres(self, boutiques):
        """Banner ImageField : réutilise la première photo produit (Pillow requis)."""
        if not A_PILLOW:
            self.stdout.write("Pillow absent : bannières de boutique ignorées (le front affiche les initiales).")
            return
        self.stdout.write("== Bannières de boutiques ==")
        for boutique in BOUTIQUES:
            store = boutiques[boutique["nom"]]
            if store.banner:
                self.stdout.write(f"  = « {store.name} » a déjà une bannière")
                continue
            media = ProductMedia.objects.filter(product__store=store, media_type="image").order_by("position", "id").first()
            if media is None:
                continue
            try:
                media.file.open("rb")
                octets = media.file.read()
                media.file.close()
                store.banner.save(f"banner-{store.slug}.jpg", ContentFile(octets), save=True)
                self.stdout.write(self.style.SUCCESS(f"  + bannière « {store.name} » <- {media.file.name}"))
            except Exception as erreur:  # pragma: no cover
                self.stdout.write(self.style.WARNING(f"  ! bannière « {store.name} » ignorée : {erreur}"))

    def handle(self, *args, **options):
        skip_images = options.get("skip_images", False)
        self.stdout.write("Seed démo Hoolaare — début")
        self._repare_categories_sans_slug()
        self._seed_categories()
        boutiques = self._seed_boutiques()
        self._seed_produits(boutiques, skip_images)
        self._bannieres(boutiques)
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("=== Résumé ==="))
        self.stdout.write(self.style.SUCCESS(f"Boutiques vérifiées : {Store.objects.filter(statut='verifiee', is_active=True).count()}"))
        self.stdout.write(self.style.SUCCESS(f"Produits publiés     : {Product.objects.filter(statut='publie').count()}"))
        self.stdout.write(self.style.SUCCESS(f"Médias               : {ProductMedia.objects.count()}"))
        self.stdout.write(self.style.SUCCESS(f"Comptes démo         : demo1..demo5@hoolaare.sn / {MOT_DE_PASSE_DEMO}"))
        self.stdout.write(self.style.SUCCESS("Seed démo terminé."))