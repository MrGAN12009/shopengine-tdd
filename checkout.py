from decimal import Decimal, ROUND_HALF_UP
from datetime import date

def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def quote(price, quantity, coupon="", today=date(2026,12,1)):
    price = Decimal(str(price))
    if price < 0:
        raise ValueError("negative price")
    subtotal = money(price * quantity)
    discount = money(subtotal * Decimal("0.10")) if coupon == "SALE10" else Decimal("0.00")
    net = subtotal - discount
    shipping = Decimal("0.00") if net >= Decimal("5000.00") else Decimal("300.00")
    return money(net + shipping)

class Store:
    def __init__(self, stock):
        self.stock = stock
        self.paid = set()
    def pay(self, order_id, quantity, total, gateway):
        if quantity > self.stock:
            raise ValueError("out of stock")
        self.stock -= quantity
        gateway.charge(order_id, total)
        self.paid.add(order_id)
        return True

if __name__ == "__main__":
    print("Checkout demo:", quote("1000", 2))
