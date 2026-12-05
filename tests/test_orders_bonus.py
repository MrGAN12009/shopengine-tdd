"""Bonus: independent audit of the 1000 historical orders.

The expected total is recalculated from the contract, not from quote(), and
then compared with the recorded_total column.
"""

import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ORDERS = Path(__file__).resolve().parent.parent / "data" / "orders.csv"
CENT = Decimal("0.01")


def _recalculate(row):
    price = Decimal(row["price"])
    quantity = int(row["quantity"])
    subtotal = (price * quantity).quantize(CENT, rounding=ROUND_HALF_UP)

    if row["coupon"] == "":
        discount = Decimal("0.00")
    elif row["coupon"] == "SALE10":
        discount = (subtotal * Decimal("0.10")).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
    else:
        raise AssertionError(f"unexpected coupon {row['coupon']!r}")

    net = subtotal - discount
    shipping = Decimal("0.00") if net >= 5000 else Decimal("300.00")
    return (net + shipping).quantize(CENT, rounding=ROUND_HALF_UP)


def test_historical_orders_have_exactly_one_known_mismatch():
    mismatches = []
    with ORDERS.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            expected = _recalculate(row)
            recorded = Decimal(row["recorded_total"])
            if expected != recorded:
                mismatches.append((row["order_id"], recorded, expected))

    assert mismatches == [("ORD-0731", Decimal("4500.00"), Decimal("4800.00"))]


def test_historical_order_0731_uses_net_amount_for_shipping():
    # Manual: 5000.00 - 500.00 = 4500.00 < 5000, so +300.00 = 4800.00.
    assert _recalculate(
        {
            "price": "5000",
            "quantity": "1",
            "coupon": "SALE10",
            "date": "2026-12-01",
            "recorded_total": "4500.00",
        }
    ) == Decimal("4800.00")
