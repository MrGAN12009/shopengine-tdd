from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import quote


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
