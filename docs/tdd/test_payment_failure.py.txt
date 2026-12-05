from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import Store


@pytest.mark.parametrize("quantity", [2, 5], ids=["partial-stock", "all-stock"])
@pytest.mark.parametrize(
    "initial_paid", [frozenset(), frozenset({"B"})], ids=["no-paid-orders", "existing-paid-order"]
)
def test_gateway_failure_preserves_stock_and_paid(quantity, initial_paid):
    # Arrange
    store = Store(5)
    store.paid.update(initial_paid)
    stock_before = store.stock
    paid_before = store.paid.copy()
    order_id = "A"
    total = Decimal("2300.00")
    error = RuntimeError("payment gateway unavailable")
    gateway = Mock(spec=["charge"])
    gateway.charge.side_effect = error

    # Act
    with pytest.raises(RuntimeError, match="payment gateway unavailable") as raised:
        store.pay(order_id, quantity, total, gateway)

    # Assert
    assert raised.value is error
    gateway.charge.assert_called_once_with(order_id, total)
    assert (store.stock, store.paid) == (stock_before, paid_before)
