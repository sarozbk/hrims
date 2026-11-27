from django.core.exceptions import ValidationError
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from base.models import Company
from employee.models import Employee
from horilla.models import HorillaModel


TRAVEL_STATUS = (
    ("requested", _("Requested")),
    ("approved", _("Approved")),
    ("rejected", _("Rejected")),
    ("cancel_requested", _("Cancellation Requested")),
    ("cancelled", _("Cancelled")),
)

APPROVAL_POLICIES = (
    ("manager_or_admin", _("Manager or Administrator")),
    ("manager_only", _("Manager Only")),
    ("admin_only", _("Administrator Only")),
)

DEFAULT_ORDER_TEMPLATE = """
<div class="travel-order-header" style="text-align:center; border-bottom:2px solid #234e70; padding-bottom:14px; margin-bottom:24px;">
  <div style="font-size:18px; font-weight:bold; color:#234e70;">{{ company_name }}</div>
  <h1 style="font-size:20px; margin:10px 0 0; letter-spacing:1px;">{{ order_title }}</h1>
</div>
<div style="text-align:right; color:#64748b; margin-bottom:18px;">Order No.: {{ order_number }}<br>Issued: {{ issued_date }}</div>
<p>{{ order_intro }}</p>
<table style="width:100%; border-collapse:collapse; margin:18px 0 28px;">
  <tbody>
    <tr><td style="width:32%; font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Employee</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ employee_name }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Employee ID</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ employee_badge_id }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Department</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ department }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Destination</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ destination }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Purpose</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ purpose }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Departure Date</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ departure_date }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Return Date</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ return_date }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Mode of Travel</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ mode_of_travel }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Estimated Cost</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ estimated_cost }}</td></tr>
    <tr><td style="font-weight:bold; background:#f1f5f9; padding:9px 10px; border:1px solid #cbd5e1;">Approved By</td><td style="padding:9px 10px; border:1px solid #cbd5e1;">{{ approved_by }}</td></tr>
  </tbody>
</table>
<p>{{ order_footer }}</p>
<table style="width:100%; margin-top:65px;">
  <tbody><tr>
    <td style="width:50%; border:0; padding:8px 12px 0 0; vertical-align:bottom;"><div style="margin-top:45px; border-top:1px solid #334155; width:85%;"></div>Employee Signature / Date</td>
    <td style="width:50%; border:0; padding:8px 12px 0 0; vertical-align:bottom;"><div style="margin-top:45px; border-top:1px solid #334155; width:85%;"></div>Approving Authority / Date</td>
  </tr></tbody>
</table>
""".strip()

TRAVEL_ORDER_TEMPLATE_VARIABLES = (
    "company_name",
    "order_title",
    "order_number",
    "issued_date",
    "employee_name",
    "employee_badge_id",
    "department",
    "destination",
    "purpose",
    "departure_date",
    "return_date",
    "mode_of_travel",
    "estimated_cost",
    "approved_by",
    "order_intro",
    "order_footer",
)


class TravelRequest(HorillaModel):
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="travel_requests", verbose_name=_("Employee")
    )
    destination = models.CharField(max_length=255, verbose_name=_("Destination"))
    purpose = models.TextField(verbose_name=_("Purpose of Travel"))
    departure_date = models.DateField(verbose_name=_("Departure Date"))
    return_date = models.DateField(verbose_name=_("Return Date"))
    mode_of_travel = models.CharField(max_length=100, blank=True, verbose_name=_("Mode of Travel"))
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        verbose_name=_("Estimated Cost"),
    )
    status = models.CharField(max_length=20, choices=TRAVEL_STATUS, default="requested")
    approved_by = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_travel_requests", verbose_name=_("Approved By")
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    reject_reason = models.TextField(blank=True, verbose_name=_("Rejection Reason"))
    objects = HorillaCompanyManager(related_company_field="employee__employee_work_info__company_id")

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("Travel Request")
        verbose_name_plural = _("Travel Requests")

    def clean(self):
        super().clean()
        if self.departure_date and self.return_date and self.return_date < self.departure_date:
            raise ValidationError({"return_date": _("Return date must be on or after departure date.")})

        if not self.employee_id or not self.departure_date or not self.return_date:
            return

        active_statuses = ("requested", "approved", "cancel_requested")
        overlapping_requests = TravelRequest.objects.filter(
            employee_id=self.employee_id,
            status__in=active_statuses,
            departure_date__lte=self.return_date,
            return_date__gte=self.departure_date,
        )
        if self.pk:
            overlapping_requests = overlapping_requests.exclude(pk=self.pk)

        if overlapping_requests.exists():
            raise ValidationError(
                _(
                    "This employee already has a travel request covering part or all "
                    "of these dates."
                )
            )

        if self._state.adding and self.mode_of_travel:
            travel_settings = TravelSettings.for_employee(self.employee)
            allowed_modes = {mode for mode, _ in travel_settings.mode_choices()}
            if allowed_modes and self.mode_of_travel not in allowed_modes:
                raise ValidationError(
                    {"mode_of_travel": _("Select a travel mode from the configured options.")}
                )

    def __str__(self):
        return f"{self.employee} — {self.destination} ({self.departure_date})"


class TravelSettings(HorillaModel):
    company_id = models.ForeignKey(Company, null=True, blank=True, on_delete=models.PROTECT)
    approval_policy = models.CharField(
        max_length=30, choices=APPROVAL_POLICIES, default="manager_or_admin"
    )
    allowed_modes = models.TextField(
        blank=True,
        default="Air\nBus\nTrain\nPersonal Vehicle\nTaxi",
        help_text=_("Enter one travel mode per line."),
    )
    order_title = models.CharField(max_length=120, default=_("TRAVEL ORDER"))
    order_intro = models.TextField(
        blank=True,
        default=_(
            "This order authorizes {employee} to travel to {destination} "
            "for official business as described below."
        ),
        help_text=_("Available placeholders: {employee}, {destination}."),
    )
    order_footer = models.TextField(
        blank=True,
        default=_(
            "The employee is authorized to undertake the above official travel "
            "within the stated dates. Any changes to the itinerary should be "
            "approved by the appropriate manager."
        ),
    )
    order_template = models.TextField(blank=True, default="")
    objects = HorillaCompanyManager("company_id")

    class Meta:
        verbose_name = _("Travel Configuration")
        verbose_name_plural = _("Travel Configuration")

    def mode_choices(self):
        return [
            (mode.strip(), mode.strip())
            for mode in self.allowed_modes.splitlines()
            if mode.strip()
        ]

    @classmethod
    def for_employee(cls, employee):
        company = getattr(getattr(employee, "employee_work_info", None), "company_id", None)
        return (
            cls.objects.filter(company_id=company).first()
            or cls.objects.filter(company_id__isnull=True).first()
            or cls()
        )
