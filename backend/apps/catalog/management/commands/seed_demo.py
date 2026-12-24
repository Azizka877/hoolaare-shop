"""
Seed de démonstration Hoolaare Shop — VERSION EXACTE (écrite d'après le code réel).

Crée 5 boutiques VÉRIFIÉES + 14 produits PUBLIÉS avec de vraies images
(ProductMedia.file) et logo/bannière par boutique. Idempotent : ré-exécuter
n'ajoute rien, et « répare » les éléments de démo existants (statut, slug,
rôle vendeur, images manquantes).

Usage :
    python manage.py seed_demo --settings=config.settings.seed

Option :
    --recharge-media   supprime puis re-télécharge les images produits démo
                       (utile après avoir ajouté les variables S3_* dans .env)
"""
import urllib.request

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from apps.accounts.models import User
from apps.catalog.models import Category, Product, ProductMedia
from apps.stores.models import Store

EXT_VALIDES = ("jpg", "jpeg", "png", "webp", "gif")

BOUTIQUES = [
    {
        "nom": "Dakar Couture",
        "telephone": "+221 77 123 45 67",
        "localisation": "Dakar - Médina",
        "description": "Mode féminine et masculine : bazin riche, wax et boubous brodés. Atelier situé au cœur de la Médina, confection sur mesure.",
        "logo": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/ba7d94f4af5d.jpeg",
        "banner": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/cbcc1b943776.jpg",
        "produits": [
            {"titre": "Robe en bazin riche brodée", "prix": 25000, "stock": 8,
             "categorie": "Mode", "mots_cles": "bazin, robe, broderie, cérémonie, mariage",
             "description": "Robe en bazin riche brodée main, finitions soignées. Idéale pour cérémonies et mariages. Tailles 36 à 48.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/cbcc1b943776.jpg"},
            {"titre": "Tenue en wax (2 pièces)", "prix": 18000, "stock": 12,
             "categorie": "Mode", "mots_cles": "wax, pagne, ensemble, tissu africain",
             "description": "Ensemble 2 pièces en wax authentique, couleurs vives. Couture maison, possibilité d'ajustement.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/ba7d94f4af5d.jpeg"},
            {"titre": "Boubou brodé homme", "prix": 35000, "stock": 5,
             "categorie": "Mode", "mots_cles": "boubou, homme, brodé, traditionnel, tabaski",
             "description": "Boubou traditionnel brodé pour homme, tissu grand bazin. Parfait pour Tabaski et grandes occasions.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/464be8f21583.jpg"},
            {"titre": "Collier en perles africaines", "prix": 6500, "stock": 20,
             "categorie": "Mode", "mots_cles": "collier, perles, bijou, artisanat, accessoire",
             "description": "Collier artisanal en perles recyclées et bois, fait main. Pièce unique aux tons bleus et ocre.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/0edafa464e05.jpg"},
            {"titre": "Sandales en cuir artisanales", "prix": 12000, "stock": 15,
             "categorie": "Mode", "mots_cles": "sandales, cuir, chaussures, artisanat",
             "description": "Sandales en cuir véritable tannées localement, semelle confortable. Pointures 39 à 45.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/54730efc65d7.jpg"},
        ],
    },
    {
        "nom": "TechSow",
        "telephone": "+221 78 234 56 78",
        "localisation": "Dakar - Plateau",
        "description": "Électronique et accessoires connectés. Livraison rapide sur Dakar, garantie 6 mois sur tous nos appareils.",
        "logo": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/601ada842cd4.jpg",
        "banner": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/b4e6715dd9ce.png",
        "produits": [
            {"titre": "Téléphone portable double SIM", "prix": 22000, "stock": 10,
             "categorie": "Électronique", "mots_cles": "téléphone, portable, double sim, mobile",
             "description": "Téléphone portable à touches, double SIM, grosse batterie, radio FM intégrée. Idéal comme second téléphone.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/b4e6715dd9ce.png"},
            {"titre": "Écouteurs Bluetooth sans fil", "prix": 8500, "stock": 25,
             "categorie": "Électronique", "mots_cles": "écouteurs, bluetooth, sans fil, audio",
             "description": "Écouteurs true wireless avec boîtier de charge, autonomie jusqu'à 20h avec le boîtier. Micro intégré.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/601ada842cd4.jpg"},
            {"titre": "Station d'énergie portable", "prix": 145000, "stock": 3,
             "categorie": "Électronique", "mots_cles": "énergie, batterie, solaire, onduleur, électricité",
             "description": "Station d'énergie portable avec prise secteur, USB et écran LCD. Alimente lampes, TV et petits appareils en cas de coupure.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/4dac2f3081f9.jpg"},
        ],
    },
    {
        "nom": "Karité & Sens",
        "telephone": "+221 76 345 67 89",
        "localisation": "Thiès",
        "description": "Cosmétiques naturels à base de karité et de produits du terroir sénégalais. Fabrication artisanale, sans additifs.",
        "logo": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/67a0ecfa034f.jpg",
        "banner": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/5908f75279d8.jpg",
        "produits": [
            {"titre": "Savon noir africain", "prix": 2500, "stock": 40,
             "categorie": "Beauté", "mots_cles": "savon noir, savon, naturel, peau",
             "description": "Savon noir traditionnel à base de cendres de cabosses de cacao et huile de palmiste. Purifie la peau.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/67a0ecfa034f.jpg"},
            {"titre": "Beurre de karité pur 200g", "prix": 5000, "stock": 30,
             "categorie": "Beauté", "mots_cles": "karité, beurre, hydratant, naturel, cheveux",
             "description": "Beurre de karité 100% brut, non raffiné. Nourrit la peau et les cheveux. Recette artisanale.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/5908f75279d8.jpg"},
            {"titre": "Huile de baobab pressée à froid", "prix": 7500, "stock": 18,
             "categorie": "Beauté", "mots_cles": "baobab, huile, visage, cosmétique, naturel",
             "description": "Huile de baobab pressée à froid, riche en vitamines A, D, E et F. Régénère et apaise la peau.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/ace4dbd12f03.jpg"},
        ],
    },
    {
        "nom": "Kaay Déco",
        "telephone": "+221 70 456 78 90",
        "localisation": "Saint-Louis",
        "description": "Artisanat et décoration de la maison : paniers tressés, pièces uniques réalisées par des artisans de Saint-Louis.",
        "logo": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/cd7bb8dc9357.jpg",
        "banner": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/cd7bb8dc9357.jpg",
        "produits": [
            {"titre": "Panier tressé artisanal", "prix": 6000, "stock": 22,
             "categorie": "Maison & Artisanat", "mots_cles": "panier, tressé, déco, artisanat, rangement",
             "description": "Panier tressé main en paille naturelle et jonc coloré. Rangement ou décoration, chaque pièce est unique.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/cd7bb8dc9357.jpg"},
        ],
    },
    {
        "nom": "Téranga Épicerie",
        "telephone": "+221 75 567 89 01",
        "localisation": "Dakar - Parcelles Assainies",
        "description": "Épicerie fine du terroir : cafés, jus locaux et produits alimentaires du Sénégal, livrés frais.",
        "logo": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/41160fa6f04e.jpeg",
        "banner": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/dac399c7c9ca.jpg",
        "produits": [
            {"titre": "Café moulu premium 500g", "prix": 3500, "stock": 35,
             "categorie": "Alimentation", "mots_cles": "café, moulu, petit déjeuner, torréfaction",
             "description": "Café moulu torréfié artisanalement, arôme intense et équilibré. Sachet fraîcheur 500g.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/dac399c7c9ca.jpg"},
            {"titre": "Jus de bissap 1L", "prix": 1200, "stock": 50,
             "categorie": "Alimentation", "mots_cles": "bissap, jus, hibiscus, boisson, local",
             "description": "Jus de bissap (hibiscus) préparé avec des fleurs séchées locales, légèrement sucré. Bouteille 1L.",
             "image": "https://z-cdn.chatglm.cn/image-search-mcp/images-ppt/41160fa6f04e.jpeg"},
        ],
    },
]


