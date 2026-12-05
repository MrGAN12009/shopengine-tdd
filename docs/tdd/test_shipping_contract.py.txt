from datetime import date
from decimal import Decimal

import pytest

from checkout import quote


@pytest.mark.parametrize(
    "price,coupon,expected_total",
    [
        pytest.param("4999.99", "", "5299.99", id="below-threshold"),
        pytest.param("5000.00", "", "5000.00", id="at-threshold"),
        pytest.param("5000.01", "", "5000.01", id="above-threshold"),
        pytest.param("5500.00", "SALE10", "5250.00", id="discount-below-threshold"),
        pytest.param("6000.00", "SALE10", "5400.00", id="discount-above-threshold"),
    ],
)
def test_shipping_uses_net_amount_and_inclusive_threshold(price, coupon, expected_total):
    # Arrange
    quantity = 1
    today = date(2026, 12, 1)
    expected = Decimal(expected_total)

    # Act
    actual = quote(price, quantity, coupon=coupon, today=today)

    # Assert
    assert actual == expected
