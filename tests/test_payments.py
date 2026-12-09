from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier, BrokenBarrierError, Event, Lock
from unittest.mock import Mock, call

import pytest

from checkout import Store


@pytest.fixture
def gateway() -> Mock:
    return Mock(spec_set=["charge"])


@pytest.fixture
def store_with_paid_orders() -> Store:
    store = Store(7)
    earlier_gateway = Mock(spec_set=["charge"])
    for order_id in ("EARLIER-A", "EARLIER-B"):
        store.pay(order_id, 1, Decimal("10.00"), earlier_gateway)
    return store


@pytest.mark.parametrize(
    "quantity",
    [
        pytest.param(0, id="zero"),
        pytest.param(-1, id="negative"),
        pytest.param(1.5, id="fractional"),
        pytest.param(True, id="bool"),
    ],
)
def test_pay_rejects_invalid_quantity(
    store_with_paid_orders: Store, gateway: Mock, quantity: int | float
) -> None:
    with pytest.raises(ValueError):
        store_with_paid_orders.pay("NEW", quantity, Decimal("12.34"), gateway)

    gateway.charge.assert_not_called()
    assert store_with_paid_orders.stock == 5
    assert store_with_paid_orders.paid == {"EARLIER-A", "EARLIER-B"}


@pytest.mark.parametrize(
    "total",
    [
        pytest.param(Decimal("0"), id="zero"),
        pytest.param(Decimal("-0.01"), id="negative"),
        pytest.param("invalid", id="nonnumeric"),
        pytest.param(Decimal("NaN"), id="nan"),
        pytest.param(Decimal("Infinity"), id="positive-infinity"),
        pytest.param(Decimal("-Infinity"), id="negative-infinity"),
    ],
)
def test_pay_rejects_invalid_amount(
    store_with_paid_orders: Store, gateway: Mock, total: Decimal | str
) -> None:
    with pytest.raises(ValueError):
        store_with_paid_orders.pay("NEW", 1, total, gateway)

    gateway.charge.assert_not_called()
    assert store_with_paid_orders.stock == 5
    assert store_with_paid_orders.paid == {"EARLIER-A", "EARLIER-B"}


def test_pay_rejects_insufficient_stock(
    store_with_paid_orders: Store, gateway: Mock
) -> None:
    with pytest.raises(ValueError):
        store_with_paid_orders.pay("NEW", 6, Decimal("12.34"), gateway)

    gateway.charge.assert_not_called()
    assert store_with_paid_orders.stock == 5
    assert store_with_paid_orders.paid == {"EARLIER-A", "EARLIER-B"}


def test_pay_charges_order_when_stock_is_sufficient(gateway: Mock) -> None:
    store = Store(3)
    total = Decimal("12.34")

    assert store.pay("NEW", 2, total, gateway) is True

    gateway.charge.assert_called_once_with("NEW", total)
    assert store.stock == 1
    assert store.paid == {"NEW"}


def test_pay_repeats_paid_order_when_stock_is_empty(gateway: Mock) -> None:
    store = Store(2)
    total = Decimal("12.34")

    assert store.pay("NEW", 2, total, gateway) is True
    assert store.stock == 0
    assert store.pay("NEW", 2, total, gateway) is True

    gateway.charge.assert_called_once_with("NEW", total)
    assert store.stock == 0
    assert store.paid == {"NEW"}


def test_pay_charges_overlapping_requests_for_one_order_once(
    gateway: Mock,
) -> None:
    store = Store(1)
    total = Decimal("12.34")
    start = Barrier(2, timeout=5)
    inside_gateway = Barrier(2, timeout=1)

    def charge(_order_id: str, _amount: Decimal) -> None:
        # Give an overlapping duplicate a chance to reach the gateway.
        try:
            inside_gateway.wait()
        except BrokenBarrierError:
            pass

    def pay() -> bool:
        start.wait()
        return store.pay("NEW", 1, total, gateway)

    gateway.charge.side_effect = charge
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(pay)
        second = executor.submit(pay)
        assert first.result(timeout=5) is True
        assert second.result(timeout=5) is True

    assert store.stock == 0
    assert store.paid == {"NEW"}
    gateway.charge.assert_called_once_with("NEW", total)


def test_pay_preserves_state_on_gateway_failure_and_can_retry(
    store_with_paid_orders: Store, gateway: Mock
) -> None:
    total = Decimal("12.34")
    failure = RuntimeError("gateway unavailable")
    gateway.charge.side_effect = [failure, None]

    with pytest.raises(RuntimeError) as error:
        store_with_paid_orders.pay("NEW", 2, total, gateway)

    assert error.value is failure
    gateway.charge.assert_called_once_with("NEW", total)
    assert store_with_paid_orders.paid == {"EARLIER-A", "EARLIER-B"}
    assert store_with_paid_orders.stock == 5

    assert store_with_paid_orders.pay("NEW", 2, total, gateway) is True

    assert gateway.charge.call_args_list == [
        call("NEW", total),
        call("NEW", total),
    ]
    assert store_with_paid_orders.stock == 3
    assert store_with_paid_orders.paid == {"EARLIER-A", "EARLIER-B", "NEW"}


@pytest.mark.parametrize(
    ("second_order_id", "first_charge_fails"),
    [
        pytest.param("B", False, id="different-orders"),
        pytest.param("A", True, id="retry-after-gateway-failure"),
    ],
)
def test_pay_serializes_requests_for_last_unit(
    gateway: Mock,
    monkeypatch: pytest.MonkeyPatch,
    second_order_id: str,
    first_charge_fails: bool,
) -> None:
    second_waiting_for_lock = Event()

    class ObservedLock:
        def __init__(self) -> None:
            self.lock = Lock()

        def __enter__(self) -> None:
            if not self.lock.acquire(blocking=False):
                # Signal actual contention before waiting for the real lock.
                second_waiting_for_lock.set()
                self.lock.acquire()

        def __exit__(self, *_exception: object) -> None:
            self.lock.release()

    monkeypatch.setattr("shopengine.payments.Lock", ObservedLock)
    store = Store(1)
    total = Decimal("12.34")
    failure = RuntimeError("gateway unavailable")
    first_in_gateway = Event()
    release_first = Event()

    def charge(_order_id: str, _total: Decimal) -> None:
        if first_in_gateway.is_set():
            return
        first_in_gateway.set()
        assert release_first.wait(timeout=10)
        if first_charge_fails:
            raise failure

    gateway.charge.side_effect = charge
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(store.pay, "A", 1, total, gateway)
        try:
            assert first_in_gateway.wait(timeout=5)
            second = executor.submit(
                store.pay, second_order_id, 1, total, gateway
            )
            assert second_waiting_for_lock.wait(timeout=2)
            assert not second.done()
            assert store.stock == 1
            assert store.paid == set()
        finally:
            release_first.set()

        if first_charge_fails:
            with pytest.raises(RuntimeError) as error:
                first.result(timeout=5)
            assert error.value is failure
            assert second.result(timeout=5) is True
            assert gateway.charge.call_args_list == [
                call("A", total),
                call("A", total),
            ]
        else:
            assert first.result(timeout=5) is True
            with pytest.raises(ValueError):
                second.result(timeout=5)
            gateway.charge.assert_called_once_with("A", total)

    assert store.stock == 0
    assert store.paid == {"A"}
