from datetime import date
from decimal import Decimal, MAX_EMAX, localcontext

import pytest

from checkout import money, quote


def test_quote_accepts_zero_price() -> None:
    assert quote("0.00", 1) == Decimal("300.00")


def test_quote_accepts_zero_at_decimal_exponent_limit() -> None:
    assert quote(Decimal(f"0E+{MAX_EMAX}"), 1) == Decimal("300.00")


@pytest.mark.parametrize(
    "price",
    [
        pytest.param("-0.01", id="negative"),
        pytest.param("1.001", id="three-decimal-places"),
        pytest.param("1.230", id="third-place-is-zero"),
        pytest.param("invalid", id="nonnumeric"),
        pytest.param("NaN", id="nan"),
        pytest.param("Infinity", id="positive-infinity"),
        pytest.param("-Infinity", id="negative-infinity"),
    ],
)
def test_quote_rejects_invalid_price(price: str) -> None:
    with pytest.raises(ValueError):
        quote(price, 1)


@pytest.mark.parametrize(
    "quantity",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
        pytest.param(1.5, id="fractional"),
        pytest.param(2.0, id="integral-float"),
        pytest.param(True, id="bool"),
    ],
)
def test_quote_rejects_invalid_quantity(quantity: int | float) -> None:
    with pytest.raises(ValueError):
        quote("1.00", quantity)


def test_money_rounds_half_a_kopeck_up() -> None:
    assert money("1.005") == Decimal("1.01")


@pytest.mark.parametrize(
    "negative",
    [pytest.param(False, id="positive"), pytest.param(True, id="negative")],
)
def test_money_preserves_signed_zero_at_decimal_exponent_limit(
    negative: bool,
) -> None:
    sign = "-" if negative else ""
    expected = Decimal(f"{sign}0.00")
    actual = money(Decimal(f"{sign}0E+{MAX_EMAX}"))
    assert actual.as_tuple() == expected.as_tuple()


def test_money_preserves_carry_with_low_decimal_precision() -> None:
    with localcontext() as context:
        context.prec = 3
        assert money("9.995") == Decimal("10.00")


def test_quote_preserves_kopecks_on_large_amount() -> None:
    total = quote(
        "100000000000000000000000000.05", 2, "SALE10", date(2026, 12, 31)
    )
    assert total == Decimal("180000000000000000000000000.09")


def test_quote_does_not_lose_kopecks_with_low_decimal_precision() -> None:
    with localcontext() as context:
        context.prec = 5
        assert quote("4999.99", 1) == Decimal("5299.99")


def test_quote_rounds_discount_before_subtracting_it() -> None:
    assert quote("0.05", 1, "SALE10", date(2026, 12, 31)) == Decimal("300.04")


def test_quote_accepts_empty_coupon_after_sale_expires() -> None:
    assert quote("100.00", 1, "", date(2027, 1, 1)) == Decimal("400.00")


def test_quote_rejects_unknown_coupon() -> None:
    with pytest.raises(ValueError):
        quote("100.00", 1, "OTHER", date(2026, 12, 31))


def test_quote_accepts_sale_on_last_valid_day() -> None:
    total = quote("100.00", 1, "SALE10", date(2026, 12, 31))
    assert total == Decimal("390.00")


def test_quote_rejects_sale_after_expiration() -> None:
    with pytest.raises(ValueError):
        quote("100.00", 1, "SALE10", date(2027, 1, 1))


@pytest.mark.parametrize(
    ("price", "expected"),
    [
        pytest.param("4999.99", "5299.99", id="below"),
        pytest.param("5000.00", "5000.00", id="at"),
        pytest.param("5000.01", "5000.01", id="above"),
    ],
)
def test_quote_shipping_threshold(price: str, expected: str) -> None:
    assert quote(price, 1) == Decimal(expected)


@pytest.mark.parametrize(
    ("price", "expected"),
    [
        pytest.param(
            "5500.00", "5250.00", id="discount-drops-below-threshold"
        ),
        pytest.param("5555.56", "5000.00", id="net-at-threshold"),
        pytest.param("5555.57", "5000.01", id="net-above-threshold"),
        pytest.param("5000.00", "4800.00", id="ORD-0731"),
    ],
)
def test_quote_shipping_uses_discounted_subtotal(
    price: str, expected: str
) -> None:
    assert quote(price, 1, "SALE10", date(2026, 12, 1)) == Decimal(expected)


@pytest.mark.parametrize(
    ("price", "expected"),
    [
        pytest.param(Decimal("2777.77"), "5299.99", id="net-one-kopeck-below"),
        pytest.param(Decimal("2777.78"), "5000.00", id="net-at-threshold"),
        pytest.param(Decimal("2777.79"), "5000.02", id="net-above-threshold"),
    ],
)
def test_quote_shipping_threshold_for_two_discounted_units(
    price: Decimal, expected: str
) -> None:
    total = quote(price, 2, "SALE10", date(2026, 12, 31))
    assert total == Decimal(expected)
