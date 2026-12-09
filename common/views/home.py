from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render
from django.utils import timezone
from accounts.services.directory_admin_service import DirectoryAdminService
from spid_cie.services import SpidCieService
from common.module_access import (
    DirectoryAdministrationAccessMixin,
    DirigenzaAccessMixin,
    MonitorPortineriaAccessMixin,
    PortineriaAccessMixin,
    UfficiAccessMixin,
)


def home(request):
    """
    Pagina iniziale dell'applicazione.

    Mostra tutte le aree disponibili. I controlli
    autorizzativi vengono effettuati quando l'utente
    prova ad accedere alla singola area.
    """

    if request.get_host().split(":", 1)[0].lower() == settings.PUBLIC_CITIZEN_HOST:
        identity = SpidCieService.identity_from_session(request)
        return render(request, "common/citizen_home.html", {
            "citizen_authenticated": identity is not None,
            "citizen_identity": identity,
        })
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    has_offices = UfficiAccessMixin.has_module_access(request.user)
    has_dirigenza = DirigenzaAccessMixin.has_module_access(request.user)
    can_portineria = PortineriaAccessMixin.has_module_access(request.user)
    can_manage_directory = DirectoryAdministrationAccessMixin.has_module_access(request.user)
    password_expiry = None
    password_days_remaining = None
    password_never_expires = False
    password_expiring_soon = False
    try:
        password_info = DirectoryAdminService().dettaglio(request.user.username)
        password_expiry = password_info.get("password_expiry")
        password_never_expires = password_info.get("password_never_expires", False)
        if password_expiry and not password_never_expires:
            password_days_remaining = max(0, (timezone.localdate(password_expiry) - timezone.localdate()).days)
            password_expiring_soon = password_days_remaining <= 15
    except Exception:
        pass
    return render(request, "common/home.html", {
        "can_portineria": can_portineria,
        "can_offices": has_offices,
        "can_dirigenza": has_dirigenza,
        "can_monitor": MonitorPortineriaAccessMixin.has_module_access(request.user),
        "can_manage_directory": can_manage_directory,
        "password_expiry": password_expiry,
        "password_days_remaining": password_days_remaining,
        "password_never_expires": password_never_expires,
        "password_expiring_soon": password_expiring_soon,
    })
