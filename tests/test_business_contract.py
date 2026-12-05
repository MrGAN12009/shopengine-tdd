from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import Store, quote

D = Decimal


@pytest.mark.parametrize('quantity', [0, -1, D('1.5'), 1.0, True, False],
                         ids=['zero', 'negative', 'fractional', 'float', 'true', 'false'])
def test_bug01_quote_invalid_quantity(quantity):
    with pytest.raises(ValueError):
        quote('100', quantity)


@pytest.mark.parametrize('price', ['NaN', 'Infinity', '-Infinity', 'not-a-price'],
                         ids=['nan', 'infinity', 'negative_infinity', 'malformed'])
def test_bug02_quote_invalid_price(price):
    with pytest.raises(ValueError):
        quote(price, 1)


def test_bug03_quote_price_precision():
    with pytest.raises(ValueError):
        quote('100.123', 1)


def test_bug04_unknown_coupon():
    with pytest.raises(ValueError):
        quote('1000', 1, 'UNKNOWN', date(2026, 12, 1))


def test_bug05_expired_coupon():
    with pytest.raises(ValueError):
        quote('1000', 1, 'SALE10', date(2027, 1, 1))


@pytest.mark.parametrize('price,expected', [('5500', '5250.00'), ('5555.55', '5299.99')])
def test_bug06_shipping_uses_discounted_subtotal(price, expected):
    assert quote(price, 1, 'SALE10', date(2026, 12, 1)) == D(expected)


def test_bug07_shipping_exact_threshold():
    assert quote('5000', 1) == D('5000.00')


@pytest.fixture
def payment():
    return Store(5), Mock()


def assert_rejected_without_effect(store, gateway, operation):
    before = (store.stock, store.paid.copy())
    try:
        with pytest.raises(ValueError):
            operation()
    finally:
        assert (store.stock, store.paid, gateway.charge.call_count) == (*before, 0), (
            'Rejected payment changed state or called gateway'
        )


@pytest.mark.parametrize('quantity', [0, -1, D('1.5'), 1.0, True, False],
                         ids=['zero', 'negative', 'fractional', 'float', 'true', 'false'])
def test_bug08_payment_invalid_quantity(payment, quantity):
    store, gateway = payment
    assert_rejected_without_effect(store, gateway,
        lambda: store.pay('A', quantity, D('100'), gateway))


@pytest.mark.parametrize('total', [D('0'), D('-1'), D('NaN'), D('Infinity'), D('-Infinity')],
                         ids=['zero', 'negative', 'nan', 'infinity', 'negative_infinity'])
def test_bug09_payment_invalid_total(payment, total):
    store, gateway = payment
    assert_rejected_without_effect(store, gateway,
        lambda: store.pay('A', 1, total, gateway))


@pytest.mark.parametrize('quantity', [2, 5], ids=['stock_remaining', 'stock_exhausted'])
def test_bug10a_payment_idempotency(payment, quantity):
    store, gateway = payment
    assert store.pay('A', quantity, D('100'), gateway) is True
    before = (store.stock, store.paid.copy())
    try:
        assert store.pay('A', quantity, D('100'), gateway) is True
    finally:
        assert (store.stock, store.paid, gateway.charge.call_count) == (*before, 1), (
            'Repeated payment changed state or called gateway again'
        )
        gateway.charge.assert_called_once_with('A', D('100'))


def test_bug10b_gateway_exception_atomicity(payment):
    store, gateway = payment
    store.pay('previous', 1, D('100'), gateway)
    gateway.reset_mock()
    gateway.charge.side_effect = RuntimeError('gateway unavailable')
    before = (store.stock, store.paid.copy())
    try:
        with pytest.raises(RuntimeError, match='gateway unavailable'):
            store.pay('A', 2, D('100'), gateway)
    finally:
        gateway.charge.assert_called_once_with('A', D('100'))
        assert (store.stock, store.paid) == before, 'Gateway failure changed state'


# Positive / boundary controls; already correct cases must stay green.
@pytest.mark.parametrize('price,coupon,day,expected', [
    ('0', '', date(2026,12,1), '300.00'),
    ('4999.99', '', date(2026,12,1), '5299.99'),
    ('5000.01', '', date(2026,12,1), '5000.01'),
    ('5555.56', 'SALE10', date(2026,12,1), '5000.00'),
    ('100.05', 'SALE10', date(2026,12,1), '390.04'),
    ('1000', 'SALE10', date(2026,12,31), '1200.00'),
    ('1000', '', date(2027,1,1), '1300.00'),
])
def test_quote_positive_boundaries(price, coupon, day, expected):
    result = quote(price, 1, coupon, day)
    assert isinstance(result, D)
    assert result == D(expected)


def test_negative_price_is_rejected():
    with pytest.raises(ValueError):
        quote('-1', 1)


def test_insufficient_stock_has_no_effect(payment):
    store, gateway = payment
    assert_rejected_without_effect(store, gateway,
        lambda: store.pay('A', 6, D('100'), gateway))


def test_exact_stock_success(payment):
    store, gateway = payment
    assert store.pay('A', 5, D('100'), gateway) is True
    assert store.stock == 0 and store.paid == {'A'}
    gateway.charge.assert_called_once_with('A', D('100'))


def test_historical_ord_0731():
    # Contract oracle: 5000 - 500 + 300 = 4800, not the CSV's 4500.
    assert quote('5000', 1, 'SALE10', date(2026, 12, 1)) == D('4800.00')
