from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from imports.api import ImportViewSet, SalesExportView
from orders.api import PickupOrderViewSet
from sales.api import (
    CashierView,
    PosProductView,
    SaleViewSet,
    ShiftViewSet,
)

from .views import (
    ProductViewSet,
    CartItemViewSet,
    CartViewSet,
    CategoryViewSet,
    OrderViewSet,
)

router = DefaultRouter()
router.register(r"categories", CategoryViewSet, basename="category")
router.register(r"products", ProductViewSet, basename="product")
router.register(r"cart/items", CartItemViewSet, basename="cart-item")
router.register(r"cart", CartViewSet, basename="cart")
router.register(r"orders", OrderViewSet, basename="order")
router.register(r"import", ImportViewSet, basename="import")
router.register(r"pos/sales", SaleViewSet, basename="pos-sale")
router.register(r"pos/orders", PickupOrderViewSet, basename="pos-order")
router.register(r"pos/shift", ShiftViewSet, basename="pos-shift")

urlpatterns = [
    path("", include(router.urls)),
    path("export/sales/", SalesExportView.as_view(), name="export-sales"),
    path("pos/me/", CashierView.as_view(), name="pos-me"),
    path("pos/products/", PosProductView.as_view(), name="pos-products"),
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("token/verify/", TokenVerifyView.as_view(), name="token_verify"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
