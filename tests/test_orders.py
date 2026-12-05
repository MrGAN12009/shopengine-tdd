import csv
from datetime import date
from decimal import Decimal

from checkout import quote
from data_audit import DATA_PATH, audit_orders, contract_total


def _rows():
    with open(DATA_PATH, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_audit_scans_all_rows_and_flags_only_known_discrepancy():
    result = audit_orders()
    assert result.checked == 1000
    assert result.matched == 999
    assert len(result.mismatches) == 1

    item = result.mismatches[0]
    assert item.order_id == "ORD-0731"
    assert item.recorded == Decimal("4500.00")
    assert item.expected == Decimal("4800.00")
    assert "subtotal" in item.reason


def test_quote_agrees_with_independent_recompute_for_all_historical_rows():
    for row in _rows():
        day = date.fromisoformat(row["date"])
        expected = contract_total(row["price"], row["quantity"], row["coupon"], day)
        actual = quote(row["price"], int(row["quantity"]), row["coupon"], today=day)
        assert actual == expected, row["order_id"]


def test_ord_0731_regression_uses_net_sum_for_free_shipping():
    """Recorded 4500.00 waived shipping on a 5000 subtotal; contract says 4800.00."""
    assert quote("5000", 1, "SALE10", today=date(2026, 12, 1)) == Decimal("4800.00")
