from django.urls import path

from . import views

app_name = "receipts"

urlpatterns = [
    path("", views.ReceiptListView.as_view(), name="receipt_list"),
    path(
        "receipts/<int:pk>/",
        views.ReceiptDetailView.as_view(),
        name="receipt_detail",
    ),
    path(
        "receipts/<int:pk>/retry/",
        views.ReceiptRetryView.as_view(),
        name="receipt_retry",
    ),
    path(
        "check/<uuid:key>/",
        views.PublicReceiptView.as_view(),
        name="public_receipt",
    ),
    path("shifts/", views.ShiftListView.as_view(), name="shift_list"),
    path(
        "shifts/<int:pk>/",
        views.ShiftDetailView.as_view(),
        name="shift_detail",
    ),
]
