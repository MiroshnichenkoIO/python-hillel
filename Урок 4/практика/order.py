from product import Product


class Order:
    """Замовлення зі списком товарів."""

    def __init__(self) -> None:
        self.products: list[Product] = []
        self.total = 0.0

    def add_product(self, product: Product) -> None:
        """Додає товар і списує одну одиницю зі складу."""
        if product.quantity < 1:
            raise ValueError(f"Товару «{product.name}» немає на складі")
        product.change_quantity(product.quantity - 1)
        self.products.append(product)
        self.calculate_total()

    def calculate_total(self) -> float:
        """Сума замовлення."""
        self.total = sum(product.price for product in self.products)
        return self.total

    def __str__(self) -> str:
        return (f"Замовлення на {len(self.products)} товар, "
                f"сума: {self.total:.2f} грн")

    def __repr__(self) -> str:
        return f"Order(products={self.products!r}, total={self.total!r})"