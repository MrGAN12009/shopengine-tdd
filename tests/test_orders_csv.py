"""Bonus: independent recalculation of data/orders.csv (1000 historical orders).

The reference total is computed here from the contract, NOT with checkout.quote.
"""
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pytest

from checkout import quote

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "orders.csv"


def cents(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def expected_total(row):
    """Contract: Decimal, ROUND_HALF_UP, SALE10 -10% until 2026-12-31, shipping 300 unless net >= 5000."""
    subtotal = cents(Decimal(row["price"]) * int(row["quantity"]))
    discount = Decimal("0.00")
    if row["coupon"] == "SALE10":
        assert date.fromisoformat(row["date"]) <= date(2026, 12, 31)
        discount = cents(subtotal * Decimal("0.10"))
    net = subtotal - discount
    shipping = Decimal("0.00") if net >= Decimal("5000") else Decimal("300.00")
    return cents(net + shipping)


def load_orders():
    with CSV_PATH.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_orders_file_has_1000_rows():
    assert len(load_orders()) == 1000


def test_exactly_one_historical_order_has_wrong_recorded_total():
    wrong = {
        row["order_id"]: (expected_total(row), Decimal(row["recorded_total"]))
        for row in load_orders()
        if expected_total(row) != Decimal(row["recorded_total"])
    }
    # ORD-0731: price 5000, SALE10 -> net 4500 < 5000, shipping 300 is due: 4800.00, recorded 4500.00
    assert wrong == {"ORD-0731": (Decimal("4800.00"), Decimal("4500.00"))}


def test_regression_ord_0731_total_includes_shipping_below_threshold_after_discount():
    assert quote("5000", 1, "SALE10", today=date(2026, 12, 1)) == Decimal("4800.00")


@pytest.mark.parametrize("row", load_orders(), ids=lambda r: r["order_id"])
def test_quote_matches_independent_calculation(row):
    result = quote(row["price"], int(row["quantity"]), row["coupon"], today=date.fromisoformat(row["date"]))
    assert result == expected_total(row)
