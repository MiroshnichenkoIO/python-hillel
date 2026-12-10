from abc import ABC, abstractmethod
from dataclasses import dataclass

from receipts.models import Receipt, Shift


class ProviderUnavailable(Exception):
    """ПРРО не відповідає."""


class ProviderRejected(Exception):
    """ПРРО відмовив."""


@dataclass
class FiscalResult:
    """Відповідь ПРРО."""

    number: str
    url: str = ""


class FiscalProvider(ABC):
    """Будь-який ПРРО."""

    @abstractmethod
    def open_shift(self, shift: Shift) -> None:
        """Відкрити зміну."""

    @abstractmethod
    def close_shift(self, shift: Shift) -> None:
        """Закрити зміну."""

    @abstractmethod
    def send_receipt(self, receipt: Receipt) -> FiscalResult:
        """Зареєструвати чек."""
