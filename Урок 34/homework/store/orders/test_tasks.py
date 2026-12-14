import csv
from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.sessions.models import Session
from django.core import mail
from django.utils import timezone

from config.celery import app
from orders.models import Order, OrderItem
from orders.tasks import generate_sales_report, send_order_email_task
from shop.tests.factories import ProductFactory
from users.tasks import clear_expired_sessions


def make_order(paid: bool, quantity: int) -> Order:
    """Замовлення."""
    order = Order.objects.create(
        first_name="Ігор",
        last_name="Мірошниченко",
        email="igor@test.ua",
        city="Київ",
        address="вул. Хрещатик, 1",
        paid=paid,
    )
    OrderItem.objects.create(
        order=order,
        product=ProductFactory(name="Кобзар"),
        price=Decimal("200.00"),
        quantity=quantity,
    )
    return order


@pytest.mark.django_db
class TestOrderEmailTask:
    """Лист."""

    def test_send(self) -> None:
        """Надіслано."""
        # Generated with AI, reviewed and modified
        order = make_order(paid=False, quantity=2)
        result = send_order_email_task.delay(order.id)
        assert result.get() == "igor@test.ua"
        assert len(mail.outbox) == 1
        assert "400" in mail.outbox[0].body


@pytest.mark.django_db
class TestSalesReport:
    """Звіт."""

    def test_only_paid(self, settings, tmp_path) -> None:
        """Лише оплачені."""
        # Generated with AI, reviewed and modified
        settings.REPORTS_DIR = tmp_path
        make_order(paid=True, quantity=3)
        make_order(paid=False, quantity=10)
        result = generate_sales_report.delay().get()
        assert result["products"] == 1
        assert Decimal(result["total"]) == Decimal("600")
        with open(tmp_path / result["file"], encoding="utf-8") as file:
            rows = list(csv.reader(file))
        assert rows[1][:2] == ["Кобзар", "3"]
        assert Decimal(rows[1][2]) == Decimal("600")

    def test_empty(self, settings, tmp_path) -> None:
        """Немає продажів."""
        # Generated with AI, reviewed and modified
        settings.REPORTS_DIR = tmp_path
        result = generate_sales_report.delay().get()
        assert result["products"] == 0
        assert result["total"] == "0"


@pytest.mark.django_db
class TestClearSessions:
    """Сесії."""

    def test_only_expired(self) -> None:
        """Лише старі."""
        # Generated with AI, reviewed and modified
        now = timezone.now()
        day = timedelta(days=1)
        Session.objects.create(
            session_key="old", session_data="", expire_date=now - day
        )
        Session.objects.create(
            session_key="new", session_data="", expire_date=now + day
        )
        assert clear_expired_sessions.delay().get() == 1
        assert list(Session.objects.values_list("session_key", flat=True)) == [
            "new"
        ]


@pytest.mark.django_db
class TestBeat:
    """Розклад."""

    def test_tasks_registered(self) -> None:
        """Задачі є."""
        # Generated with AI, reviewed and modified
        app.loader.import_default_modules()
        for entry in app.conf.beat_schedule.values():
            assert entry["task"] in app.tasks
