"""Security regression: concurrent payments must not oversell stock.

The contract promises a payment is accepted only with a sufficient stock
balance.  Two concurrent payments can both observe the same stock and both
pass the check before either one decrements it (TOCTOU).  The second payment
must be rejected and must not change the store state.
"""

import threading
from decimal import Decimal

from checkout import Store


class BlockingGateway:
    """Gate the first charge so a second request can race the stock check."""

    def __init__(self, timeout=2.0):
        self.calls = []
        self.first_entered = threading.Event()
        self.second_entered = threading.Event()
        self._release = threading.Event()
        self._lock = threading.Lock()
        self._timeout = timeout

    def charge(self, order_id, total):
        with self._lock:
            self.calls.append(order_id)
            if len(self.calls) == 1:
                self.first_entered.set()
            elif len(self.calls) == 2:
                self.second_entered.set()
        self._release.wait(self._timeout)

    def wait_for_race(self, timeout=0.5):
        """True when both requests reached the gateway (vulnerable behaviour)."""
        return self.second_entered.wait(timeout)

    def open_gate(self):
        self._release.set()


def test_concurrent_payments_cannot_oversell_stock():
    store = Store(5)
    gateway = BlockingGateway()
    outcomes = {}
    errors = []

    def attempt(order_id):
        try:
            store.pay(order_id, 4, Decimal("100.00"), gateway)
            outcomes[order_id] = "paid"
        except ValueError:
            outcomes[order_id] = "rejected"
        except BaseException as exc:  # pragma: no cover - defects we want to see
            errors.append((order_id, exc))

    first = threading.Thread(target=attempt, args=("A",), daemon=True)
    second = threading.Thread(target=attempt, args=("B",), daemon=True)

    first.start()
    assert gateway.first_entered.wait(1), "first payment never reached the gateway"

    second.start()
    # Vulnerable version: both requests enter charge while stock is still 5.
    # Fixed version: the second waits for the first critical section.
    gateway.wait_for_race()
    gateway.open_gate()

    first.join(2)
    second.join(2)

    assert not errors, errors
    assert not first.is_alive() and not second.is_alive()
    assert store.stock == 1
    assert len(store.paid) == 1
    assert sorted(outcomes.values()) == ["paid", "rejected"]
    assert len(gateway.calls) == 1
