from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest

from checkout import Store, quote


@pytest.mark.parametrize("price", ["-0.01", "0.001", "1.230", "NaN", "Infinity", "-Infinity", "invalid"])
def test_rejects_invalid_price(price):
    with pytest.raises(ValueError):
        quote(price, 1)


@pytest.mark.parametrize("quantity", [0, -1, 1.5, True, False, "2", Decimal("2")])
def test_quote_requires_positive_integer_quantity(quantity):
    with pytest.raises(ValueError):
        quote("5.00", quantity)


def test_zero_price_and_positive_quantity_are_valid():
    assert quote("0.00", 1) == Decimal("300.00")


def test_large_finite_price_keeps_cents():
    price = "123456789012345678901234567890.12"
    assert quote(price, 2) == Decimal("246913578024691357802469135780.24")


@pytest.mark.parametrize("coupon,today", [
    ("UNKNOWN", date(2026, 12, 31)),
    ("SALE10", date(2027, 1, 1)),
])
def test_rejects_unknown_or_expired_coupon(coupon, today):
    with pytest.raises(ValueError):
        quote("1000.00", 1, coupon, today)


def test_default_quote_date_is_current():
    with patch("checkout.date", wraps=date) as calendar:
        calendar.today.return_value = date(2027, 1, 1)
        with pytest.raises(ValueError):
            quote("1000.00", 1, "SALE10")


def test_last_coupon_day_and_half_up_discount():
    assert quote("1.05", 1, "SALE10", date(2026, 12, 31)) == Decimal("300.94")


@pytest.mark.parametrize("price,coupon,expected", [
    ("4999.99", "", "5299.99"),
    ("5000.00", "", "5000.00"),
    ("5000.01", "", "5000.01"),
    ("5555.55", "SALE10", "5299.99"),
    ("5555.56", "SALE10", "5000.00"),
    ("5555.57", "SALE10", "5000.01"),
])
def test_shipping_uses_amount_after_discount(price, coupon, expected):
    assert quote(price, 1, coupon, date(2026, 12, 1)) == Decimal(expected)


def test_historical_order_0731_includes_shipping():
    assert quote("5000", 1, "SALE10", date(2026, 12, 1)) == Decimal("4800.00")


@pytest.fixture
def payment():
    return Store(2), Mock()


@pytest.mark.parametrize("quantity", [0, -1, 1.5, True, False, "1", Decimal("1"), 3])
def test_invalid_payment_quantity_preserves_state(payment, quantity):
    store, gateway = payment
    with pytest.raises(ValueError):
        store.pay("A", quantity, Decimal("10.00"), gateway)
    assert store.stock == 2
    assert store.paid == set()
    gateway.charge.assert_not_called()


@pytest.mark.parametrize("total", ["0", "-0.01", "NaN", "Infinity", "-Infinity", "invalid", True])
def test_invalid_payment_total_preserves_state(payment, total):
    store, gateway = payment
    with pytest.raises(ValueError):
        store.pay("A", 1, total, gateway)
    assert store.stock == 2
    assert store.paid == set()
    gateway.charge.assert_not_called()


def test_paid_order_is_idempotent_when_stock_is_empty(payment):
    store, gateway = payment
    total = Decimal("10.00")
    assert store.pay("A", 2, total, gateway) is True
    assert store.pay("A", 2, total, gateway) is True
    assert store.stock == 0
    assert store.paid == {"A"}
    gateway.charge.assert_called_once_with("A", total)


def test_gateway_error_preserves_stock_and_allows_retry(payment):
    store, gateway = payment
    total = Decimal("10.00")
    gateway.charge.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        store.pay("A", 2, total, gateway)
    assert store.stock == 2
    assert store.paid == set()

    gateway.charge.side_effect = None
    assert store.pay("A", 2, total, gateway) is True
    assert store.stock == 0
    assert store.paid == {"A"}
    assert gateway.charge.call_count == 2
