from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Permission
from django.utils import timezone

from sales.models import Sale
from shop.tests.factories import UserFactory

from .test_sales import refund, sell

URL = "/sales/report/"


@pytest.fixture
def manager(client, db):
    """Менеджер."""
    user = UserFactory()
    user.user_permissions.add(Permission.objects.get(codename="view_sale"))
    client.force_login(user)
    return client


def test_report(manager, senior, make_data) -> None:
    """Каса, сайт і повернення."""
    sale = sell(senior, make_data(3))
    refund(senior, sale, "1")
    online = sell(senior, make_data(1))
    Sale.objects.filter(pk=online["id"]).update(channel="online")

    context = manager.get(URL).context
    assert context["days"] == [
        {
            "day": timezone.localdate(),
            "pos": Decimal("200"),
            "online": Decimal("100"),
            "total": Decimal("300"),
        }
    ]
    assert context["totals"]["total"] == 300
    assert context["products"][0]["sold"] == 3


def test_period(manager, senior, make_data) -> None:
    """Інший період."""
    sell(senior, make_data())
    Sale.objects.update(created_at=timezone.now() - timedelta(days=30))
    assert manager.get(URL).context["days"] == []
    day = str(timezone.localdate() - timedelta(days=30))
    context = manager.get(URL, {"start": day, "end": day}).context
    assert len(context["days"]) == 1


def test_bad_period(manager) -> None:
    """Погані дати."""
    query = {"start": "2026-12-10", "end": "2026-12-01"}
    response = manager.get(URL, query)
    assert response.status_code == 200
    assert "Початок пізніше за кінець" in response.content.decode()


def test_access(client, db) -> None:
    """Лише менеджер."""
    assert client.get(URL).status_code == 302
    client.force_login(UserFactory())
    assert client.get(URL).status_code == 403
