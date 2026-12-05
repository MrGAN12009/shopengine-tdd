"""Independent reference calculation; never imports checkout."""
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CENT = Decimal('0.01')


def round_money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def expected_order(row):
    price = Decimal(row['price'])
    qty = int(row['quantity'])
    day = date.fromisoformat(row['date'])
    coupon = row['coupon']
    if not price.is_finite() or price < 0 or price.as_tuple().exponent < -2 or qty <= 0:
        raise ValueError('invalid price or quantity')
    if coupon not in ('', 'SALE10') or (coupon == 'SALE10' and day > date(2026, 12, 31)):
        raise ValueError('invalid coupon')
    subtotal = round_money(price * qty)
    discount = round_money(subtotal * Decimal('0.10')) if coupon else Decimal('0.00')
    net = subtotal - discount
    shipping = Decimal('0.00') if net >= Decimal('5000') else Decimal('300.00')
    total = round_money(net + shipping)
    return subtotal, discount, net, shipping, total


def main():
    results = []
    with (ROOT / 'data/orders.csv').open(newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            subtotal, discount, net, shipping, expected = expected_order(row)
            recorded = Decimal(row['recorded_total'])
            results.append(dict(row, subtotal=subtotal, discount=discount, net=net,
                                shipping=shipping, expected_total=expected,
                                delta=recorded-expected))
    assert len(results) == len({r['order_id'] for r in results}) == 1000
    with (ROOT / 'audit/reconciled_orders.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader(); writer.writerows(results)
    diffs = [r for r in results if r['delta'] != 0]
    print('Orders:', len(results), 'Matches:', len(results)-len(diffs), 'Differences:', len(diffs))
    print('Expected:', sum(r['expected_total'] for r in results))
    print('Recorded:', sum(Decimal(r['recorded_total']) for r in results))
    print('Net delta:', sum(r['delta'] for r in results))
    for r in diffs:
        print(r)


if __name__ == '__main__':
    main()
