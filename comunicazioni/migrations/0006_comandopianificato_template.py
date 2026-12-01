from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("comunicazioni", "0005_comandopianificato"),
        ("post_office", "0002_add_i18n_and_backend_alias"),
    ]
    operations = [migrations.AddField(
        model_name="comandopianificato",
        name="template",
        field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="comandi_pianificati", to="post_office.emailtemplate"),
    )]
