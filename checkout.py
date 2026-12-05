from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date

def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _validate_quantity(quantity):
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("quantity must be a positive integer")

def _finite_decimal(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("invalid monetary value") from exc
    if not result.is_finite():
        raise ValueError("non-finite monetary value")
    return result

def quote(price, quantity, coupon="", today=date(2026,12,1)):
    _validate_quantity(quantity)
    price = _finite_decimal(price)
    if price < 0:
        raise ValueError("negative price")
    if price.as_tuple().exponent < -2:
        raise ValueError("price must have at most two decimal places")
    if coupon not in ("", "SALE10") or (coupon == "SALE10" and today > date(2026, 12, 31)):
        raise ValueError("unknown or expired coupon")
    subtotal = money(price * quantity)
    discount = money(subtotal * Decimal("0.10")) if coupon == "SALE10" else Decimal("0.00")
    net = subtotal - discount
    shipping = Decimal("0.00") if net >= Decimal("5000") else Decimal("300.00")
    return money(net + shipping)

class Store:
    def __init__(self, stock):
        self.stock = stock
        self.paid = set()
    def pay(self, order_id, quantity, total, gateway):
        if order_id in self.paid:
            return True
        _validate_quantity(quantity)
        if quantity > self.stock:
            raise ValueError("out of stock")
        total = _finite_decimal(total)
        if total <= 0:
            raise ValueError("total must be positive")
        gateway.charge(order_id, total)
        self.stock -= quantity
        self.paid.add(order_id)
        return True

if __name__ == "__main__":
    print("Checkout demo:", quote("1000", 2))
