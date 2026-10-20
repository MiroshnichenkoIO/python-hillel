from copy import deepcopy
from decimal import Decimal
from typing import Iterator

from django.conf import settings
from django.http import HttpRequest

from catalog.models import Product


class Cart:
    """Cart in session: {product_id: {'quantity': int, 'price': str}}"""

    def __init__(self, request: HttpRequest) -> None:
        """Initialise the cart"""
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart

    def add(self, product: Product, quantity: int = 1, override_quantity: bool = False) -> None:
        """Add a product to the cart"""
        product_id = str(product.id)
        if product_id not in self.cart:
            self.cart[product_id] = {'quantity': 0, 'price': str(product.price)}
        if override_quantity:
            self.cart[product_id]['quantity'] = quantity
        else:
            self.cart[product_id]['quantity'] += quantity
        self.cart[product_id]['quantity'] = min(self.cart[product_id]['quantity'], product.stock)
        self.save()

    def save(self) -> None:
        """Save the cart"""
        self.session.modified = True

    def remove(self, product: Product) -> None:
        """Remove a product from the cart"""
        self.cart.pop(str(product.id), None)
        self.save()

    def __iter__(self) -> Iterator[dict]:
        products = Product.objects.filter(id__in=self.cart.keys())
        cart = deepcopy(self.cart)
        for product in products:
            cart[str(product.id)]['product'] = product
        for item in cart.values():
            if 'product' not in item:
                continue
            item['price'] = Decimal(item['price'])
            item['total_price'] = item['price'] * item['quantity']
            yield item

    def __len__(self) -> int:
        """Return the number of items in the cart"""
        return sum(item['quantity'] for item in self.cart.values())

    def get_total_price(self) -> Decimal:
        """Return the total price of the cart"""
        return sum((Decimal(item['price']) * item['quantity'] for item in self.cart.values()), Decimal('0'))

    def clear(self) -> None:
        """Remove cart from session"""
        del self.session[settings.CART_SESSION_ID]
        self.save()
