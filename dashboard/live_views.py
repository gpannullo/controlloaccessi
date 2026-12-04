from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from access_control.services.office_service import OfficeService
from access_control.models import AssegnazioneUfficio
from django.contrib.auth import get_user_model
from visitors.models import AccessoVisitatore
from visitors.permissions import portineria_required
from visitors.services.capacity_service import CapacityService

User = get_user_model()


@portineria_required
@require_GET
def stato_dashboard_portineria(request):
    oggi = timezone.localdate()
    adesso = timezone.localtime()

    numero_visitatori_presenti = (
        AccessoVisitatore.objects
        .filter(
            uscita__isnull=True,
            ingresso__date=oggi,
        )
        .count()
    )

    uffici_oggi = list(
        OfficeService.get_offices_with_present_staff()
    )

    dati_uffici = []

    for ufficio in uffici_oggi:
        visitatori_da_servire = (
            AccessoVisitatore.objects
            .filter(
                ufficio_destinazione=ufficio,
                ingresso__date=oggi,
                uscita__isnull=True,
                visita_conclusa_il__isnull=True,
            )
            .count()
        )

        registrati_oggi = (
            AccessoVisitatore.objects
            .filter(
                ufficio_destinazione=ufficio,
                ingresso__date=oggi,
            )
            .count()
        )

        dipendenti_presenti = (
            CapacityService.numero_dipendenti_presenti(
                ufficio
            )
        )

        dati_uffici.append(
            {
                "id": ufficio.pk,
                "visitatori_da_servire": (
                    visitatori_da_servire
                ),
                "registrati_oggi": registrati_oggi,
                "dipendenti_presenti": (
                    dipendenti_presenti
                ),
            }
        )

    return JsonResponse(
        {
            "success": True,
            "aggiornato_il": adesso.isoformat(),
            "numero_visitatori_presenti": (
                numero_visitatori_presenti
            ),
            "numero_uffici_che_ricevono": len(
                uffici_oggi
            ),
            "uffici": dati_uffici,
        }
    )


@portineria_required
@require_GET
def stato_dipendenti_presenti(request):
    """Dati aggiornati per contatore e modal del personale presente."""
    assegnazioni = (AssegnazioneUfficio.objects.filter(
        attiva=True, utente__is_active=True,
        utente__stato_presenza=User.StatoPresenza.PRESENTE,
        ufficio__attivo=True, ufficio__riceve_pubblico=True,
    ).select_related("utente", "ufficio"))
    ricevimento_ids = set(OfficeService.get_offices_receiving_today().values_list("pk", flat=True))
    dati = {}
    for assegnazione in assegnazioni:
        riga = dati.setdefault(assegnazione.utente_id, {
            "nome": " ".join(filter(None, [assegnazione.utente.last_name, assegnazione.utente.first_name])) or assegnazione.utente.username,
            "cognome_ordinamento": (assegnazione.utente.last_name or assegnazione.utente.username).casefold(),
            "username": assegnazione.utente.username,
            "ricevimento": [], "visita": [],
        })
        if assegnazione.ufficio_id in ricevimento_ids:
            riga["ricevimento"].append(assegnazione.ufficio.nome)
        else:
            riga["visita"].append(assegnazione.ufficio.nome)
    return JsonResponse({"success": True, "dipendenti": sorted(dati.values(), key=lambda x: (x["cognome_ordinamento"], x["nome"].casefold())), "totale": len(dati)})
