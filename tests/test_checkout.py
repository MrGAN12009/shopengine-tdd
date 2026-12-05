from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import quote


# ---------------------------------------------------------------------------
# D1. Price: finite decimal number with at most two decimal places.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "price",
    ["NaN", "Infinity", "-Infinity", "1.005", "10.999", "-0.001"],
)
def test_quote_rejects_non_finite_or_overprecise_price(price):
    with pytest.raises(ValueError):
        quote(price, 1)


@pytest.mark.parametrize("price", ["abc", None, object()])
def test_quote_rejects_non_numeric_price(price):
    with pytest.raises(ValueError):
        quote(price, 1)


# ---------------------------------------------------------------------------
# D2. Quantity: strictly positive integer, bool is not an integer.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("quantity", [0, -1, 2.5, Decimal("2.5"), "2", True, False])
def test_quote_rejects_invalid_quantity(quantity):
    with pytest.raises(ValueError):
        quote("100", quantity)


def test_quote_accepts_positive_integer_quantity():
    assert quote("100", 2) == Decimal("500.00")
