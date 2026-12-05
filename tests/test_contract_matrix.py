"""Contract tests for the ShopEngine checkout challenge.

This file encodes the business contract from README.md.  At this stage the
implementation in checkout.py is intentionally NOT changed: every failing test
below is a recorded RED hypothesis, not a broken test.

Expected amounts are calculated by hand (price * quantity, coupon, shipping,
ROUND_HALF_UP to kopecks), never by calling quote() as its own oracle.
"""

from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import Store, quote


# ---------------------------------------------------------------------------
# Cart: price * quantity, valid values, boundaries
# ---------------------------------------------------------------------------

def test_cart_regular_order():
    # 1000.00 * 2 = 2000.00; 2000 < 5000 -> +300 = 2300.00
    assert quote("1000", 2) == Decimal("2300.00")


def test_cart_zero_price_is_allowed():
    # 0.00 * 1 = 0.00; only shipping -> 300.00
    assert quote("0", 1) == Decimal("300.00")


def test_cart_two_decimal_price():
    # 25.50 * 3 = 76.50; +300 = 376.50
    assert quote("25.50", 3) == Decimal("376.50")


def test_cart_quantity_is_strictly_positive_integer():
    # 1 is the smallest valid quantity.
    assert quote("1000", 1) == Decimal("1300.00")


@pytest.mark.parametrize("bad_quantity", [0, -1, 1.5, True, False, "2", None])
def test_cart_rejects_invalid_quantity(bad_quantity):
    # Contract: quantity is a strictly positive integer; bool is not an integer.
    with pytest.raises(ValueError):
        quote("1000", bad_quantity)


@pytest.mark.parametrize(
    "bad_price",
    ["-0.01", "NaN", "Infinity", "-Infinity", "10.001", "abc"],
)
def test_cart_rejects_invalid_price(bad_price):
    # Contract: price is finite, non-negative and has at most two decimals.
    with pytest.raises(ValueError):
        quote(bad_price, 1)


# ---------------------------------------------------------------------------
# Discounts: SALE10, validity window, unknown codes, rounding
# ---------------------------------------------------------------------------

def test_discount_empty_coupon_means_no_discount():
    # 2000.00 keeps its value; +300 = 2300.00
    assert quote("1000", 2, "") == Decimal("2300.00")


def test_discount_sale10_applies_ten_percent():
    # 2000.00 - 10% (200.00) = 1800.00; +300 = 2100.00
    assert quote("1000", 2, "SALE10") == Decimal("2100.00")


def test_discount_sale10_valid_through_2026_12_31():
    # Last valid day is inclusive.
    assert quote("1000", 2, "SALE10", today=date(2026, 12, 31)) == Decimal("2100.00")


def test_discount_sale10_valid_before_deadline():
    assert quote("1000", 2, "SALE10", today=date(2026, 12, 1)) == Decimal("2100.00")


@pytest.mark.parametrize(
    "bad_coupon,today",
    [
        ("SALE20", date(2026, 12, 1)),      # unknown code
        ("sale10", date(2026, 12, 1)),      # codes are case-sensitive
        ("SALE10", date(2027, 1, 1)),       # expired
        ("SALE10", date(2027, 12, 31)),     # expired
    ],
)
def test_discount_rejects_unknown_or_expired_coupon(bad_coupon, today):
    with pytest.raises(ValueError):
        quote("1000", 2, bad_coupon, today=today)


def test_discount_rounds_half_up_to_kopecks():
    # 333.35 * 10% = 33.335 -> ROUND_HALF_UP -> 33.34
    # net = 333.35 - 33.34 = 300.01; +300 = 600.01
    assert quote("333.35", 1, "SALE10") == Decimal("600.01")


def test_discount_rounds_small_half_kopeck_up():
    # 0.05 * 10% = 0.005 -> ROUND_HALF_UP -> 0.01
    # net = 0.05 - 0.01 = 0.04; +300 = 300.04
    assert quote("0.05", 1, "SALE10") == Decimal("300.04")


def test_discount_on_zero_subtotal_stays_zero():
    # 0.00 * 5 = 0.00; discount 0.00; only shipping -> 300.00
    assert quote("0", 5, "SALE10") == Decimal("300.00")


# ---------------------------------------------------------------------------
# Shipping: 300 rubles, free when amount AFTER discount >= 5000
# ---------------------------------------------------------------------------

def test_shipping_is_free_at_exactly_5000_subtotal():
    # Threshold is inclusive: 5000 >= 5000 -> no shipping.
    assert quote("5000", 1) == Decimal("5000.00")


