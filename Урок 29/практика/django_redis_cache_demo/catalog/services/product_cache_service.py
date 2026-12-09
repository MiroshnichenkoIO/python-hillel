from django.core.cache import cache
from catalog.models import Product
from catalog.services.cache_keys import CacheKeys


class ProductCacheService:
    PRODUCT_LIST_TIMEOUT = 300
    PRODUCT_DETAIL_TIMEOUT = 600

    @staticmethod
    def get_product_list():
        key = CacheKeys.PRODUCT_LIST
        products = cache.get(key)
        if products:
            return products
        products = list(
            Product.objects.filter(is_active=True).select_related("category").values(
                "id",
                "name",
                "slug",
                "price",
                "stock",
                "category__name",
            )
        )
        cache.set(key, products, timeout=ProductCacheService.PRODUCT_LIST_TIMEOUT)
        return products

    @staticmethod
    def get_product_detail(product_id):
        key = CacheKeys.product_detail(product_id)
        product = cache.get(key)
        if product:
            return product
        product = (
            Product.objects.filter(id=product_id, is_active=True).values(
                "id",
                "name",
                "slug",
                "description",
                "price",
                "stock",
                "category_id",
                "category__name",
                "created_at",
                "updated_at",
            ).first()
        )
        if product:
            cache.set(
                key,
                product,
                timeout=ProductCacheService.PRODUCT_DETAIL_TIMEOUT
            )
        return product

    @staticmethod
    def invalidate_product_list():
        cache.delete(CacheKeys.PRODUCT_LIST)

    @staticmethod
    def invalidate_product_detail(product_id):
        cache.delete(
            CacheKeys.product_detail(product_id)
        )

    @staticmethod
    def get_products_by_category(category_id):
        key = CacheKeys.products_by_category(category_id)
        products = cache.get(key)
        if products:
            return products
        products = list(
            Product.objects.filter(
                category_id=category_id,
                is_active=True,
            ).values(
                "id",
                "name",
                "slug",
                "price",
                "stock",
            )
        )
        cache.set(key, products, timeout=ProductCacheService.PRODUCT_LIST_TIMEOUT)
        return products
