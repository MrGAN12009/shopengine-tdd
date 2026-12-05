from datetime import date
from decimal import Decimal

import pytest

from checkout import quote


@pytest.mark.parametrize(
    ("price", "expected_total"),
    [
        pytest.param("4999.99", Decimal("5299.99"), id="below-threshold"),
        pytest.param("5000.00", Decimal("5000.00"), id="at-threshold"),
        pytest.param("5000.01", Decimal("5000.01"), id="above-threshold"),
    ],
)
def test_free_shipping_threshold_without_discount(price, expected_total):
    assert quote(price, 1) == expected_total


def test_discounted_total_determines_shipping():
    total = quote("5500.00", 1, "SALE10", today=date(2026, 12, 5))

    # The 550.00 discount leaves 4950.00, so shipping costs 300.00.
    assert total == Decimal("5250.00")
