from django.urls import path

from travel import views


urlpatterns = [
    path("dashboard/", views.travel_dashboard, name="travel-dashboard"),
    path("", views.travel_requests, name="travel-requests"),
    path("my/", views.my_travel_requests, name="my-travel-requests"),
    path("approvals/", views.travel_approvals, name="travel-approvals"),
    path("settings/", views.travel_settings, name="travel-settings"),
    path("create/", views.travel_request_create, name="travel-request-create"),
    path("<int:pk>/order/", views.travel_order_print, name="travel-order-print"),
    path("<int:pk>/<str:decision>/", views.travel_request_decide, name="travel-request-decide"),
]
