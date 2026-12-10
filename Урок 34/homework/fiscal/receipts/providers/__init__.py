from receipts.models import CashRegister

from .base import FiscalProvider
from .checkbox import CheckboxProvider
from .fake import FakeProvider

PROVIDERS = {
    CashRegister.Provider.FAKE: FakeProvider,
    CashRegister.Provider.CHECKBOX: CheckboxProvider,
}


def get_provider(register: CashRegister) -> FiscalProvider:
    """ПРРО каси."""
    return PROVIDERS[register.provider]()