def telecharger(url, essais=3):
    """Télécharge le contenu d'une image, retourne (bytes, extension)."""
    dernier = None
    for i in range(essais):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as reponse:
                contenu = reponse.read()
            ext = url.rsplit(".", 1)[-1].split("?")[0].lower()
            if ext not in EXT_VALIDES:
                ext = "jpg"
            return contenu, ext
        except Exception as exc:
            dernier = exc
    raise dernier


class Command(BaseCommand):
    help = "Crée 5 boutiques de démo vérifiées + 14 produits publiés avec de vraies images."

    def add_arguments(self, parser):
        parser.add_argument(
            "--recharge-media",
            action="store_true",
            help="Re-télécharge les images des produits de démo (après ajout des S3_* dans .env).",
        )

    def handle(self, *args, **options):
        from django.conf import settings

        backend = settings.STORAGES["default"]["BACKEND"]
        self.stdout.write(f"Stockage des médias : {backend}")
        if backend.endswith("FileSystemStorage"):
            self.stdout.write(self.style.WARNING(
                "  → fichiers écrits en LOCAL (backend/media/). Pour rendre les images "
                "visibles depuis le site en ligne (bucket B2 signé), ajoute les variables "
                "S3_* dans backend/.env puis relance : python manage.py seed_demo "
                "--settings=config.settings.seed --recharge-media"
            ))

        force = options["recharge_media"]
        nb_boutiques = nb_produits = nb_images = 0
        for indice, data in enumerate(BOUTIQUES, start=1):
            vendeur = self._vendeur(indice)
            boutique, creee = self._boutique(data, vendeur)
            nb_boutiques += 1 if creee else 0
            for p in data["produits"]:
                produit, cree = self._produit(boutique, p)
                nb_produits += 1 if cree else 0
                nb_images += self._attache_media(produit, p["image"], force)

        self.stdout.write(self.style.SUCCESS(
            f"\nTerminé : {nb_boutiques} boutiques créées, {nb_produits} produits créés, "
            f"{nb_images} images ajoutées. Catalogue public : /api/v1/catalog/products/"
        ))

    # ------------------------------------------------------------------ vendeur
    def _vendeur(self, indice):
        """Un compte vendeur par boutique (Store.seller est un OneToOne).
        Robuste aux traces des anciens runs : username vide, email vide,
        rôle acheteur — tout est réparé."""
        email = f"demo{indice}@hoolaare.sn"
        user = User.objects.filter(email=email).first()
        cree = False
        if user is None:
            user = User(
                email=email,
                username=self._username_libre(f"vendeur_demo_{indice}"),
                first_name=f"Vendeur {indice}",
                last_name="Démo",
                role=User.Role.VENDEUR,
            )
            user.set_unusable_password()
            user.save()
            cree = True
            self.stdout.write(f"  + Compte vendeur : {email}")
        modifie = False
        if user.role != User.Role.VENDEUR:
            user.role = User.Role.VENDEUR
            modifie = True
        if not user.username:
            user.username = self._username_libre(f"vendeur_demo_{indice}")
            modifie = True
        if modifie:
            user.save()
        return user

    def _username_libre(self, base):
        """Retourne un username unique (suffixe numérique si besoin)."""
        candidat = base
        n = 1
        while User.objects.filter(username=candidat).exists():
            n += 1
            candidat = f"{base}{n}"
        return candidat

    # ----------------------------------------------------------------- boutique
    def _boutique(self, data, vendeur):
        slug_boutique = slugify(data["nom"])[:140]
        store, cree = Store.objects.get_or_create(
            slug=slug_boutique,
            defaults={
                "name": data["nom"],
                "seller": vendeur,
                "description": data["description"],
                "phone": data["telephone"],
                "location": data["localisation"],
                "statut": Store.Statut.VERIFIEE,
                "is_active": True,
            },
        )
        if cree:
            self.stdout.write(f"  + Boutique : {data['nom']}")
        else:
            # Réparation des boutiques créées par les anciennes versions du seed
            store.seller = vendeur
            store.name = data["nom"]
            store.description = data["description"]
            store.phone = data["telephone"]
            store.location = data["localisation"]
            store.statut = Store.Statut.VERIFIEE
            store.is_active = True
            store.save()
            self.stdout.write(f"  ~ Boutique mise à jour : {data['nom']}")
        self._attache_image(store, "logo", data["logo"])
        self._attache_image(store, "banner", data["banner"])
        return store, cree

    # ---------------------------------------------------------------- catégorie
    def _categorie(self, nom):
        cat, _ = Category.objects.get_or_create(
            name=nom,
            defaults={"slug": slugify(nom)[:120], "is_active": True},
        )
        if not cat.slug:
            cat.slug = slugify(nom)[:120]
            cat.save()
        return cat

    # ------------------------------------------------------------------ produit
    def _produit(self, boutique, p):
        categorie = self._categorie(p["categorie"])
        slug_prod = slugify(p["titre"])[:170]
        produit, cree = Product.objects.get_or_create(
            store=boutique,
            title=p["titre"],
            defaults={
                "category": categorie,
                "slug": slug_prod,
                "description": p["description"],
                "mots_cles": p["mots_cles"],
                "price": p["prix"],
                "etat": Product.Etat.NEUF,
                "stock": p["stock"],
                "is_available": True,
                "statut": Product.Statut.PUBLIE,
            },
        )
        if cree:
            self.stdout.write(f"    + Produit : {p['titre']}")
        else:
            modifie = False
            if produit.statut != Product.Statut.PUBLIE:
                produit.statut = Product.Statut.PUBLIE
                modifie = True
            if not produit.slug:
                produit.slug = slug_prod
                modifie = True
            if not produit.is_available:
                produit.is_available = True
                modifie = True
            if produit.category_id is None:
                produit.category = categorie
                modifie = True
            if modifie:
                produit.save()
                self.stdout.write(f"    ~ Produit mis à jour : {p['titre']}")
        return produit, cree

    # ------------------------------------------------------------------- images
    def _attache_image(self, obj, champ, url):
        """Logo/bannière de la boutique (ImageField) : ne remplit que si vide."""
        if getattr(obj, champ):
            return
        try:
            contenu, ext = telecharger(url)
            getattr(obj, champ).save(
                f"{obj.slug}-{champ}.{ext}", ContentFile(contenu), save=True
            )
            self.stdout.write(f"    {champ} OK : {obj.name}")
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f"    {champ} KO : {obj.name} ({exc})"))

    def _attache_media(self, produit, url, force):
        """Image produit -> ProductMedia (FileField, media_type=image)."""
        if force:
            produit.media.all().delete()
        if produit.media.exists():
            return 0
        try:
            contenu, ext = telecharger(url)
            media = ProductMedia(
                product=produit,
                media_type=ProductMedia.TypeMedia.IMAGE,
                position=0,
            )
            media.file.save(
                f"{produit.slug or slugify(produit.title)[:60]}.{ext}",
                ContentFile(contenu),
                save=True,
            )
            self.stdout.write(f"      image OK : {produit.title}")
            return 1
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f"      image KO : {produit.title} ({exc})"))
            return 0