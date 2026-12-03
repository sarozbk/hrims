from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.template import Context, Template
from django.template.defaultfilters import date as django_date
from django.template.loader import render_to_string
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from xhtml2pdf import pisa

from base.methods import check_manager
from base.methods import sanitize_mail_template_placeholders
from base.templatetags.basefilters import sanitize_html
from payroll.nepali_calendar import format_payroll_date, nepali_calendar_enabled
from travel.forms import TravelRequestForm
from travel.models import (
    DEFAULT_ORDER_TEMPLATE,
    TRAVEL_ORDER_TEMPLATE_VARIABLES,
    TravelRequest,
    TravelSettings,
)


def _format_travel_date(value):
    if not value:
        return "—"
    if nepali_calendar_enabled():
        return format_payroll_date(value)
    return django_date(value, "j M Y")


def _travel_order_context(travel_request, travel_settings):
    employee = travel_request.employee
    work_info = getattr(employee, "employee_work_info", None)
    company = getattr(work_info, "company_id", None)
    department = getattr(work_info, "department_id", None)
    purpose = escape(travel_request.purpose or "—").replace("\n", "<br>")
    return {
        "company_name": str(company) if company else "",
        "order_title": travel_settings.order_title or "TRAVEL ORDER",
        "order_number": f"TR-{travel_request.pk:06d}",
        "issued_date": _format_travel_date(travel_request.approved_at),
        "employee_name": employee.get_full_name(),
        "employee_badge_id": employee.badge_id or "—",
        "department": str(department) if department else "—",
        "destination": travel_request.destination,
        "purpose": mark_safe(purpose),
        "departure_date": _format_travel_date(travel_request.departure_date),
        "return_date": _format_travel_date(travel_request.return_date),
        "mode_of_travel": travel_request.mode_of_travel or "—",
        "estimated_cost": travel_request.estimated_cost or "—",
        "approved_by": travel_request.approved_by.get_full_name()
        if travel_request.approved_by
        else "—",
        "order_intro": travel_settings.order_intro,
        "order_footer": travel_settings.order_footer,
    }


def _can_manage(user, travel_request):
    # An administrator's explicit change permission takes precedence over
    # the ordinary self-request restriction, matching Leave approvals.
    is_admin = user.has_perm("travel.change_travelrequest")
    employee = getattr(user, "employee_get", None)
    is_manager = bool(employee and check_manager(employee, travel_request.employee))
    policy = TravelSettings.for_employee(travel_request.employee).approval_policy
    if policy == "admin_only":
        return is_admin
    if policy == "manager_only":
        return is_manager
    if is_admin:
        return True
    if employee and travel_request.employee == employee:
        return False
    return is_manager


def _can_cancel(user, travel_request):
    employee = getattr(user, "employee_get", None)
    return bool(employee and travel_request.employee == employee)


@login_required
def travel_dashboard(request):
    employee = getattr(request.user, "employee_get", None)
    can_view_all = request.user.has_perm("travel.view_travelrequest") or request.user.has_perm(
        "travel.change_travelrequest"
    )
    if employee is None and not can_view_all:
        return HttpResponseForbidden()

    today = timezone.localdate()
    trips = TravelRequest.objects.select_related("employee", "approved_by").filter(
        status="approved",
        return_date__gte=today,
    )
    if not can_view_all:
        trips = [
            trip for trip in trips
            if trip.employee == employee or check_manager(employee, trip.employee)
        ]
    trips = sorted(trips, key=lambda trip: (trip.departure_date, trip.return_date))
    active_trips = [trip for trip in trips if trip.departure_date <= today]
    upcoming_trips = [trip for trip in trips if trip.departure_date > today]
    return render(request, "travel/travel_dashboard.html", {
        "active_trips": active_trips,
        "upcoming_trips": upcoming_trips,
        "total_trips": len(trips),
        "active_count": len(active_trips),
        "upcoming_count": len(upcoming_trips),
        "can_view_all": can_view_all,
    })


@login_required
def travel_requests(request):
    employee = getattr(request.user, "employee_get", None)
    can_view_all = request.user.has_perm("travel.view_travelrequest")
    if employee is None and not can_view_all:
        return HttpResponseForbidden()
    requests = TravelRequest.objects.select_related("employee", "approved_by")
    if not can_view_all:
        requests = [item for item in requests if item.employee == employee or check_manager(employee, item.employee)]
    requests = list(requests)
    return _render_requests(request, requests, employee, "Travel Requests", True)


@login_required
def my_travel_requests(request):
    employee = getattr(request.user, "employee_get", None)
    if employee is None:
        return HttpResponseForbidden()
    requests = TravelRequest.objects.select_related("employee", "approved_by").filter(
        employee=employee
    )
    return _render_requests(request, requests, employee, "My Travel Requests", True)


@login_required
def travel_approvals(request):
    employee = getattr(request.user, "employee_get", None)
    can_view_all = request.user.has_perm("travel.change_travelrequest")
    if employee is None and not can_view_all:
        return HttpResponseForbidden()
    requests = TravelRequest.objects.select_related("employee", "approved_by").filter(
        status__in=("requested", "cancel_requested")
    )
    if not can_view_all:
        requests = [
            item for item in requests
            if check_manager(employee, item.employee)
        ]
    return _render_requests(request, requests, employee, "Travel Approvals", False)


def _render_requests(request, requests, employee, page_title, show_request):
    requests = list(requests)
    for item in requests:
        item.can_decide = item.status == "requested" and _can_manage(request.user, item)
        item.can_cancel = item.status in ("requested", "approved") and _can_cancel(
            request.user, item
        )
        item.can_decide_cancellation = (
            item.status == "cancel_requested" and _can_manage(request.user, item)
        )
    return render(request, "travel/travel_requests.html", {
        "travel_requests": requests,
        "employee": employee,
        "page_title": page_title,
        "show_request": show_request,
    })


