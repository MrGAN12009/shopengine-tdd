"""Compute order totals using decimal prices and discounts."""

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

__all__ = ["money", "quote"]

_DecimalInput = Decimal | str | int | float

_CENT = Decimal("0.01")
_ZERO = Decimal("0.00")
_SHIPPING_FEE = Decimal("300.00")
_FREE_SHIPPING_THRESHOLD = Decimal("5000.00")
_SALE_CODE = "SALE10"
_SALE_RATE = Decimal("0.10")
_SALE_LAST_DAY = date(2026, 12, 31)
_DEFAULT_QUOTE_DATE = date(2026, 12, 1)


def money(value: _DecimalInput) -> Decimal:
    """Round a monetary value to kopecks using ROUND_HALF_UP."""
    amount = Decimal(str(value))
    with localcontext() as context:
        # Allow two fractional digits and a carry into a new integer digit.
        if not amount.is_zero():
            context.prec = max(context.prec, amount.adjusted() + 4)
        return amount.quantize(_CENT, rounding=ROUND_HALF_UP)


def _finite_decimal(value: _DecimalInput, name: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError(f"{name} must be a number") from error
    if not amount.is_finite():
        raise ValueError(f"{name} must be finite")
    return amount


def _validate_quantity(quantity: int) -> None:
    if (
        isinstance(quantity, bool)
        or not isinstance(quantity, int)
        or quantity <= 0
    ):
        raise ValueError("quantity must be a positive integer")


def quote(
    price: _DecimalInput,
    quantity: int,
    coupon: str = "",
    today: date = _DEFAULT_QUOTE_DATE,
) -> Decimal:
    """Return the order total including any discount and shipping fee."""
    unit_price = _finite_decimal(price, "price")
    if unit_price < 0:
        raise ValueError("price must be nonnegative")
    if unit_price.as_tuple().exponent < -2:
        raise ValueError("price must have at most two decimal places")
    _validate_quantity(quantity)
    if coupon not in ("", _SALE_CODE):
        raise ValueError("unknown coupon")
    if coupon == _SALE_CODE and today > _SALE_LAST_DAY:
        raise ValueError("expired coupon")
    if unit_price.is_zero():
        # A zero's exponent does not describe the magnitude of the subtotal.
        unit_price = _ZERO.copy_sign(unit_price)

    with localcontext() as context:
        # Keep the product exact, including two extra places for the rate.
        product_magnitude = (
            unit_price.adjusted() + Decimal(quantity).adjusted()
        )
        context.prec = max(context.prec, 7, product_magnitude + 6)
        subtotal = money(unit_price * quantity)
        # Rounding the discount separately preserves half-kopek ties.
        discount = (
            money(subtotal * _SALE_RATE) if coupon == _SALE_CODE else _ZERO
        )
        net = subtotal - discount
        shipping = _ZERO if net >= _FREE_SHIPPING_THRESHOLD else _SHIPPING_FEE
        return money(net + shipping)
