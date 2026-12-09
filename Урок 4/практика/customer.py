from order import Order


class Customer:
    """Покупець."""

    def __init__(self, name: str, email: str) -> None:
        self.name = name
        self.email = email
        self.orders: list[Order] = []

    @classmethod
    def from_line(cls, line: str) -> "Customer":
        """Створює покупця із рядка «ім'я;email»."""
        name, email = line.split(";")
        return cls(name.strip(), email.strip())

    def add_order(self, order: Order) -> None:
        """Додає замовлення покупцю."""
        self.orders.append(order)

    def total_spent(self) -> float:
        """Сума всіх замовлень покупця."""
        return sum(order.total for order in self.orders)

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>, замовлень: {len(self.orders)}"

    def __repr__(self) -> str:
        return (f"Customer(name={self.name!r}, email={self.email!r}, "
                f"orders={self.orders!r})")
