"""Демонстрація різниці між модулем і пакетом."""

import greetings
from shop import Cart, Product
from shop.payments.card import pay


def main() -> None:
    """Показує імпорт модуля, пакета та підпакета."""
    print(greetings.hello("Ігор"), "| версія модуля:", greetings.VERSION)
    print("файл модуля:", greetings.__file__)
    print("ім'я модуля:", greetings.__name__)

    cart = Cart()
    cart.add(Product("Клавіатура", 899.0))
    cart.add(Product("Мишка", 349.5))
    for item in cart.items:
        print(" -", item)
    print("разом:", cart.total())

    import shop

    print("шлях пакета:", shop.__path__)
    print(pay(cart.items[0]))


if __name__ == "__main__":
    main()
