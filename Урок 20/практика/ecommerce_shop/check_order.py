from django.contrib.auth import get_user_model
from catalog.models import Category, Product
from orders.models import Order, OrderItem, Customer

User = get_user_model()

test_user, created = User.objects.get_or_create(
    username="testbuyer",
    defaults={"email": "buyer@example.com", "first_name": "Іван", "last_name": "Франко"}
)
print(f"[Signal Test] Профіль покупця створено автоматично: {hasattr(test_user, 'customer_profile')}")

product = Product.objects.first()
if product:
    initial_stock = product.stock
    print(f"Товар: {product.name} | Початковий склад: {initial_stock} шт. | Ціна: {product.price} грн")
    order = Order.objects.create(
        customer=test_user.customer_profile,
        first_name="Іван",
        last_name="Франко",
        email="buyer@example.com",
        phone="+380971112233",
        address="вул. Шевченка, 1",
        city="Львів"
    )

    buy_quantity = 2
    order_item = OrderItem.objects.create(
        order=order,
        product=product,
        price=product.price,
        quantity=buy_quantity
    )

    product.refresh_from_db()
    print(f"[Signal Test] Новий залишок на складі: {product.stock} шт. (очікувалося: {initial_stock - buy_quantity})")
    print(f"Загальна вартість замовлення №{order.id}: {order.get_global_cost()} грн")
else:
    print("Спочатку додайте хоча б один товар через адмін-панель!")
