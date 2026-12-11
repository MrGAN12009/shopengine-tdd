"""Contract tests for ShopEngine (README, section "Бизнес-контракт").

Written test-first: every group below targets one rule of the contract.
Dates are always passed explicitly so the tests do not depend on the current day.
"""
from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import Store, quote

D = Decimal
TODAY = date(2026, 12, 1)


# --- price validation --------------------------------------------------------
@pytest.mark.parametrize("price", ["-0.01", "10.001", "0.005", "NaN", "Infinity", "-Infinity",
                                   float("nan"), float("inf")])
def test_invalid_price_raises_value_error(price):
    with pytest.raises(ValueError):
        quote(price, 1, today=TODAY)


@pytest.mark.parametrize("price,expected", [("0", "300.00"), ("0.00", "300.00"), ("10.5", "310.50"),
                                            ("10.55", "310.55")])
def test_valid_price_is_accepted(price, expected):
    assert quote(price, 1, today=TODAY) == D(expected)


# --- quantity validation -----------------------------------------------------
@pytest.mark.parametrize("quantity", [0, -1, 1.5, 2.0, True, False, "2", None])
def test_invalid_quantity_raises_value_error(quantity):
    with pytest.raises(ValueError):
        quote("100", quantity, today=TODAY)


# --- subtotal, discount, rounding --------------------------------------------
def test_discount_rounds_half_up():
    # subtotal 10.05, discount 1.005 -> 1.01, net 9.04, shipping 300
    assert quote("10.05", 1, "SALE10", today=TODAY) == D("309.04")


def test_discount_on_half_cent_boundary():
    # subtotal 0.05, discount 0.005 -> 0.01 (half up), net 0.04, shipping 300
    assert quote("0.05", 1, "SALE10", today=TODAY) == D("300.04")


def test_empty_coupon_means_no_discount():
    assert quote("1000", 2, "", today=TODAY) == D("2300.00")


@pytest.mark.parametrize("coupon", ["FOO", "sale10", "SALE20", " SALE10"])
def test_unknown_coupon_raises_value_error(coupon):
    with pytest.raises(ValueError):
        quote("1000", 2, coupon, today=TODAY)


def test_sale10_is_valid_on_last_day_inclusive():
    assert quote("1000", 2, "SALE10", today=date(2026, 12, 31)) == D("2100.00")


@pytest.mark.parametrize("day", [date(2027, 1, 1), date(2027, 6, 15)])
def test_expired_sale10_raises_value_error(day):
    with pytest.raises(ValueError):
        quote("1000", 2, "SALE10", today=day)


# --- shipping ----------------------------------------------------------------
def test_shipping_is_free_when_net_equals_5000():
    assert quote("5000", 1, today=TODAY) == D("5000.00")


def test_shipping_is_paid_just_below_5000():
    assert quote("4999.99", 1, today=TODAY) == D("5299.99")


def test_shipping_threshold_uses_amount_after_discount():
    # subtotal 5500 > 5000, but after SALE10 net is 4950 -> shipping 300
    assert quote("5500", 1, "SALE10", today=TODAY) == D("5250.00")


def test_shipping_paid_when_rounded_net_is_just_below_5000():
    # subtotal 5555.55, discount 555.555 -> 555.56, net 4999.99 -> shipping 300
    assert quote("5555.55", 1, "SALE10", today=TODAY) == D("5299.99")


def test_shipping_free_when_discounted_net_is_exactly_5000():
    # subtotal 5555.56, discount 555.556 -> 555.56, net 5000.00 -> free
    assert quote("5555.56", 1, "SALE10", today=TODAY) == D("5000.00")


# --- payment -----------------------------------------------------------------
def make_store(stock=5):
    return Store(stock), Mock()


def test_successful_payment_charges_gateway_once():
    store, gw = make_store()
    assert store.pay("A", 2, D("100"), gw) is True
    assert store.stock == 3
    assert "A" in store.paid
    gw.charge.assert_called_once()


def test_repeated_paid_order_is_idempotent():
    store, gw = make_store()
    store.pay("A", 2, D("100"), gw)
    assert store.pay("A", 2, D("100"), gw) is True
    assert store.stock == 3
    gw.charge.assert_called_once()


def test_gateway_failure_leaves_state_unchanged():
    store, gw = make_store()
    gw.charge.side_effect = RuntimeError("gateway down")
    with pytest.raises(RuntimeError):
        store.pay("A", 2, D("100"), gw)
    assert store.stock == 5
    assert store.paid == set()


def test_retry_after_gateway_failure_succeeds_once():
    store, gw = make_store()
    gw.charge.side_effect = [RuntimeError("gateway down"), None]
    with pytest.raises(RuntimeError):
        store.pay("A", 2, D("100"), gw)
    assert store.pay("A", 2, D("100"), gw) is True
    assert store.stock == 3
    assert store.paid == {"A"}


def test_insufficient_stock_raises_and_state_unchanged():
    store, gw = make_store(stock=1)
    with pytest.raises(ValueError):
        store.pay("A", 2, D("100"), gw)
    assert store.stock == 1
    assert store.paid == set()
    gw.charge.assert_not_called()


def test_payment_of_exact_remaining_stock_is_allowed():
    store, gw = make_store(stock=2)
    assert store.pay("A", 2, D("100"), gw) is True
    assert store.stock == 0


@pytest.mark.parametrize("quantity", [0, -1, 1.5, True, "2", None])
def test_invalid_payment_quantity_is_rejected_without_side_effects(quantity):
    store, gw = make_store()
    with pytest.raises(ValueError):
        store.pay("A", quantity, D("100"), gw)
    assert store.stock == 5
    assert store.paid == set()
    gw.charge.assert_not_called()


@pytest.mark.parametrize("total", [D("0"), D("-1"), D("NaN"), D("Infinity"), 0, -5, float("nan"), float("inf"), "abc", None])
def test_invalid_payment_total_is_rejected_without_side_effects(total):
    store, gw = make_store()
    with pytest.raises(ValueError):
        store.pay("A", 1, total, gw)
    assert store.stock == 5
    assert store.paid == set()
    gw.charge.assert_not_called()
