from django.http import HttpRequest

from .cart import Cart


def cart(request: HttpRequest) -> dict:
    """Cart in every template"""
    return {'cart': Cart(request.session)}
