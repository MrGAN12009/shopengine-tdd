import csv
from datetime import date
from decimal import Decimal
from pathlib import Path


def expected_cents(row):
    price = Decimal(row["price"])
    quantity = int(row["quantity"])
    if not price.is_finite() or price < 0 or price.as_tuple().exponent < -2 or quantity <= 0:
        raise ValueError(f"{row['order_id']}: invalid price or quantity")

    subtotal = int(price * 100) * quantity
    coupon = row["coupon"]
    if coupon == "SALE10" and date.fromisoformat(row["date"]) <= date(2026, 12, 31):
        discount = (subtotal + 5) // 10
    elif coupon == "":
        discount = 0
    else:
        raise ValueError(f"{row['order_id']}: invalid or expired coupon")

    net = subtotal - discount
    return net + (0 if net >= 500_000 else 30_000)


def audit(path):
    checked = 0
    discrepancies = []
    with path.open(encoding="utf-8", newline="") as orders:
        for row in csv.DictReader(orders):
            checked += 1
            expected = Decimal(expected_cents(row)).scaleb(-2)
            recorded = Decimal(row["recorded_total"])
            if recorded != expected:
                discrepancies.append((row["order_id"], recorded, expected))
    return checked, discrepancies


if __name__ == "__main__":
    checked, discrepancies = audit(Path(__file__).with_name("data") / "orders.csv")
    for order_id, recorded, expected in discrepancies:
        print(f"{order_id}: recorded={recorded:.2f} expected={expected:.2f}")
    print(f"Checked: {checked}; discrepancies: {len(discrepancies)}")
