class Product:
    """Товар."""

    def __init__(self, name: str, category: str, price: float,
                 quantity: int) -> None:
        self.name = name
        self.category = category
        self.change_price(price)
        self.change_quantity(quantity)

    @classmethod
    def from_line(cls, line: str) -> "Product":
        """Створює товар із рядка «назва;категорія;ціна;кількість»."""
        name, category, price, quantity = line.split(";")
        return cls(name.strip(), category.strip(),
                   float(price), int(quantity))

    def change_price(self, new_price: float) -> None:
        """Змінює ціну товару."""
        if new_price < 0:
            raise ValueError("Ціна не може бути < 0")
        self.price = new_price

    def change_quantity(self, new_quantity: int) -> None:
        """Змінює кількість товару на складі."""
        if new_quantity < 0:
            raise ValueError("Кількість не може бути <0")
        self.quantity = new_quantity

    def __str__(self) -> str:
        return (f"{self.name} ({self.category}) — {self.price:.2f} грн, "
                f"на складі: {self.quantity}")

    def __repr__(self) -> str:
        return (f"Product(name={self.name!r}, category={self.category!r}, "
                f"price={self.price!r}, quantity={self.quantity!r})")
