from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("comunicazioni", "0004_postoffice_templates")]
    operations = [migrations.CreateModel(
        name="ComandoPianificato",
        fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("nome", models.CharField(max_length=150, unique=True)),
            ("attivo", models.BooleanField(default=True)),
            ("comando", models.CharField(choices=[("statino_mensile", "statino_mensile")], max_length=100)),
            ("frequenza", models.CharField(choices=[("DAY", "Ogni giorno"), ("WEEK", "Ogni settimana"), ("MONTH", "Ogni mese")], default="MONTH", max_length=5)),
            ("ora", models.TimeField(default="01:00")),
            ("giorno_settimana", models.PositiveSmallIntegerField(default=1, help_text="1=lunedì, 7=domenica")),
            ("giorno_mese", models.PositiveSmallIntegerField(default=1, help_text="Giorno del mese (1-31)")),
            ("parametri", models.JSONField(blank=True, default=dict, help_text='Esempio: {"gruppo": "Servizio Civile"}')),
            ("destinatari", models.TextField(help_text="Un indirizzo e-mail per riga")),
            ("ultimo_avvio", models.DateTimeField(blank=True, editable=False, null=True)),
            ("ultimo_esito", models.TextField(blank=True, editable=False)),
        ],
        options={"verbose_name": "Comando pianificato", "verbose_name_plural": "Comandi pianificati"},
    )]
