from django.urls import path

from .views import SalesReportView

app_name = "sales"

urlpatterns = [
    path("report/", SalesReportView.as_view(), name="report"),
]
