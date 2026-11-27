from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

MENU = _("Travel")
IMG_SRC = "images/ui/travel.svg"
SUBMENUS = [
    {
        "menu": _("Dashboard"),
        "redirect": reverse_lazy("travel-dashboard"),
        "accessibility": "travel.sidebar.dashboard_accessibility",
    },
    {
        "menu": _("My Travel Requests"),
        "redirect": reverse_lazy("my-travel-requests"),
    },
    {
        "menu": _("Travel Approvals"),
        "redirect": reverse_lazy("travel-approvals"),
        "accessibility": "travel.sidebar.approval_accessibility",
    },
    {
        "menu": _("Travel Requests"),
        "redirect": reverse_lazy("travel-requests"),
    },
    {
        "menu": _("Configuration"),
        "redirect": reverse_lazy("travel-settings"),
        "accessibility": "travel.sidebar.settings_accessibility",
    },
]


def dashboard_accessibility(request, submenu, user_perms, *args, **kwargs):
    return bool(
        getattr(request.user, "employee_get", None)
        or request.user.has_perm("travel.view_travelrequest")
        or request.user.has_perm("travel.change_travelrequest")
    )


def approval_accessibility(request, submenu, user_perms, *args, **kwargs):
    if request.user.has_perm("travel.change_travelrequest"):
        return True
    employee = getattr(request.user, "employee_get", None)
    if employee is None:
        return False
    from employee.models import EmployeeWorkInformation

    return EmployeeWorkInformation.objects.filter(reporting_manager_id=employee).exists()


def settings_accessibility(request, submenu, user_perms, *args, **kwargs):
    return request.user.has_perm("travel.change_travelsettings")
