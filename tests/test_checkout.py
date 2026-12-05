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
