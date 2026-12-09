from pathlib import Path

from customer import Customer
from product import Product


class Shop:
    """Магазин із товарами та покупцями."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.products: list[Product] = []
        self.customers: list[Customer] = []

    @classmethod
    def from_file(cls, name: str, path: str | Path) -> "Shop":
        """Створює магазин із початкового стану у txt-файлі."""
        shop = cls(name)
        section = ""
        with open(path, encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("["):
                    section = line
                elif section == "[PRODUCTS]":
                    shop.add_product(Product.from_line(line))
                elif section == "[CUSTOMERS]":
                    shop.add_customer(Customer.from_line(line))
                else:
                    raise ValueError(f"Рядок поза секцією: {line}")
        return shop

    def add_product(self, product: Product) -> None:
        """Додає товар до асортименту."""
        self.products.append(product)

    def add_customer(self, customer: Customer) -> None:
        """Реєструє покупця."""
        self.customers.append(customer)

    def find_product(self, name: str) -> Product | None:
        """Шукає товар за назвою."""
        for product in self.products:
            if product.name == name:
                return product
        return None

    def products_by_category(self, category: str) -> list[Product]:
        """Товари вказаної категорії."""
        return [product for product in self.products
                if product.category == category]

    def __str__(self) -> str:
        return (f"Магазин «{self.name}»: товарів {len(self.products)}, "
                f"покупців {len(self.customers)}")

    def __repr__(self) -> str:
        return (f"Shop(name={self.name!r}, products={self.products!r}, "
                f"customers={self.customers!r})")
