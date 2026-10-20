from django.db import transaction
from django.db.models import F

from cart.cart import Cart
from catalog.models import Product

from .models import Order, OrderItem


class EmptyCartError(Exception):
    """Cart is empty"""


class OutOfStockError(Exception):
    """Not enough stock"""


@transaction.atomic
def create_order(cart: Cart, customer_name: str, email: str) -> Order:
    """Order from cart"""
    rows = list(cart)
    if not rows:
        raise EmptyCartError
    order = Order.objects.create(customer_name=customer_name, email=email)
    for row in rows:
        product = Product.objects.select_for_update().get(pk=row['product'].pk)
        if product.stock < row['quantity']:
            raise OutOfStockError(product.name)
        OrderItem.objects.create(order=order, product=product, price=product.price, quantity=row['quantity'])
        Product.objects.filter(pk=product.pk).update(stock=F('stock') - row['quantity'])
    cart.clear()
    return order
