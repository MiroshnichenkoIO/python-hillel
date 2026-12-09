from pathlib import Path

from order import Order
from shop import Shop

DATA_FILE = Path(__file__).parent / "shop_data.txt"


def main() -> None:
    """Демонстрація роботи магазину."""
    shop = Shop.from_file("Ковбаска", DATA_FILE)
    print(shop)

    print("\nТовари:")
    for product in shop.products:
        print(" ", product)

    print("\nПокупці:")
    for customer in shop.customers:
        print(" ", customer)

    customer = shop.customers[0]
    order = Order()
    for name in ("Молоко", "Хліб", "Кава"):
        product = shop.find_product(name)
        if product is not None:
            order.add_product(product)
    customer.add_order(order)

    print("\nПісля замовлення:")
    print(" ", order)
    print(" ", customer, "- витрачено", f"{customer.total_spent():.2f} грн")
    for product in order.products:
        print(" ", product)

    print("\nМолочні товари:")
    for product in shop.products_by_category("Молочне"):
        print(" ", product)


if __name__ == "__main__":
    main()
