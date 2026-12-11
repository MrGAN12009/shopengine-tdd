from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date

CENT = Decimal("0.01")
SALE10_RATE = Decimal("0.10")
SALE10_LAST_DAY = date(2026, 12, 31)   # inclusive
SHIPPING_FEE = Decimal("300.00")
FREE_SHIPPING_FROM = Decimal("5000")


def money(value):
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _finite_decimal(value, name):
    """Convert to a finite Decimal or raise ValueError (bool, NaN, Infinity and junk are rejected)."""
    if isinstance(value, bool):
        raise ValueError(f"invalid {name}")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid {name}") from None
    if not number.is_finite():
        raise ValueError(f"invalid {name}")
    return number


def _positive_int(value, name):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _discount_rate(coupon, today):
    if coupon is None or coupon == "":
        return Decimal("0")
    if coupon != "SALE10":
        raise ValueError("unknown coupon")
    if today > SALE10_LAST_DAY:
        raise ValueError("expired coupon")
    return SALE10_RATE


def quote(price, quantity, coupon="", today=date(2026, 12, 1)):
    price = _finite_decimal(price, "price")
    if price < 0:
        raise ValueError("negative price")
    try:
        if price != price.quantize(CENT):
            raise ValueError("price has more than two decimal places")
    except InvalidOperation:
        raise ValueError("invalid price") from None
    quantity = _positive_int(quantity, "quantity")
    rate = _discount_rate(coupon, today)
    subtotal = money(price * quantity)
    discount = money(subtotal * rate)
    net = subtotal - discount
    shipping = Decimal("0.00") if net >= FREE_SHIPPING_FROM else SHIPPING_FEE
    return money(net + shipping)


class Store:
    def __init__(self, stock):
        self.stock = stock
        self.paid = set()

    def pay(self, order_id, quantity, total, gateway):
        if order_id in self.paid:
            return True                      # idempotent: no second charge, no second stock change
        quantity = _positive_int(quantity, "quantity")
        amount = _finite_decimal(total, "total")
        if amount <= 0:
            raise ValueError("total must be positive")
        if quantity > self.stock:
            raise ValueError("out of stock")
        gateway.charge(order_id, total)      # if the gateway raises, nothing below runs
        self.stock -= quantity
        self.paid.add(order_id)
        return True


if __name__ == "__main__":
    print("Checkout demo:", quote("1000", 2))
