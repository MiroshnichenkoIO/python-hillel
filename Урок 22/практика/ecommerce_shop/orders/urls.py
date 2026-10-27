from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('create/', views.order_create, name='order_create'),
    path('<int:pk>/', views.order_detail, name='order_detail'),
    path('process/<int:order_id>/', views.payment_process, name='payment_process'),
    path('completed/<int:order_id>/', views.payment_completed, name='payment_completed'),
    path('canceled/<int:order_id>/', views.payment_canceled, name='payment_canceled'),
    path('<int:pk>/pay/', views.order_pay, name='order_pay'),
    path('gateway/<str:payment_id>/', views.gateway, name='gateway'),
    path('webhook/', views.payment_webhook, name='stripe_webhook'),
    path('fakepay-webhook/', views.fakepay_webhook, name='fakepay_webhook'),
]
