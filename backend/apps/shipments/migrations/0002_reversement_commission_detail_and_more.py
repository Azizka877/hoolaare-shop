# Feuille de route 4.1 — commissions de la plateforme.
# Générée par Django, puis complétée : backfill de l'historique.

from decimal import Decimal
from django.db import migrations, models


def _backfill_historique(apps, schema_editor):
    """L'historique antérieur au lot 4.1 n'avait AUCUNE commission :
    le vendeur recevait commande.total en entier. On reporte ce
    comportement tel quel (RG-06 : ne JAMAIS réécrire un état passé) :
    brut = montant, net = montant, commission = 0. Les nouveaux
    reversements, eux, sont écrits par apps.shipments.services avec le
    calcul apps.commissions (brut lignes − commission = net)."""
    Reversement = apps.get_model("shipments", "Reversement")
    Reversement.objects.all().update(
        montant_brut=models.F("montant"),
        montant_net=models.F("montant"),
        commission_montant=Decimal("0"),
    )


def _retour_arriere(apps, schema_editor):
    """Retour sans perte : les nouveaux champs sont remis à zéro."""
    Reversement = apps.get_model("shipments", "Reversement")
    Reversement.objects.all().update(
        montant_brut=Decimal("0"),
        montant_net=Decimal("0"),
        commission_montant=Decimal("0"),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('shipments', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='reversement',
            name='commission_detail',
            field=models.JSONField(blank=True, default=list, verbose_name='Détail des commissions (par ligne)'),
        ),
        migrations.AddField(
            model_name='reversement',
            name='commission_montant',
            field=models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=12, verbose_name='Commission plateforme (FCFA)'),
        ),
        migrations.AddField(
            model_name='reversement',
            name='montant_brut',
            field=models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=12, verbose_name='Montant brut produits (FCFA)'),
        ),
        migrations.AddField(
            model_name='reversement',
            name='montant_net',
            field=models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=12, verbose_name='Montant net reversé au vendeur (FCFA)'),
        ),
        # Historique : brut = montant, net = montant (commission nulle).
        migrations.RunPython(_backfill_historique, _retour_arriere),
        migrations.AddConstraint(
            model_name='reversement',
            constraint=models.CheckConstraint(condition=models.Q(('commission_montant__gte', 0)), name='reversement_commission_positive'),
        ),
    ]
