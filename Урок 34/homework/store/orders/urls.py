from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.OrderListView.as_view(), name="order_list"),
    path("create/", views.order_create, name="order_create"),
    path(
        "process/<int:order_id>/",
        views.payment_process,
        name="payment_process",
    ),
    path(
        "completed/<int:order_id>/",
        views.payment_completed,
        name="payment_completed",
    ),
    path(
        "canceled/<int:order_id>/",
        views.payment_canceled,
        name="payment_canceled",
    ),
    path("cancel/<int:order_id>/", views.order_cancel, name="order_cancel"),
    path("webhook/", views.stripe_webhook, name="stripe_webhook"),
    path("api/my/", views.my_orders_api, name="my_orders_api"),
]
