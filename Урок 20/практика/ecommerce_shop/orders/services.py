from django.db import transaction
from django.db.models import F

from cart.cart import Cart
from catalog.models import Product

from .models import Customer, Order, OrderItem


class EmptyCartError(Exception):
    """Cart is empty"""


class OutOfStockError(Exception):
    """Not enough stock"""


@transaction.atomic
def create_order(cart: Cart, customer_data: dict, user=None) -> Order:
    """Order from cart"""
    rows = list(cart)
    if not rows:
        raise EmptyCartError
    if user is not None and user.is_authenticated:
        customer, _ = Customer.objects.update_or_create(user=user, defaults=customer_data)
    else:
        customer = Customer.objects.create(**customer_data)
    order = Order.objects.create(customer=customer, **customer_data)
    for row in rows:
        product = Product.objects.select_for_update().get(pk=row['product'].pk)
        if product.stock < row['quantity']:
            raise OutOfStockError(product.name)
        OrderItem.objects.create(order=order, product=product, price=row['price'], quantity=row['quantity'])
        Product.objects.filter(pk=product.pk).update(stock=F('stock') - row['quantity'])
    cart.clear()
    return order
