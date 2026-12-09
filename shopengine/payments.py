"""Track inventory and payments made through an injected gateway."""

from collections.abc import Hashable
from threading import Lock
from typing import Protocol

from shopengine.pricing import (
    _DecimalInput,
    _finite_decimal,
    _validate_quantity,
)

__all__ = ["PaymentGateway", "Store"]


class PaymentGateway(Protocol):
    """Interface for the simulated payment gateway."""

    def charge(self, order_id: Hashable, total: _DecimalInput) -> object:
        """Charge an order or raise an exception on failure."""
        ...


class Store:
    """Hold inventory and the IDs of successfully paid orders."""

    def __init__(self, stock: int) -> None:
        self.stock = stock
        self.paid: set[Hashable] = set()
        self._payment_lock = Lock()

    def pay(
        self,
        order_id: Hashable,
        quantity: int,
        total: _DecimalInput,
        gateway: PaymentGateway,
    ) -> bool:
        """Charge a new order and record it after the gateway succeeds."""
        with self._payment_lock:
            if order_id in self.paid:
                return True
            _validate_quantity(quantity)
            if _finite_decimal(total, "total") <= 0:
                raise ValueError("total must be positive")
            if quantity > self.stock:
                raise ValueError("out of stock")

            # A failed charge must leave inventory and paid IDs intact.
            gateway.charge(order_id, total)
            self.stock -= quantity
            self.paid.add(order_id)
            return True
