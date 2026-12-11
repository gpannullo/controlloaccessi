from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("presenze_qr", "0009_timbratura_origine_manuale_portineria")]

    operations = [
        migrations.AlterField(
            model_name="timbratura",
            name="origine",
            field=models.CharField(
                choices=[
                    ("QR", "QR"),
                    ("AUTODICHIARATA", "Autodichiarazione approvata"),
                    ("AUTOMATICO", "Sistema automatico"),
                    ("MANUALE_DA_PORTINERIA", "Manuale da portineria"),
                ],
                default="QR",
                editable=False,
                max_length=24,
            ),
        )
    ]
