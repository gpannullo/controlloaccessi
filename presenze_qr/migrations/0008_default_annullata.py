from django.db import migrations


def normalizza_annullata(apps, schema_editor):
    """Allinea i valori storici senza usare ALTER TABLE specifici di PostgreSQL."""
    Timbratura = apps.get_model("presenze_qr", "Timbratura")
    Timbratura.objects.filter(annullata__isnull=True).update(annullata=False)


def reverse_normalizza_annullata(apps, schema_editor):
    # Non è sicuro reintrodurre NULL nei dati storici durante il rollback.
    pass


class Migration(migrations.Migration):
    dependencies = [('presenze_qr', '0007_gruppopresenze_duplicabile')]

    operations = [
        migrations.RunPython(normalizza_annullata, reverse_normalizza_annullata),
    ]
