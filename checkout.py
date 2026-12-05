from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from datetime import date

COUPON_DEADLINE = date(2026, 12, 31)

def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _decimal(value, name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"invalid {name}") from None
    if not result.is_finite():
        raise ValueError(f"invalid {name}")
    return result

def _positive_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"invalid {name}")
    return value

def quote(price, quantity, coupon="", today=date(2026,12,1)):
    price = _decimal(price, "price")
    if price < 0:
        raise ValueError("negative price")
    if price.normalize().as_tuple().exponent < -2:
        raise ValueError("price has more than two decimals")
    quantity = _positive_int(quantity, "quantity")

    subtotal = money(price * quantity)
    if coupon == "":
        discount = Decimal("0.00")
    elif coupon == "SALE10":
        if today > COUPON_DEADLINE:
            raise ValueError("expired coupon")
        discount = money(subtotal * Decimal("0.10"))
    else:
        raise ValueError("unknown coupon")

    net = subtotal - discount
    shipping = Decimal("0.00") if net >= 5000 else Decimal("300.00")
    return money(net + shipping)

class Store:
    def __init__(self, stock):
        self.stock = stock
        self.paid = set()
    def pay(self, order_id, quantity, total, gateway):
        if order_id in self.paid:
            return True
        quantity = _positive_int(quantity, "quantity")
        total = _decimal(total, "total")
        if total <= 0:
            raise ValueError("invalid total")
        if quantity > self.stock:
            raise ValueError("out of stock")
        gateway.charge(order_id, total)
        self.stock -= quantity
        self.paid.add(order_id)
        return True

if __name__ == "__main__":
    print("Checkout demo:", quote("1000", 2))
