from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase

from .models import Category, Product
from .views import flush_redis_stock_to_db, handle_realtime_stock_event


class StockTasksTest(TestCase):
    """Stock tasks"""

    def setUp(self) -> None:
        category = Category.objects.create(name='Phones', slug='phones')
        self.phone = Product.objects.create(
            category=category, name='Phone', slug='phone', sku='P-1', price=Decimal('100.00'), stock=10,
        )
        self.case = Product.objects.create(
            category=category, name='Case', slug='case', sku='C-1', price=Decimal('5.00'), stock=3,
        )

    @patch('catalog.views.get_redis_connection')
    def test_event_writes_to_redis(self, get_conn: MagicMock) -> None:
        conn = get_conn.return_value
        handle_realtime_stock_event(self.phone.id, 7)
        conn.set.assert_called_once_with(f'product_stock: {self.phone.id}', 7)
        conn.hset.assert_called_once_with('pending_stock_updates', self.phone.id, 7)

    @patch('catalog.views.get_redis_connection')
    def test_flush_updates_stock(self, get_conn: MagicMock) -> None:
        pipe = get_conn.return_value.pipeline.return_value
        pipe.execute.return_value = [
            {str(self.phone.id).encode(): b'7', str(self.case.id).encode(): b'0', b'999': b'5'}, 1,
        ]
        self.assertEqual(flush_redis_stock_to_db(), 2)
        self.phone.refresh_from_db()
        self.case.refresh_from_db()
        self.assertEqual((self.phone.stock, self.case.stock), (7, 0))
        pipe.hgetall.assert_called_once_with('pending_stock_updates')
        pipe.delete.assert_called_once_with('pending_stock_updates')

    @patch('catalog.views.get_redis_connection')
    def test_flush_without_updates(self, get_conn: MagicMock) -> None:
        get_conn.return_value.pipeline.return_value.execute.return_value = [{}, 0]
        self.assertIsNone(flush_redis_stock_to_db())
        self.phone.refresh_from_db()
        self.assertEqual(self.phone.stock, 10)

    def test_tasks_registered(self) -> None:
        from ecommerce_shop.celery import app
        app.loader.import_default_modules()
        self.assertIn('catalog.views.flush_redis_stock_to_db', app.tasks)
        self.assertIn('catalog.views.handle_realtime_stock_event', app.tasks)
