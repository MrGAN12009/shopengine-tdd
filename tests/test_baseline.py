from datetime import date
from decimal import Decimal
from checkout import quote, Store
from unittest.mock import Mock

def test_regular_order():
    assert quote("1000", 2) == Decimal("2300.00")

def test_coupon():
    assert quote("1000", 2, "SALE10", date(2026, 12, 31)) == Decimal("2100.00")

def test_payment():
    store = Store(5); gateway = Mock()
    assert store.pay("A", 2, Decimal("2300"), gateway)
    assert store.stock == 3
    gateway.charge.assert_called_once()
