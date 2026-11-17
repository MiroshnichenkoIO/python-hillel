from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ProductListView, ProductCreateView, ProductDetailView, ProductViewSet,
)

router = DefaultRouter()
router.register(r"products", ProductViewSet, basename="product")

urlpatterns = [
    path("", include(router.urls)),
    path(
        "generics/products/",
        ProductListView.as_view(),
        name="product_list",
    ),
    path(
        "generics/products/create/",
        ProductCreateView.as_view(),
        name="product_create",
    ),
    path(
        "generics/products/<int:pk>/",
        ProductDetailView.as_view(),
        name="product_detail",
    ),
]
