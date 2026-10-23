from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('create/', views.order_create, name='order_create'),
    path('<int:pk>/', views.order_detail, name='order_detail'),
    path('payment/<int:order_id>/', views.payment_process, name='payment_process'),
    path('<int:pk>/pay/', views.order_pay, name='order_pay'),
    path('gateway/<str:payment_id>/', views.gateway, name='gateway'),
    path('webhook/', views.payment_webhook, name='webhook'),
]