@login_required
def travel_request_create(request):
    employee = getattr(request.user, "employee_get", None)
    if employee is None:
        return HttpResponseForbidden()
    form = TravelRequestForm(
        request.POST or None,
        travel_settings=TravelSettings.for_employee(employee),
    )
    if request.method == "POST" and form.is_valid():
        travel_request = form.save(commit=False)
        travel_request.employee = employee
        try:
            travel_request.full_clean()
        except ValidationError as error:
            form.add_error(None, error)
        else:
            travel_request.save()
            messages.success(request, _("Travel request submitted."))
            return redirect("travel-requests")
    return render(request, "travel/travel_request_form.html", {"form": form})


@login_required
def travel_settings(request):
    if not request.user.has_perm("travel.change_travelsettings"):
        return HttpResponseForbidden()
    employee = getattr(request.user, "employee_get", None)
    company = getattr(getattr(employee, "employee_work_info", None), "company_id", None)
    settings = TravelSettings.objects.filter(company_id=company).first()
    if settings is None:
        settings = TravelSettings(company_id=company)
    if request.method == "POST":
        settings.approval_policy = request.POST.get("approval_policy", "manager_or_admin")
        settings.allowed_modes = request.POST.get("allowed_modes", "")
        order_template = sanitize_mail_template_placeholders(
            request.POST.get("order_template", ""),
            TRAVEL_ORDER_TEMPLATE_VARIABLES,
        )
        settings.order_template = sanitize_html(order_template)
        settings.save()
        messages.success(request, _("Travel configuration saved."))
        return redirect("travel-settings")
    return render(request, "travel/travel_settings.html", {
        "settings": settings,
        "order_template": settings.order_template or DEFAULT_ORDER_TEMPLATE,
        "approval_policies": settings._meta.get_field("approval_policy").choices,
        "order_template_variables": TRAVEL_ORDER_TEMPLATE_VARIABLES,
    })


@login_required
def travel_request_decide(request, pk, decision):
    if request.method != "POST" or decision not in (
        "approve",
        "reject",
        "cancel",
        "approve_cancel",
        "reject_cancel",
    ):
        return HttpResponseForbidden()
    travel_request = get_object_or_404(TravelRequest, pk=pk)
    if decision == "cancel":
        if not _can_cancel(request.user, travel_request):
            return HttpResponseForbidden()
        if travel_request.status not in ("requested", "approved"):
            messages.info(request, _("This travel request cannot be cancelled."))
            return redirect("travel-requests")
        if travel_request.status == "approved":
            travel_request.status = "cancel_requested"
            messages.success(request, _("Travel cancellation requested."))
        else:
            travel_request.status = "cancelled"
            travel_request.approved_by = None
            travel_request.approved_at = None
            travel_request.reject_reason = ""
            messages.success(request, _("Travel request cancelled."))
        travel_request.save()
        return redirect("travel-requests")
    if decision in ("approve_cancel", "reject_cancel"):
        if not _can_manage(request.user, travel_request):
            return HttpResponseForbidden()
        if travel_request.status != "cancel_requested":
            messages.info(request, _("This travel cancellation has already been decided."))
            return redirect("travel-requests")
        if decision == "approve_cancel":
            travel_request.status = "cancelled"
            travel_request.approved_by = None
            travel_request.approved_at = None
            travel_request.reject_reason = ""
            messages.success(request, _("Travel cancellation approved."))
        else:
            travel_request.status = "approved"
            messages.success(request, _("Travel cancellation rejected."))
        travel_request.save()
        return redirect("travel-requests")
    if not _can_manage(request.user, travel_request):
        return HttpResponseForbidden()
    if travel_request.status != "requested":
        messages.info(request, _("This travel request has already been decided."))
        return redirect("travel-requests")
    if decision == "approve":
        travel_request.status = "approved"
        travel_request.approved_by = getattr(request.user, "employee_get", None)
        travel_request.approved_at = timezone.now()
        travel_request.reject_reason = ""
        messages.success(request, _("Travel request approved."))
    else:
        travel_request.status = "rejected"
        travel_request.reject_reason = request.POST.get("reject_reason", "").strip()
        messages.success(request, _("Travel request rejected."))
    travel_request.save()
    return redirect("travel-requests")


@login_required
def travel_order_print(request, pk):
    travel_request = get_object_or_404(TravelRequest, pk=pk)
    employee = getattr(request.user, "employee_get", None)
    if not (request.user.has_perm("travel.view_travelrequest") or
            travel_request.employee == employee or _can_manage(request.user, travel_request)):
        return HttpResponseForbidden()
    if travel_request.status != "approved":
        return HttpResponseForbidden(_("Only approved travel requests have a travel order."))
    travel_settings = TravelSettings.for_employee(travel_request.employee)
    order_template = sanitize_mail_template_placeholders(
        travel_settings.order_template or DEFAULT_ORDER_TEMPLATE,
        TRAVEL_ORDER_TEMPLATE_VARIABLES,
    )
    order_template = sanitize_html(order_template)
    try:
        order_body = Template(order_template).render(
            Context(_travel_order_context(travel_request, travel_settings))
        )
    except Exception:
        order_body = Template(DEFAULT_ORDER_TEMPLATE).render(
            Context(_travel_order_context(travel_request, travel_settings))
        )
    html = render_to_string("travel/travel_order.html", {
        "order_body": order_body,
    }, request=request)
    output = BytesIO()
    result = pisa.CreatePDF(src=html, dest=output)
    if result.err:
        return HttpResponse(_("Unable to generate the travel order."), status=500)
    response = HttpResponse(output.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="travel-order-{travel_request.pk}.pdf"'
    return response
