from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods
from datetime import datetime
from post_office import mail
from presenze_qr.models import GruppoPresenze, GiustificativoPresenza, AutodichiarazioneTimbratura

from accounts.services.active_directory_service import ActiveDirectoryService
from accounts.services.directory_admin_service import DirectoryAdminException, DirectoryAdminService
from access_control.models import AssegnazioneUfficio, GruppoOrganizzativo
from common.module_access import PortineriaAccessMixin


PENDING_PASSWORD_CHANGE = "initial_password_change"


def _sincronizza_presenza_accesso(user):
    """Un accesso autenticato vale come presenza per chi non ha badge."""
    badge = (getattr(user, "badge", "") or "").strip()
    if badge and not set(badge) <= {"0"}:
        return
    if user.stato_presenza in {user.StatoPresenza.ASSENTE, user.StatoPresenza.NON_VERIFICATA}:
        from django.utils import timezone
        user.stato_presenza = user.StatoPresenza.PRESENTE
        user.presenza_verificata_il = timezone.now()
        user.presenza_fonte = "ACCESSO_LOGIN"
        user.save(update_fields=["stato_presenza", "presenza_verificata_il", "presenza_fonte"])


def _safe_next(request, value):
    if value and url_has_allowed_host_and_scheme(value, {request.get_host()}):
        return value
    return _default_destination(request)


def _default_destination(request):
    if request.get_host().split(":", 1)[0].lower() == settings.PUBLIC_ACCOUNT_HOST:
        return reverse("my_account")
    user = getattr(request, "user", None)
    if (
        user
        and user.is_authenticated
        and not user.is_superuser
        and PortineriaAccessMixin.has_module_access(user)
    ):
        return reverse("dashboard:home")
    return reverse("home")


def _aggiorna_stato_password_locale(user):
    """Evita di mostrare fino al prossimo sync il vecchio stato AD."""
    user.password_senza_scadenza = False
    user.scadenza_password = None
    user.save(update_fields=["password_senza_scadenza", "scadenza_password"])


def _aggiorna_scadenze_dopo_password(user):
    """Rilegge AD dopo il cambio password e aggiorna account +30 giorni."""
    from accounts.services.directory_admin_service import DirectoryAdminService
    try:
        password_expiry, account_expiry = DirectoryAdminService().allinea_account_a_scadenza_password(user.username)
    except Exception:
        return
    user.scadenza_password = password_expiry
    user.scadenza_account = account_expiry
    user.password_senza_scadenza = False
    user.save(update_fields=["scadenza_password", "scadenza_account", "password_senza_scadenza"])


class DirectoryLoginView(LoginView):
    """Login AD che intercetta la password provvisoria obbligatoria."""

    template_name = "registration/login.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        _sincronizza_presenza_accesso(self.request.user)
        return response

    def get_success_url(self):
        # Preserve the QR landing page without changing other public redirects.
        destination = self.get_redirect_url()
        if destination in {reverse("presenze_qr:scan"), reverse("presenze_qr:personale")}:
            return destination
        if self.request.get_host().split(":", 1)[0].lower() == settings.PUBLIC_ACCOUNT_HOST:
            return reverse("my_account")
        return self.get_redirect_url() or _default_destination(self.request)

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        if username and password and ActiveDirectoryService().authentication_status(username, password) == "password_change_required":
            request.session[PENDING_PASSWORD_CHANGE] = {
                "username": username,
                "next": _safe_next(request, request.POST.get("next")),
            }
            return redirect("initial_password_change")
        return super().post(request, *args, **kwargs)


@require_http_methods(["GET", "POST"])
def initial_password_change(request):
    pending = request.session.get(PENDING_PASSWORD_CHANGE)
    if not pending:
        messages.warning(request, "Accedi prima con la password provvisoria.")
        return redirect("login")

    if request.method == "POST":
        password = request.POST.get("password", "")
        confirmation = request.POST.get("password_confirmation", "")
        if len(password) < 12:
            messages.error(request, "La nuova password deve contenere almeno 12 caratteri.")
        elif password != confirmation:
            messages.error(request, "Le due password non coincidono.")
        else:
            try:
                DirectoryAdminService().cambia_password_iniziale(pending["username"], password)
                user = authenticate(request, username=pending["username"], password=password)
                if not user:
                    raise DirectoryAdminException("Password aggiornata, ma non è stato possibile completare l'accesso. Riprova ad accedere.")
                login(request, user)
                _aggiorna_stato_password_locale(user)
                _aggiorna_scadenze_dopo_password(user)
                destination = pending.get("next") or _default_destination(request)
                request.session.pop(PENDING_PASSWORD_CHANGE, None)
                messages.success(request, "Password aggiornata correttamente.")
                return redirect(destination)
            except Exception as exc:
                messages.error(request, "Cambio password non riuscito: %s" % exc)
    return render(request, "registration/initial_password_change.html", {"username": pending["username"]})


