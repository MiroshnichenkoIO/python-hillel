from django.urls import path

from .views import OrdersReportView, SalesReportView, StockReportView

app_name = "sales"

urlpatterns = [
    path("report/", SalesReportView.as_view(), name="report"),
    path("stock/", StockReportView.as_view(), name="stock_report"),
    path("orders/", OrdersReportView.as_view(), name="orders_report"),
]
