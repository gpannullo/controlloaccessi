import tempfile
import re
from io import BytesIO
from pathlib import Path

from django.core import management
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from post_office import mail

from comunicazioni.models import ComandoPianificato
from comunicazioni.scheduled_variables import valori_pianificazione, VARIABILI_DISPONIBILI


class Command(BaseCommand):
    help = "Esegue i comandi pianificati configurati dall'amministratore."

    def add_arguments(self, parser):
        parser.add_argument("--id", type=int, dest="job_id")
        parser.add_argument("--forza", action="store_true", help="Esegue anche fuori dalla finestra pianificata")

    def handle(self, *args, **options):
        now = timezone.localtime()
        jobs = ComandoPianificato.objects.filter(attivo=True)
        if options.get("job_id"):
            jobs = ComandoPianificato.objects.filter(pk=options["job_id"])
        for job in jobs:
            if not options.get("forza") and not self._due(job, now):
                continue
            try:
                self._run(job, now)
            except Exception as exc:
                job.ultimo_avvio = now
                job.ultimo_esito = f"ERRORE: {exc}"
                job.save(update_fields=["ultimo_avvio", "ultimo_esito"])
                self.stderr.write(f"{job.nome}: {exc}")

    def _due(self, job, now):
        if now.time().hour != job.ora.hour or now.time().minute != job.ora.minute:
            return False
        if job.ultimo_avvio and job.ultimo_avvio.date() == now.date():
            return False
        if job.frequenza == ComandoPianificato.Frequenza.SETTIMANALE:
            return now.isoweekday() == job.giorno_settimana
        if job.frequenza == ComandoPianificato.Frequenza.MENSILE:
            return now.day == min(job.giorno_mese, 28)
        return True

    def _run(self, job, now):
        params = dict(job.parametri or {})
        values = valori_pianificazione(now)
        unknown = {
            name for value in params.values()
            for name in re.findall(r"\{([^{}]+)\}", str(value))
            if name not in VARIABILI_DISPONIBILI
        }
        if unknown:
            raise ValueError(f"variabili non disponibili: {', '.join(sorted(unknown))}")
        params = {key: str(value).format(**values) for key, value in params.items()}
        gruppo = params.get("gruppo", "Servizio Civile")
        output = Path(tempfile.gettempdir()) / f"statino-{now:%Y%m%d%H%M%S}.pdf"
        management.call_command("statino_mensile", mese=params.get("anno_mese_precedente", values["anno_mese_precedente"]), gruppo=gruppo, output=str(output))
        recipients = [line.strip() for line in job.destinatari.splitlines() if line.strip()]
        if not recipients:
            raise ValueError("nessun destinatario configurato")
        kwargs = {
            "recipients": recipients,
            "sender": settings.DEFAULT_FROM_EMAIL,
            "attachments": {
                output.name: {
                    "file": BytesIO(output.read_bytes()),
                    "mimetype": "application/pdf",
                }
            },
        }
        if job.template_id:
            kwargs.update(template=job.template.name, context={"gruppo": gruppo, **values, **params})
        else:
            kwargs.update(
                subject=f"Statino presenze {gruppo} - {params.get('anno_mese_precedente', values['anno_mese_precedente'])}",
                message=f"In allegato lo statino mensile del gruppo {gruppo}.",
            )
        mail.send(**kwargs)
        output.unlink(missing_ok=True)
        job.ultimo_avvio = now
        job.ultimo_esito = f"OK: inviato a {len(recipients)} destinatari"
        job.save(update_fields=["ultimo_avvio", "ultimo_esito"])
        self.stdout.write(self.style.SUCCESS(f"{job.nome}: statino inviato"))
