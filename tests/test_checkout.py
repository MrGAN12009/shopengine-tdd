from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import Store, quote


# ---------------------------------------------------------------------------
# D1. Price: finite decimal number with at most two decimal places.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "price",
    ["NaN", "Infinity", "-Infinity", "1.005", "10.999", "-0.001"],
)
def test_quote_rejects_non_finite_or_overprecise_price(price):
    with pytest.raises(ValueError):
        quote(price, 1)


@pytest.mark.parametrize("price", ["abc", None, object()])
def test_quote_rejects_non_numeric_price(price):
    with pytest.raises(ValueError):
        quote(price, 1)


# ---------------------------------------------------------------------------
# D2. Quantity: strictly positive integer, bool is not an integer.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("quantity", [0, -1, 2.5, Decimal("2.5"), "2", True, False])
def test_quote_rejects_invalid_quantity(quantity):
    with pytest.raises(ValueError):
        quote("100", quantity)


def test_quote_accepts_positive_integer_quantity():
    assert quote("100", 2) == Decimal("500.00")


# ---------------------------------------------------------------------------
# D3. Coupons: empty means no discount; unknown/expired raise ValueError;
#     SALE10 is valid through 2026-12-31 inclusive.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("coupon", ["BOGUS", "sale10", "SALE-10", " "])
def test_quote_rejects_unknown_coupon(coupon):
    with pytest.raises(ValueError):
        quote("100", 1, coupon)


def test_quote_rejects_expired_sale10():
    with pytest.raises(ValueError):
        quote("100", 1, "SALE10", today=date(2027, 1, 1))


def test_quote_accepts_sale10_on_last_valid_day():
    assert quote("1000", 1, "SALE10", today=date(2026, 12, 31)) == Decimal("1200.00")


def test_quote_empty_coupon_has_no_discount():
    assert quote("100", 2, "", today=date(2027, 5, 5)) == Decimal("500.00")


def test_quote_discount_rounds_half_up_to_kopecks():
    # 100.05 * 10% = 10.005 -> 10.01; net 90.04 + 300 shipping.
    assert quote("100.05", 1, "SALE10") == Decimal("390.04")


# ---------------------------------------------------------------------------
# D4. Shipping is 300 unless the sum *after discount* is >= 5000.
# ---------------------------------------------------------------------------
def test_shipping_free_at_exactly_5000():
    assert quote("5000", 1) == Decimal("5000.00")


def test_shipping_charged_when_discount_drops_net_below_threshold():
    # Subtotal 5000, discount 500, net 4500 < 5000 -> shipping 300.
    assert quote("5000", 1, "SALE10") == Decimal("4800.00")


def test_shipping_threshold_uses_net_sum_not_subtotal():
    # Subtotal 5100, discount 510, net 4590 -> shipping 300.
    assert quote("5100", 1, "SALE10") == Decimal("4890.00")


def test_shipping_charged_just_below_threshold():
    assert quote("4999.99", 1) == Decimal("5299.99")


def test_shipping_free_when_net_after_discount_is_exactly_5000():
    # 5555.56 - 10% = 5000.00 exactly -> free shipping.
    assert quote("5555.56", 1, "SALE10") == Decimal("5000.00")


def test_quote_zero_price_charges_only_shipping():
    assert quote("0", 1) == Decimal("300.00")


# ---------------------------------------------------------------------------
# Payment fixtures.
# ---------------------------------------------------------------------------
@pytest.fixture
def store():
    return Store(5)


@pytest.fixture
def gateway():
    return Mock()


# ---------------------------------------------------------------------------
# D5. A successfully paid order is idempotent: True, no charge, no stock change.
# ---------------------------------------------------------------------------
def test_repeat_payment_returns_true_without_recharging(store, gateway):
    total = Decimal("2300.00")
    assert store.pay("A", 2, total, gateway) is True
    assert store.pay("A", 2, total, gateway) is True
    gateway.charge.assert_called_once_with("A", total)
    assert store.stock == 3
    assert store.paid == {"A"}


# ---------------------------------------------------------------------------
# D6. Payment quantity: strictly positive integer, validated before any effect.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("quantity", [0, -1, 2.5, Decimal("2.5"), True, "2"])
def test_pay_rejects_invalid_quantity(store, gateway, quantity):
    with pytest.raises(ValueError):
        store.pay("A", quantity, Decimal("100.00"), gateway)
    gateway.charge.assert_not_called()
    assert store.stock == 5
    assert store.paid == set()


def test_pay_rejects_out_of_stock_without_charging(store, gateway):
    with pytest.raises(ValueError):
        store.pay("A", 6, Decimal("100.00"), gateway)
    gateway.charge.assert_not_called()
    assert store.stock == 5
    assert store.paid == set()


def test_successful_payment_deducts_stock_once(store, gateway):
    total = Decimal("2300.00")
    assert store.pay("A", 2, total, gateway) is True
    gateway.charge.assert_called_once_with("A", total)
    assert store.stock == 3
    assert store.paid == {"A"}


def test_pay_exactly_all_remaining_stock(store, gateway):
    # Boundary: quantity == stock is allowed; the next unit would not be.
    assert store.pay("A", 5, Decimal("500.00"), gateway) is True
    assert store.stock == 0
    assert store.paid == {"A"}

    with pytest.raises(ValueError):
        store.pay("B", 1, Decimal("100.00"), gateway)
    gateway.charge.assert_called_once_with("A", Decimal("500.00"))
    assert store.stock == 0
    assert store.paid == {"A"}


# ---------------------------------------------------------------------------
# D7. Payment total: positive finite number, validated before any effect.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "total",
    [
        Decimal("0"),
        Decimal("-0.01"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        "abc",
        None,
    ],
)
def test_pay_rejects_invalid_total(store, gateway, total):
    with pytest.raises(ValueError):
        store.pay("A", 1, total, gateway)
    gateway.charge.assert_not_called()
    assert store.stock == 5
    assert store.paid == set()


# ---------------------------------------------------------------------------
# D8. Gateway failure rolls back: stock and paid set stay unchanged.
# ---------------------------------------------------------------------------
def test_gateway_failure_leaves_store_unchanged(store, gateway):
    gateway.charge.side_effect = RuntimeError("gateway down")
    with pytest.raises(RuntimeError):
        store.pay("A", 2, Decimal("2300.00"), gateway)
    assert store.stock == 5
    assert store.paid == set()


def test_retry_after_gateway_failure_charges_once(store, gateway):
    gateway.charge.side_effect = [RuntimeError("boom"), None]
    with pytest.raises(RuntimeError):
        store.pay("A", 2, Decimal("2300.00"), gateway)
    assert store.pay("A", 2, Decimal("2300.00"), gateway) is True
    assert store.stock == 3
    assert store.paid == {"A"}
    assert gateway.charge.call_count == 2
