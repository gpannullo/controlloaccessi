from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import CustomUser


class Command(BaseCommand):
    help = "Imposta assenti dopo mezzanotte gli utenti attivi senza badge."

    def handle(self, *args, **options):
        aggiornati = 0
        for user in CustomUser.objects.filter(is_active=True).only("pk", "badge", "stato_presenza"):
            badge = (user.badge or "").strip()
            if badge and not set(badge) <= {"0"}:
                continue
            if user.stato_presenza == CustomUser.StatoPresenza.PRESENTE:
                user.stato_presenza = CustomUser.StatoPresenza.ASSENTE
                user.presenza_verificata_il = timezone.now()
                user.presenza_fonte = "RESET_NOTTURNO"
                user.save(update_fields=["stato_presenza", "presenza_verificata_il", "presenza_fonte"])
                aggiornati += 1
        self.stdout.write(self.style.SUCCESS(f"Utenti senza badge impostati assenti: {aggiornati}"))
