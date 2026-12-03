from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("access_control", "0011_ufficio_codice_protocollo")]

    operations = [
        migrations.AddField(
            model_name="assegnazioneufficio",
            name="tipo_attivita",
            field=models.CharField(
                choices=[("SPO", "Sportellista"), ("AMM", "Amministrativo"), ("TEC", "Tecnico")],
                default="AMM",
                help_text="Precompilato dal ruolo dell'utente, ma modificabile per questo ufficio.",
                max_length=3,
                verbose_name="Ruolo nell'ufficio",
            ),
        ),
    ]
