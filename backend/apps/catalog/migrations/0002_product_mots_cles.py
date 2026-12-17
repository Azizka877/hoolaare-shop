from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="mots_cles",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Synonymes séparés par des virgules : troupeau, troupeaux, animal…",
                max_length=300,
                verbose_name="Mots-clés",
            ),
        ),
    ]