from receipts.models import CashOperation, Receipt, Shift

from .base import FiscalProvider, FiscalResult


class FakeProvider(FiscalProvider):
    """Навчальний ПРРО."""

    def open_shift(self, shift: Shift) -> None:
        """Без звернення."""

    def close_shift(self, shift: Shift) -> None:
        """Без звернення."""

    def move_cash(self, operation: CashOperation) -> None:
        """Без звернення."""

    def send_receipt(self, receipt: Receipt) -> FiscalResult:
        """Навчальний номер."""
        return FiscalResult(number=f"TEST-{receipt.pk:06}")
