# Generated manually for the Niveau 4.2 console admin (maj_boutique).

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('notifications', '0005_alter_notification_type_notification'),
    ]

    operations = [
        migrations.AlterField(
            model_name='notification',
            name='type_notification',
            field=models.CharField(choices=[('nouveau_message', 'Nouveau message'), ('maj_commande', 'Mise à jour de commande'), ('nouveau_litige', 'Litige ouvert'), ('nouveau_produit', 'Nouveauté boutique'), ('rupture_stock', 'Rupture de stock'), ('nouvelle_offre', 'Nouvelle offre'), ('reponse_offre', 'Réponse à une offre'), ('points', 'Points de fidélité'), ('badge', 'Badge vendeur'), ('maj_boutique', 'Suivi de boutique')], default='nouveau_message', max_length=30, verbose_name='Type'),
        ),
    ]
