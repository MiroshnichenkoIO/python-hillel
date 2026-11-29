from django.urls import path
from . import views

app_name = 'products'

urlpatterns = [
    # path("", views.home, name="home"),
    path("", views.product_list, name="list"),
    path("search/", views.product_search, name="search"),
    path("<int:product_id>/", views.product_detail, name="detail"),
    path("routing-demo/", views.routing_demo, name="routing-demo"),
    path("resolve-demo/", views.resolve_demo, name="resolve-demo"),
    path("sentry-test/", views.sentry_test, name="sentry-test"),
]
