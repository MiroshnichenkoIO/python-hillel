from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.ProductListView.as_view(), name="product_list"),
    path(
        "products/add/",
        views.ProductCreateView.as_view(),
        name="product_create",
    ),
    path(
        "products/<int:pk>/",
        views.ProductDetailView.as_view(),
        name="product_detail",
    ),
    path(
        "products/<int:pk>/edit/",
        views.ProductUpdateView.as_view(),
        name="product_update",
    ),
    path(
        "products/<int:pk>/delete/",
        views.ProductDeleteView.as_view(),
        name="product_delete",
    ),
    path("async/products/", views.product_list_api, name="product_list_api"),
    path(
        "async/products/<int:pk>/",
        views.product_detail_api,
        name="product_detail_api",
    ),
    path("async/stats/", views.shop_stats_api, name="shop_stats_api"),
    path("sentry-debug/", views.sentry_debug, name="sentry_debug"),
]
