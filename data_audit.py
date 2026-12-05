"""Independent audit of data/orders.csv against the business contract.

The audit deliberately does not import ``checkout.quote``: it recomputes the
expected total from the written contract so that a bug in ``quote`` cannot
hide itself.  Run ``python data_audit.py`` to list discrepancies.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import csv

CENT = Decimal("0.01")
SALE10_RATE = Decimal("0.10")
SALE10_LAST_DAY = date(2026, 12, 31)
FREE_SHIPPING_FROM = Decimal("5000")
SHIPPING_FEE = Decimal("300.00")
DATA_PATH = Path(__file__).resolve().parent / "data" / "orders.csv"


@dataclass(frozen=True)
class Discrepancy:
    order_id: str
    recorded: Decimal
    expected: Decimal
    reason: str


@dataclass
class AuditResult:
    checked: int = 0
    mismatches: list[Discrepancy] = field(default_factory=list)

    @property
    def matched(self) -> int:
        return self.checked - len(self.mismatches)


def _money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def contract_total(price, quantity, coupon, day):
    """Recompute an order total straight from the contract."""
    price = Decimal(price)
    quantity = int(quantity)
    subtotal = _money(price * quantity)

    if coupon == "":
        discount = Decimal("0.00")
    elif coupon == "SALE10" and day <= SALE10_LAST_DAY:
        discount = _money(subtotal * SALE10_RATE)
    else:
        raise ValueError(f"invalid coupon {coupon!r} on {day}")

    net = subtotal - discount
    shipping = Decimal("0.00") if net >= FREE_SHIPPING_FROM else SHIPPING_FEE
    return _money(net + shipping)


def _reason(recorded, expected):
    if expected - recorded == SHIPPING_FEE:
        return (
            "shipping was waived because the free-shipping threshold was "
            "checked against the pre-discount subtotal instead of the net sum"
        )
    return "recorded total does not match the contract"


def audit_orders(path=DATA_PATH):
    result = AuditResult()
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            result.checked += 1
            day = date.fromisoformat(row["date"])
            expected = contract_total(row["price"], row["quantity"], row["coupon"], day)
            recorded = Decimal(row["recorded_total"])
            if expected != recorded:
                result.mismatches.append(
                    Discrepancy(row["order_id"], recorded, expected, _reason(recorded, expected))
                )
    return result


def main():
    result = audit_orders()
    print(f"checked={result.checked} matched={result.matched} mismatched={len(result.mismatches)}")
    for item in result.mismatches:
        print(
            f"{item.order_id}: recorded={item.recorded} "
            f"expected={item.expected} reason={item.reason}"
        )


if __name__ == "__main__":
    main()
