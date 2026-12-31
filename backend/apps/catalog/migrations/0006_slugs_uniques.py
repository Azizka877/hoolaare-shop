# -*- coding: utf-8 -*-
"""Slugs produits uniques (feuille de route Niveau 2 — SEO).

Étape 1 : dédoublonner l'existant — les slugs vides sont générés depuis
le titre, les doublons reçoivent un suffixe -2, -3… (le premier produit
créé garde son slug, ordre par id).
Étape 2 : la contrainte unique prend le relais.
"""

from django.db import migrations, models
from django.utils.text import slugify


def dedoublonner(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    vus = set()
    for produit in Product.objects.order_by("id").only("id", "slug", "title"):
        base = (produit.slug or "").strip() or slugify(produit.title) or "produit"
        candidat, numero = base, 2
        while candidat in vus:
            candidat = f"{base}-{numero}"
            numero += 1
        vus.add(candidat)
        if candidat != produit.slug:
            produit.slug = candidat[:180]
            produit.save(update_fields=["slug"])


def revenir(apps, schema_editor):
    """Sans retour : les slugs dédoublonnés restent valides."""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0005_productvariante"),
    ]

    operations = [
        migrations.RunPython(dedoublonner, revenir),
        migrations.AlterField(
            model_name="product",
            name="slug",
            field=models.SlugField(blank=True, max_length=180, unique=True),
        ),
    ]