@login_required
@require_http_methods(["GET", "POST"])
def my_account(request):
    from presenze_qr.services import storico_personale, abilitato
    tab = request.GET.get("tab", "anagrafica")
    if request.method == "POST":
        azione = request.POST.get("azione")
        gruppo = GruppoPresenze.objects.filter(utenti=request.user, attivo=True).select_related("referente").first()
        if azione in {"giustificativo", "autodichiarazione"}:
            if not gruppo:
                messages.error(request, "Non appartieni a un gruppo presenze attivo.")
                return redirect("my_account")
            if azione == "giustificativo":
                dal = datetime.strptime(request.POST["dal"], "%Y-%m-%d").date()
                al = datetime.strptime(request.POST["al"], "%Y-%m-%d").date()
                GiustificativoPresenza.objects.create(gruppo=gruppo, utente=request.user, dal=dal, al=al, causale=request.POST.get("causale", "").strip(), note=request.POST.get("note", "").strip())
                messages.success(request, "Giustificativo inviato al referente.")
            else:
                dichiarazione = AutodichiarazioneTimbratura.objects.create(gruppo=gruppo, utente=request.user, registrata_il=datetime.fromisoformat(request.POST["registrata_il"]), verso=request.POST["verso"], motivazione=request.POST.get("motivazione", "").strip())
                if gruppo.referente.email:
                    link = request.build_absolute_uri(reverse("presenze_qr:referente"))
                    mail.send(recipients=[gruppo.referente.email], sender=settings.DEFAULT_FROM_EMAIL, subject="Autodichiarazione presenza da approvare", message=f"È disponibile una nuova autodichiarazione di presenza da approvare nella piattaforma IRIS.\n\nApri: {link}")
                messages.success(request, "Autodichiarazione inviata al referente per approvazione.")
            return redirect("my_account")
        request.user.email_aggiuntiva = request.POST.get("email_aggiuntiva", "").strip()
        request.user.telefono_aggiuntivo = request.POST.get("telefono_aggiuntivo", "").strip()
        request.user.save(update_fields=["email_aggiuntiva", "telefono_aggiuntivo"])
        messages.success(request, "Recapiti aggiuntivi aggiornati.")
        return redirect("%s?tab=anagrafica" % reverse("my_account"))
    try:
        dettaglio = DirectoryAdminService().dettaglio(request.user.username)
    except Exception as exc:
        dettaglio = None; messages.warning(request, "Dati directory non disponibili: %s" % exc)
    uffici = AssegnazioneUfficio.objects.filter(utente=request.user, attiva=True).select_related("ufficio", "ufficio__gruppo_operativo").order_by("ufficio__nome")
    uffici_responsabili = request.user.uffici_responsabili.filter(attivo=True).order_by("nome")
    referente_presenze = GruppoPresenze.objects.filter(referente=request.user, attivo=True).exists()
    # accountExpires può contenere sentinelle AD o date fuori dall'intervallo
    # gestibile dal timezone locale: non devono rompere il rendering del profilo.
    def data_visualizzabile(value):
        try:
            return value if value is not None and 1 <= value.year <= 9990 else None
        except (AttributeError, OverflowError, ValueError):
            return None

    return render(request, "accounts/my_account.html", {
        "dettaglio": dettaglio,
        "timbrature": storico_personale(request.user) if tab == 'presenza' else [],
        "abilitato_qr": settings.PRESENZE_QR_ENABLED and abilitato(request.user),
        "uffici": uffici,
        "uffici_responsabili": uffici_responsabili,
        "tab": tab if tab in {"anagrafica", "uffici", "abilitazioni", "presenza"} else "anagrafica",
        "account_update_contact_email": settings.ACCOUNT_UPDATE_CONTACT_EMAIL,
        "is_public_account": request.get_host().split(":", 1)[0].lower() == settings.PUBLIC_ACCOUNT_HOST,
        "scadenza_password_account": data_visualizzabile(request.user.scadenza_password),
        "scadenza_account_account": data_visualizzabile(request.user.scadenza_account),
        "referente_presenze": referente_presenze,
    })


@login_required
@require_http_methods(["GET", "POST"])
def change_own_password(request):
    if request.method == "POST":
        current = request.POST.get("current_password", "")
        new = request.POST.get("password", "")
        confirm = request.POST.get("password_confirmation", "")
        if len(new) < 12 or new != confirm:
            messages.error(request, "La nuova password deve avere almeno 12 caratteri e coincidere con la conferma.")
        else:
            try:
                ActiveDirectoryService().cambia_password_personale(
                    request.user.username,
                    current,
                    new,
                )
                DirectoryAdminService().rimuovi_password_senza_scadenza(
                    request.user.username
                )
                _aggiorna_stato_password_locale(request.user)
                _aggiorna_scadenze_dopo_password(request.user)
                messages.success(request, "Password aggiornata correttamente.")
                return redirect("my_account")
            except Exception as exc:
                messages.error(request, "Cambio password non riuscito: %s" % exc)
    return render(request, "accounts/change_own_password.html")


@login_required
@require_http_methods(["GET", "POST"])
def profile_completion(request):
    if request.method == "POST":
        email = request.POST.get("email_personale", "").strip()
        mobile = request.POST.get("cellulare_personale", "").strip()
        if not email or not mobile:
            messages.error(request, "E-mail personale e cellulare sono obbligatori.")
        else:
            try:
                detail = DirectoryAdminService().dettaglio(request.user.username)
                DirectoryAdminService().aggiorna_anagrafica(request.user.username, detail["first_name"], detail["last_name"], email, mobile)
                request.user.email_personale, request.user.cellulare_personale = email, mobile
                request.user.save(update_fields=["email_personale", "cellulare_personale"])
                messages.success(request, "Profilo completato correttamente.")
                return redirect(_default_destination(request))
            except Exception as exc: messages.error(request, "Aggiornamento non riuscito: %s" % exc)
    return render(request, "accounts/profile_completion.html")
