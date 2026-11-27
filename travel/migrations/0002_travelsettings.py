import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("travel", "0001_initial"),
        ("base", "0022_jobposition_headcount"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="TravelSettings",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True,
                        blank=True,
                        null=True,
                        verbose_name="Created At",
                    ),
                ),
                ("is_active", models.BooleanField(default=True, verbose_name="Active")),
                (
                    "approval_policy",
                    models.CharField(
                        choices=[
                            ("manager_or_admin", "Manager or Administrator"),
                            ("manager_only", "Manager Only"),
                            ("admin_only", "Administrator Only"),
                        ],
                        default="manager_or_admin",
                        max_length=30,
                    ),
                ),
                (
                    "allowed_modes",
                    models.TextField(
                        blank=True,
                        default="Air\nBus\nTrain\nPersonal Vehicle\nTaxi",
                        help_text="Enter one travel mode per line.",
                    ),
                ),
                (
                    "order_title",
                    models.CharField(default="TRAVEL ORDER", max_length=120),
                ),
                (
                    "order_intro",
                    models.TextField(
                        blank=True,
                        default="This order authorizes {employee} to travel to {destination} for official business as described below.",
                        help_text="Available placeholders: {employee}, {destination}.",
                    ),
                ),
                (
                    "order_footer",
                    models.TextField(
                        blank=True,
                        default="The employee is authorized to undertake the above official travel within the stated dates. Any changes to the itinerary should be approved by the appropriate manager.",
                    ),
                ),
                (
                    "company_id",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        to="base.company",
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        editable=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Created By",
                    ),
                ),
                (
                    "modified_by",
                    models.ForeignKey(
                        blank=True,
                        editable=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(class)s_modified_by",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Modified By",
                    ),
                ),
            ],
            options={
                "verbose_name": "Travel Configuration",
                "verbose_name_plural": "Travel Configuration",
            },
        ),
    ]
