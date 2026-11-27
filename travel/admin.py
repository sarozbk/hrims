from django.contrib import admin

from travel.models import TravelRequest, TravelSettings


@admin.register(TravelRequest)
class TravelRequestAdmin(admin.ModelAdmin):
    list_display = ("employee", "destination", "departure_date", "return_date", "status")
    list_filter = ("status", "departure_date")
    search_fields = ("employee__badge_id", "destination", "purpose")


@admin.register(TravelSettings)
class TravelSettingsAdmin(admin.ModelAdmin):
    list_display = ("company_id", "approval_policy", "order_title")
    list_filter = ("approval_policy",)
    search_fields = ("company_id__name", "order_title")
