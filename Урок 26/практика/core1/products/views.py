from rest_framework import generics, viewsets
from rest_framework.throttling import AnonRateThrottle
from .models import Product
from .serializers import ProductSerializer


class ProductListView(generics.ListAPIView):
    """Список товарів."""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer


class ProductCreateView(generics.CreateAPIView):
    """Новий товар."""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    throttle_classes = [AnonRateThrottle]


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Один товар."""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer


class ProductViewSet(viewsets.ModelViewSet):
    """Усі операції."""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
