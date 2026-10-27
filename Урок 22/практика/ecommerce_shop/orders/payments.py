import hashlib
import hmac
import json
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from .models import Order


class InvalidSignatureError(Exception):
    """Signature does not match"""


class PaymentNotAllowedError(Exception):
    """Order cannot be paid"""


def sign(body: bytes) -> str:
    """HMAC signature of the body"""
    return hmac.new(settings.PAYMENT_SECRET.encode(), body, hashlib.sha256).hexdigest()


def build_event(payment_id: str, status: str, amount: Decimal) -> bytes:
    """Webhook body as the provider sends it"""
    return json.dumps({'payment_id': payment_id, 'status': status, 'amount': str(amount)}).encode()


@transaction.atomic
def start_payment(order_id: int) -> str:
    """Create payment for the order, return payment_id"""
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status not in ('created', 'pending'):
        raise PaymentNotAllowedError(order.status)
    if order.payment_id is None:
        order.payment_id = uuid.uuid4().hex
    order.status = 'pending'
    order.save(update_fields=['payment_id', 'status', 'updated_at'])
    return order.payment_id


@transaction.atomic
def handle_event(body: bytes, signature: str) -> bool:
    """Process webhook, return True if the order changed"""
    if not hmac.compare_digest(sign(body), signature):
        raise InvalidSignatureError
    data = json.loads(body)
    order = Order.objects.select_for_update().get(payment_id=data['payment_id'])
    if order.status in ('paid', 'shipped', 'completed', 'canceled'):
        return False
    if data['status'] == 'success' and Decimal(data['amount']) == order.get_global_cost():
        order.status = 'paid'
        order.paid = True
    else:
        order.status = 'created'
        order.payment_id = None
    order.save(update_fields=['status', 'paid', 'payment_id', 'updated_at'])
    return True
