from django.urls import path
from .views import test_view, test_view_2

urlpatterns = [
    path('', test_view, name='test_view'),
    path('view/', test_view_2, name='test_view_2'),
]
