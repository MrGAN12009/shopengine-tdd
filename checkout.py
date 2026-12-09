from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from threading import Lock


CENT = Decimal("0.01")
SALE_END = date(2026, 12, 31)


def money(value):
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _finite_decimal(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError("invalid amount") from error
    if not amount.is_finite():
        raise ValueError("amount must be finite")
    return amount


def _validate_quantity(quantity):
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        raise ValueError("quantity must be a positive integer")


def quote(price, quantity, coupon="", today=None):
    price = _finite_decimal(price)
    if price < 0 or price.as_tuple().exponent < -2:
        raise ValueError("price must be nonnegative and have at most two decimal places")
    _validate_quantity(quantity)
    if coupon != "":
        if today is None:
            today = date.today()
        if coupon != "SALE10" or today > SALE_END:
            raise ValueError("unknown or expired coupon")

    with localcontext() as context:
        # Leave room for all subtotal digits and the unrounded discount.
        quantity_digits = len(Decimal(quantity).as_tuple().digits)
        context.prec = max(context.prec, price.adjusted() + quantity_digits + 5)
        subtotal = money(price * quantity)
        discount = money(subtotal * Decimal("0.10")) if coupon else Decimal("0.00")
        net = subtotal - discount
        shipping = Decimal("0.00") if net >= Decimal("5000.00") else Decimal("300.00")
        return money(net + shipping)


class Store:
    def __init__(self, stock):
        self.stock = stock
        self.paid = set()
        self._payment_lock = Lock()

    def pay(self, order_id, quantity, total, gateway):
        with self._payment_lock:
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