def test_shipping_is_charged_below_5000_subtotal():
    assert quote("4999.99", 1) == Decimal("5299.99")


def test_shipping_is_free_when_net_after_discount_equals_5000():
    # 5555.56 * 10% = 555.556 -> 555.56; net = 5000.00 -> free.
    assert quote("5555.56", 1, "SALE10") == Decimal("5000.00")


def test_shipping_is_charged_when_net_after_discount_is_4999_99():
    # 5555.55 * 10% = 555.555 -> 555.56; net = 4999.99 < 5000 -> +300.
    assert quote("5555.55", 1, "SALE10") == Decimal("5299.99")


def test_shipping_uses_net_not_gross_subtotal():
    # Gross 5001.00 > 5000, but net = 5001.00 - 500.10 = 4500.90 < 5000.
    # Therefore shipping must be added: 4500.90 + 300 = 4800.90.
    assert quote("5001", 1, "SALE10") == Decimal("4800.90")


# ---------------------------------------------------------------------------
# Payment: validation, stock, idempotency, gateway failures
# ---------------------------------------------------------------------------

@pytest.fixture
def gateway():
    return Mock()


@pytest.fixture
def store():
    return Store(5)


def test_payment_success(store, gateway):
    assert store.pay("A", 2, Decimal("2300.00"), gateway) is True
    assert store.stock == 3
    assert store.paid == {"A"}
    gateway.charge.assert_called_once_with("A", Decimal("2300.00"))


def test_payment_allows_using_exactly_all_stock(store, gateway):
    assert store.pay("A", 5, Decimal("2300.00"), gateway) is True
    assert store.stock == 0
    assert store.paid == {"A"}


def test_payment_rejects_insufficient_stock_without_side_effects(store, gateway):
    with pytest.raises(ValueError):
        store.pay("A", 6, Decimal("2300.00"), gateway)
    assert store.stock == 5
    assert store.paid == set()
    gateway.charge.assert_not_called()


@pytest.mark.parametrize("bad_quantity", [0, -1, 1.5, True, False, "2", None])
def test_payment_rejects_invalid_quantity_without_side_effects(
    store, gateway, bad_quantity
):
    with pytest.raises(ValueError):
        store.pay("A", bad_quantity, Decimal("100.00"), gateway)
    assert store.stock == 5
    assert store.paid == set()
    gateway.charge.assert_not_called()


@pytest.mark.parametrize(
    "bad_total",
    [
        Decimal("0"),
        Decimal("-0.01"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_payment_rejects_invalid_total_without_side_effects(
    store, gateway, bad_total
):
    # Contract: total must be positive and finite.
    with pytest.raises(ValueError):
        store.pay("A", 1, bad_total, gateway)
    assert store.stock == 5
    assert store.paid == set()
    gateway.charge.assert_not_called()


def test_payment_repeat_is_idempotent(store, gateway):
    assert store.pay("A", 2, Decimal("2300.00"), gateway) is True
    # Second call for the same order_id: True, no stock change, no new charge.
    assert store.pay("A", 1, Decimal("100.00"), gateway) is True
    assert store.stock == 3
    assert store.paid == {"A"}
    gateway.charge.assert_called_once_with("A", Decimal("2300.00"))


def test_payment_repeat_works_even_when_stock_is_depleted(store, gateway):
    assert store.pay("A", 5, Decimal("2300.00"), gateway) is True
    assert store.pay("A", 1, Decimal("100.00"), gateway) is True
    assert store.stock == 0
    assert store.paid == {"A"}
    gateway.charge.assert_called_once()


def test_payment_gateway_failure_keeps_state_unchanged(store, gateway):
    gateway.charge.side_effect = RuntimeError("gateway down")
    with pytest.raises(RuntimeError):
        store.pay("A", 2, Decimal("2300.00"), gateway)
    assert store.stock == 5
    assert store.paid == set()
    gateway.charge.assert_called_once()


def test_payment_retry_after_gateway_failure_charges_once(store, gateway):
    gateway.charge.side_effect = [RuntimeError("gateway down"), None]
    with pytest.raises(RuntimeError):
        store.pay("A", 2, Decimal("2300.00"), gateway)
    assert store.stock == 5
    assert store.paid == set()

    assert store.pay("A", 2, Decimal("2300.00"), gateway) is True
    assert store.stock == 3
    assert store.paid == {"A"}
    assert gateway.charge.call_count == 2
