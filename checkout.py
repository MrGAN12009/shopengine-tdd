from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import date
import threading

CENT = Decimal("0.01")
SALE10_RATE = Decimal("0.10")
SALE10_LAST_DAY = date(2026, 12, 31)
FREE_SHIPPING_FROM = Decimal("5000")
SHIPPING_FEE = Decimal("300.00")


def money(value):
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _decimal(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid {field}") from None
    if not number.is_finite():
        raise ValueError(f"invalid {field}")
    return number


def _price(value):
    price = _decimal(value, "price")
    if price < 0:
        raise ValueError("negative price")
    try:
        overprecise = price != price.quantize(CENT)
    except InvalidOperation:
        raise ValueError("invalid price") from None
    if overprecise:
        raise ValueError("price must have at most two decimals")
    return price


def _quantity(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError("quantity must be a positive integer")
    return value


def _discount(subtotal, coupon, today):
    if coupon == "":
        return Decimal("0.00")
    if coupon != "SALE10":
        raise ValueError("unknown coupon")
    if today > SALE10_LAST_DAY:
        raise ValueError("coupon expired")
    return money(subtotal * SALE10_RATE)


def quote(price, quantity, coupon="", today=date(2026,12,1)):
    price = _price(price)
    quantity = _quantity(quantity)
    subtotal = money(price * quantity)
    discount = _discount(subtotal, coupon, today)
    net = subtotal - discount
    shipping = Decimal("0.00") if net >= FREE_SHIPPING_FROM else SHIPPING_FEE
    return money(net + shipping)


class Store:
    def __init__(self, stock):
        self.stock = stock
        self.paid = set()
        self._lock = threading.Lock()

    def pay(self, order_id, quantity, total, gateway):
        with self._lock:
            if order_id in self.paid:
                return True
            quantity = _quantity(quantity)
            total = _decimal(total, "total")
            if total <= 0:
                raise ValueError("total must be positive")
            if quantity > self.stock:
                raise ValueError("out of stock")
            gateway.charge(order_id, total)
            self.stock -= quantity
            self.paid.add(order_id)
            return True


if __name__ == "__main__":
    print("Checkout demo:", quote("1000", 2))
