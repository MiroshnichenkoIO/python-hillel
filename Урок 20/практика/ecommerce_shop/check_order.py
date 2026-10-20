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
    # --- далі дописано мною ---
    item = OrderItem.objects.create(order=order, product=product, price=product.price, quantity=2)
    product.refresh_from_db()
    print(f"[Signal Test] Склад після замовлення 2 шт.: {product.stock} (було {initial_stock}) -> {'OK' if product.stock == initial_stock - 2 else 'ПОМИЛКА'}")
    print(f"Вартість позиції: {item.get_cost()} грн | Сума замовлення: {order.get_global_cost()} грн")
    print(f"Замовлень у профілі покупця: {test_user.customer_profile.customer.count()}")
