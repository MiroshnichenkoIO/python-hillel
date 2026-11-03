from django.db.models import F
from django.db.models.signals import post_save
from django.dispatch import receiver

from catalog.models import Product
from orders.models import OrderItem


@receiver(post_save, sender=OrderItem)
def decrease_stock(sender, instance: OrderItem, created: bool, **kwargs) -> None:
    """Decrease product stock for new order item"""
    if created:
        Product.objects.filter(pk=instance.product_id).update(stock=F('stock') - instance.quantity)
