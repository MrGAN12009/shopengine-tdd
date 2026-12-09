# ShopEngine TDD Challenge

## Результат

**55 сценариев прошли на Python 3.10.20 и 3.12.12.** Исправлены валидация цены и количества, срок купона, доставка и обработка оплаты. В первых циклах TDD 26 новых сценариев дали RED и 14 прошли сразу. После переноса ещё 4 сценария дали RED при проверке точности и одновременной оплаты. Эти циклы довели набор с 3 до 47 тестов. После аудита добавлены пять регрессий и три сценария для исправленного пограничного случая `Decimal`.

Пять [намеренных поломок](#намеренные-регрессии) обнаружены адресными тестами. [Сверка CSV](#сверка-csv) выявила одну запись с расхождением в 300 ₽ из 1000 заказов. [Аудит расчёта и оплаты](SECURITY_REPORT.md) описывает проверенные инварианты и границы учебной реализации.

## Исходное состояние

- Исходный `HEAD` — `98f8205991fd32a1742616b7ccc277b4296f6a8e`. Ветка `main` отслеживала `origin/main`, `git status --short` и `git diff --cached --stat` не выводили изменений.
- В исходном `PATH` команды `python` не было. Системная команда `python3` показывала Python 3.15.2, а `python3 -m pytest -q` завершалась с `No module named pytest`. Для проверок создано временное окружение на Python 3.12.12 с pytest 9.2.0 из `requirements.txt`.
- `python -m pytest -q` в чистой копии исходного коммита, извлечённой через `git archive 98f8205991fd32a1742616b7ccc277b4296f6a8e`, дал `3 passed in 0.02s`.

## Матрица сценариев

Сценарий помечен как «контроль», если прошёл при первом запуске. Идентификаторы параметров указаны в квадратных скобках.

### Расчёт заказа · [tests/test_pricing.py](tests/test_pricing.py)

| Правило | Сценарий | Тест | Результат |
| --- | --- | --- | --- |
| Цена ≥ 0 | `0.00`, 1 шт. | `test_quote_accepts_zero_price` | Контроль, `300.00` |
| Нулевая цена при предельной степени Decimal | `0E+MAX_EMAX`, 1 шт. | `test_quote_accepts_zero_at_decimal_exponent_limit` | RED → GREEN, `300.00` |
| Цена ≥ 0 | `-0.01` | `test_quote_rejects_invalid_price[negative]` | Контроль, `ValueError` |
| Не более двух знаков | `1.001`, `1.230` | `test_quote_rejects_invalid_price[three-decimal-places]`, `[third-place-is-zero]` | RED → GREEN, `ValueError` |
| Числовая цена | `invalid` | `test_quote_rejects_invalid_price[nonnumeric]` | RED → GREEN, `ValueError` |
| Конечная цена | `NaN`, `Infinity`, `-Infinity` | `test_quote_rejects_invalid_price[nan]`, `[positive-infinity]`, `[negative-infinity]` | Первые два RED → GREEN, последний контроль, `ValueError` |
| Строго положительное целое количество | `0`, `-1`, `1.5`, `2.0`, `True` | `test_quote_rejects_invalid_quantity[zero]`, `[negative]`, `[fractional]`, `[integral-float]`, `[bool]` | RED → GREEN, `ValueError` |
| Округление до копеек | `1.005` | `test_money_rounds_half_a_kopeck_up` | Контроль, `1.01` |
| Ноль при предельной степени Decimal | `±0E+MAX_EMAX` | `test_money_preserves_signed_zero_at_decimal_exponent_limit[positive]`, `[negative]` | RED → GREEN, `0.00` и `-0.00` |
| Точность округления и расчёта | Перенос `9.995` в `10.00`, крупный заказ со скидкой, обычный заказ с `prec=5` | `test_money_preserves_carry_with_low_decimal_precision`, `test_quote_preserves_kopecks_on_large_amount`, `test_quote_does_not_lose_kopecks_with_low_decimal_precision` | RED → GREEN, копейки сохранены |
| Порядок округления | Скидка `0.005` от `0.05` | `test_quote_rounds_discount_before_subtracting_it` | Контроль, `300.04` |
| Пустой и неизвестный купоны | `""` на 01.01.2027, `OTHER` | `test_quote_accepts_empty_coupon_after_sale_expires`, `test_quote_rejects_unknown_coupon` | Контроль `400.00`, RED → GREEN для `OTHER` |
| Срок `SALE10` включителен | 31.12.2026 и 01.01.2027 | `test_quote_accepts_sale_on_last_valid_day`, `test_quote_rejects_sale_after_expiration` | Контроль `390.00`, RED → GREEN с `ValueError` на следующий день |
| Доставка от `5000.00` | `4999.99`, `5000.00`, `5000.01` без скидки | `test_quote_shipping_threshold[below]`, `[at]`, `[above]` | Контроль `5299.99`, RED → GREEN `5000.00`, контроль `5000.01` |
| Порог применяется после скидки | `5500.00`, `5555.56`, `5555.57` с `SALE10` | `test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]`, `[net-at-threshold]`, `[net-above-threshold]` | RED → GREEN `5250.00`, контроли `5000.00` и `5000.01` |
| Порог после скидки при количестве 2 | Цена за единицу `2777.77`, `2777.78`, `2777.79`; `SALE10` на 31.12.2026 | `test_quote_shipping_threshold_for_two_discounted_units[net-one-kopeck-below]`, `[net-at-threshold]`, `[net-above-threshold]` | Добавлены после аудита, `5299.99`, `5000.00` и `5000.02` |
| Исторический заказ | `ORD-0731`, `5000.00` с `SALE10` | `test_quote_shipping_uses_discounted_subtotal[ORD-0731]` | Контроль, `4800.00` |

### Оплата · [tests/test_payments.py](tests/test_payments.py)

| Правило | Сценарий | Тест | Результат |
| --- | --- | --- | --- |
| Допустимое количество для оплаты | `0`, `-1`, `1.5`, `True` | `test_pay_rejects_invalid_quantity[zero]`, `[negative]`, `[fractional]`, `[bool]` | RED → GREEN, `ValueError` |
| Положительная конечная сумма платежа | Ноль, отрицательная, нечисло, `NaN`, `±Infinity` | `test_pay_rejects_invalid_amount[zero]`, `[negative]`, `[nonnumeric]`, `[nan]`, `[positive-infinity]`, `[negative-infinity]` | RED → GREEN, `ValueError` |
| Остаток | Запрос 6 из 5 и 2 из 3 | `test_pay_rejects_insufficient_stock`, `test_pay_charges_order_when_stock_is_sufficient` | Контроли, отклонение и успешное списание |
| Повтор оплаченного заказа | Первый платёж исчерпывает остаток | `test_pay_repeats_paid_order_when_stock_is_empty` | RED → GREEN, оба вызова дают `True`, шлюз вызван один раз |
| Одновременные запросы одного заказа | Два запроса на единственную единицу остатка | `test_pay_charges_overlapping_requests_for_one_order_once` | RED → GREEN, оба вызова дают `True`, шлюз вызван один раз, остаток `0` |
| Сбой и повтор платежа | `RuntimeError` от шлюза, затем успех с тем же ID | `test_pay_preserves_state_on_gateway_failure_and_can_retry` | RED → GREEN, состояние сохранено при сбое, покупка завершена при повторе |
| Одновременные запросы разных заказов | Два ID на единицу остатка | `test_pay_serializes_requests_for_last_unit[different-orders]` | Добавлен после аудита, `True` и `ValueError`, один вызов шлюза, остаток `0` |
| Одновременный повтор после ошибки шлюза | Повтор приходит, пока первая попытка ещё выполняется | `test_pay_serializes_requests_for_last_unit[retry-after-gateway-failure]` | Добавлен после аудита, `RuntimeError` и `True`, два вызова шлюза, одно списание остатка |

## Разбор дефектов по коду

На исходной реализации проверки расчёта дали `14 failed, 12 passed`, проверки оплаты — `12 failed, 2 passed`. После переноса два дополнительных дефекта подтвердили ещё четыре падения. Ниже для каждой проверки приведена команда, которую запускали до и после исправления с теми же ожиданиями. RED завершался с кодом `1`, GREEN — с кодом `0`.

### Цена и количество

Исходный [checkout.py](https://github.com/MrGAN12009/shopengine-tdd/blob/98f8205991fd32a1742616b7ccc277b4296f6a8e/checkout.py#L7-L11) проверял знак цены и сразу умножал её на количество. Цена с лишними десятичными знаками доходила до округления, а нечисловое значение, `NaN` и положительная бесконечность приводили к `InvalidOperation` на разных этапах.

В [pricing.py](shopengine/pricing.py) цена сначала проходит разбор и проверку конечности в `_finite_decimal`. Ошибка разбора переводится в `ValueError`. Затем до умножения проверяются знак, количество десятичных знаков и количество товара.

```python
unit_price = _finite_decimal(price, "price")
if unit_price < 0:
    raise ValueError("price must be nonnegative")
if unit_price.as_tuple().exponent < -2:
    raise ValueError("price must have at most two decimal places")
_validate_quantity(quantity)
```

```bash
python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_invalid_price
python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_invalid_quantity
```

- **Цена.** RED `5 failed, 2 passed`. `[three-decimal-places]` и `[third-place-is-zero]` дали `DID NOT RAISE ValueError`. У `[nonnumeric]` возникла `decimal.ConversionSyntax` внутри `InvalidOperation`, у `[nan]` — `InvalidOperation` при сравнении, у `[positive-infinity]` — при округлении. GREEN `7 passed`.
- **Количество.** RED `5 failed`. `[zero]`, `[negative]` и `[bool]` принимались. `[fractional]` и `[integral-float]` дали `TypeError` при умножении `Decimal` на `float`. После проверки положительного `int` с исключением `bool` — `5 passed`.

### Код и срок купона

Исходная проверка распознавала `SALE10` только по имени. `OTHER` получал цену без скидки, а `SALE10` продолжал снижать сумму после окончания акции. В [pricing.py](shopengine/pricing.py) обе проверки выполняются до расчёта скидки.

```python
if coupon not in ("", _SALE_CODE):
    raise ValueError("unknown coupon")
if coupon == _SALE_CODE and today > _SALE_LAST_DAY:
    raise ValueError("expired coupon")
```

```bash
python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_unknown_coupon
python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_sale_after_expiration
```

Оба прогона дали `1 failed` с `DID NOT RAISE ValueError`, после исправлений — по `1 passed`. Контроли подтвердили скидку 31.12.2026 и возможность заказа без купона 01.01.2027.

### Бесплатная доставка

В исходном условии было две независимые ошибки. Строгое сравнение начисляло доставку на самом пороге, а `subtotal` содержал сумму до скидки.

```diff
- shipping = Decimal("0.00") if subtotal > 5000 else Decimal("300.00")
+ shipping = _ZERO if net >= _FREE_SHIPPING_THRESHOLD else _SHIPPING_FEE
```

```bash
python -m pytest -q --tb=short 'tests/test_pricing.py::test_quote_shipping_threshold[at]'
python -m pytest -q --tb=short \
  'tests/test_pricing.py::test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]'
```

| Сценарий | Фактический результат RED | Результат с исправлением |
| --- | --- | --- |
| 5 000 ₽ без купона | 5 300 ₽ (`1 failed`) | 5 000 ₽ (`1 passed`) |
| 5 500 ₽ с `SALE10` | 4 950 ₽ (`1 failed`) | 5 250 ₽ (`1 passed`) |

Во втором сценарии скидка 550 ₽ уменьшает сумму до 4 950 ₽. После скидки сумма ниже порога, поэтому добавляются 300 ₽ доставки.

### Валидация нового платежа

Исходный [Store.pay](https://github.com/MrGAN12009/shopengine-tdd/blob/98f8205991fd32a1742616b7ccc277b4296f6a8e/checkout.py#L21-L27) проверял только `quantity > self.stock`. Поэтому, например, отрицательное количество и нулевая сумма доходили до шлюза. В [payments.py](shopengine/payments.py) до проверки остатка и обращения к шлюзу действуют общая проверка количества и проверка суммы.

```python
_validate_quantity(quantity)
if _finite_decimal(total, "total") <= 0:
    raise ValueError("total must be positive")
```

```bash
python -m pytest -q --tb=short tests/test_payments.py::test_pay_rejects_invalid_quantity
python -m pytest -q --tb=short tests/test_payments.py::test_pay_rejects_invalid_amount
```

В RED все 4 параметра количества и все 6 параметров суммы дали `DID NOT RAISE ValueError`. В GREEN тесты дали `4 passed` и `6 passed`. При отклонении нового заказа `charge` не вызван, `stock` остаётся равным `5`, а `paid` содержит только `EARLIER-A` и `EARLIER-B`.

### Повтор оплаченного заказа и исключение шлюза

Изначально `pay` записывал заказ в `paid`, но не проверял это множество при повторе. Если первая оплата исчерпывала запас, вторая завершалась `ValueError: out of stock`. Теперь проверка `if order_id in self.paid: return True` выполняется до проверки остатка. Два последовательных запроса дают `True`, при этом шлюз вызывается один раз и запас остаётся нулевым.

При исключении шлюза остаток уменьшался, потому что списание происходило до `charge`. Перестановка сохраняет остаток и оплаченные заказы, пока шлюз не сообщил об успехе.

```diff
- self.stock -= quantity
  gateway.charge(order_id, total)
+ self.stock -= quantity
  self.paid.add(order_id)
```

```bash
python -m pytest -q --tb=short tests/test_payments.py::test_pay_repeats_paid_order_when_stock_is_empty
python -m pytest -q --tb=short tests/test_payments.py::test_pay_preserves_state_on_gateway_failure_and_can_retry
```

- **Повтор оплаченного заказа.** RED `1 failed`, исключение `ValueError: out of stock` на втором запросе. GREEN `1 passed`.
- **Сбой шлюза.** RED `1 failed`, `assert 3 == 5` для остатка после ошибки. GREEN `1 passed`. Шлюз получил `charge("NEW", Decimal("12.34"))`, а `pay` пробросил тот же экземпляр `RuntimeError`. Остаток `5` и ранее оплаченные ID сохранились. При успешном повторе с теми же аргументами запас уменьшился до `3`, в `paid` появился `NEW`. Шлюз подменялся через `Mock`.

### Дополнительные дефекты, найденные после переноса

**Точность Decimal.** При `prec=3` результат округления `9.995 → 10.00` требовал четырёх цифр, и `quantize` выбрасывал `InvalidOperation`. Та же ошибка возникла у крупного заказа и обычного заказа с `prec=5`. В [pricing.py](shopengine/pricing.py) локальные контексты дают достаточно цифр для произведения, скидки и округления до копеек. Команда дала `3 failed` с `decimal.InvalidOperation` на этапе округления, после исправления — `3 passed`.

```bash
python -m pytest -q --tb=short \
  tests/test_pricing.py::test_money_preserves_carry_with_low_decimal_precision \
  tests/test_pricing.py::test_quote_preserves_kopecks_on_large_amount \
  tests/test_pricing.py::test_quote_does_not_lose_kopecks_with_low_decimal_precision
```

**Одновременная оплата.** Два запроса одного заказа успевали проверить остаток до первого списания. Фактический RED — `1 failed`, остаток `−1` вместо `0`. В [payments.py](shopengine/payments.py) блокировка одного `Store` охватывает проверки, вызов шлюза и обновление состояния. GREEN дал `1 passed`. Оба запроса вернули `True`, шлюз вызван один раз.

```bash
python -m pytest -q --tb=short tests/test_payments.py::test_pay_charges_overlapping_requests_for_one_order_once
```

### Контроль порядка округления

Округление `ROUND_HALF_UP` применяется к сумме товаров, скидке и итоговой сумме. При цене `0.05` скидка `0.005` округляется до `0.01`, итог — `0.05 − 0.01 + 300.00 = 300.04`. Округление только итоговой суммы превращало бы `300.045` в `300.05`. Тест `test_quote_rounds_discount_before_subtracting_it` прошёл на исходной реализации и фиксирует этот порядок.

### Ноль с предельным показателем степени Decimal

Расширенный аудит нашёл регрессию в расчёте точности. Число `Decimal(f"0E+{MAX_EMAX}")` равно нулю, но его `adjusted()` отражает предельный показатель степени. Прибавление запаса к этому показателю выводило `context.prec` за допустимый предел. Исходный `checkout.py` из `98f8205` возвращал `300.00` в `quote` и сохранял знак нуля в `money`.

```bash
python -m pytest -q --tb=short \
  tests/test_pricing.py::test_quote_accepts_zero_at_decimal_exponent_limit \
  tests/test_pricing.py::test_money_preserves_signed_zero_at_decimal_exponent_limit
```

RED дал `3 failed` с `ValueError: valid range for prec is [1, MAX_PREC]`. `quote` теперь нормализует нулевую цену после проверки десятичных знаков. `money` округляет ноль напрямую, без увеличения точности, с сохранением двух знаков и знака самого числа. GREEN на той же команде дал `3 passed`.

## Сверка CSV

Независимый расчёт по ставке, сроку купона и дате каждой из 1000 записей нашёл одно расхождение. `ORD-0731` от 01.12.2026, цена `5000.00`, количество `1`, купон `SALE10`. Записано `4500.00`, ожидается `4800.00`. Расчёт `5000.00 − ROUND_HALF_UP(5000.00 × 0.10) = 4500.00`. Эта сумма ниже порога, поэтому прибавляется `300.00` доставки.

Исходная `quote` уже возвращала `4800.00` для `ORD-0731`, поскольку её строгое сравнение суммы до скидки тоже приводило к платной доставке при `5000.00`. Строка стала контролем. При цене `5500.00` на ту же дату исходная `quote` возвращала `4950.00` вместо `5250.00`. Это подтверждённый RED `test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]`.

Эта команда воспроизводит независимую сверку из корня проекта.

```bash
python - <<'PY'
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def rounded(amount):
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


with open("data/orders.csv", newline="", encoding="utf-8") as source:
    rows = list(csv.DictReader(source))

differences = []
for row in rows:
    price = Decimal(row["price"])
    quantity = int(row["quantity"])
    coupon = row["coupon"]
    order_date = date.fromisoformat(row["date"])
    assert price.is_finite() and price >= 0 and price.as_tuple().exponent >= -2
    assert quantity > 0 and coupon in ("", "SALE10")
    subtotal = rounded(price * quantity)
    discount = Decimal("0.00")
    if coupon == "SALE10":
        assert order_date <= date(2026, 12, 31)
        discount = rounded(subtotal * Decimal("0.10"))
    net = subtotal - discount
    shipping = Decimal("300.00") if net < Decimal("5000.00") else Decimal("0.00")
    expected = rounded(net + shipping)
    recorded = Decimal(row["recorded_total"])
    if expected != recorded:
        differences.append((row["order_id"], recorded, expected))

print(f"rows={len(rows)}, mismatches={len(differences)}")
for order_id, recorded, expected in differences:
    print(f"{order_id}: recorded={recorded}, expected={expected}")
PY
```

```text
rows=1000, mismatches=1
ORD-0731: recorded=4500.00, expected=4800.00
```

## Намеренные регрессии

Каждая поломка применена к отдельной временной копии финального проекта. До изменения адресный тест прошёл (`exit 0`), после изменения упал на проверке контракта (`exit 1`, `1 failed`). Перед каждым запуском pytest отдельная команда из временной копии сверяла `__file__` модуля `checkout` и проверяемого модуля `shopengine` с путями внутри этой копии.

| Поломка в копии | ID для `python -m pytest -q '<ID>'` | Фактическое падение |
| --- | --- | --- |
| В `pricing.py` заменить `net >= _FREE_SHIPPING_THRESHOLD` на `net > _FREE_SHIPPING_THRESHOLD`. | `tests/test_pricing.py::test_quote_shipping_threshold[at]` | `5300.00` вместо `5000.00` |
| В `pricing.py` сравнить `subtotal` с порогом вместо `net`. | `tests/test_pricing.py::test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]` | `4950.00` вместо `5250.00` |
| В `pricing.py` заменить условие проверки срока `SALE10` на `if False:`. | `tests/test_pricing.py::test_quote_rejects_sale_after_expiration` | `DID NOT RAISE ValueError` |
| В `payments.py` убрать проверку `order_id in self.paid` вместе с её `return True`. | `tests/test_payments.py::test_pay_repeats_paid_order_when_stock_is_empty` | `ValueError: out of stock` на втором запросе |
| В `payments.py` перенести `self.stock -= quantity` перед `gateway.charge(order_id, total)`. | `tests/test_payments.py::test_pay_preserves_state_on_gateway_failure_and_can_retry` | После исключения `stock == 3`, ожидалось `5` |

### Проверки, добавленные после аудита

Три сценария расчёта проверяют порог доставки после умножения цены на количество и применения `SALE10`. Два сценария оплаты проверяют конкуренцию разных заказов и повтор того же заказа после ошибки шлюза. Адресный прогон на исправленной реализации дал `3 passed` для расчёта и `2 passed` для оплаты.

```bash
python -m pytest -q tests/test_pricing.py::test_quote_shipping_threshold_for_two_discounted_units
python -m pytest -q tests/test_payments.py::test_pay_serializes_requests_for_last_unit
```

В отдельных временных копиях строгий порог у нового случая `[net-at-threshold]` дал `5300.00` вместо `5000.00`, а проверка по сумме до скидки у `[net-one-kopeck-below]` дала `4999.99` вместо `5299.99`. В тестах оплаты обёртка реальной блокировки отмечает попытку захвата занятого `Lock`. При снятии блокировки ни один тест не получил этот сигнал, результат — `2 failed`. Перед проверками подтверждено, что модули импортировались из временных копий.

## Совместимость и итоговая проверка

- До переноса из `checkout.py` и сразу после него команда `python -m pytest -q` дала `43 passed`. После дополнительных циклов было `47 passed`, после первых проверок аудита — `52 passed`. С проверками нуля на границе `Decimal` pytest 9.2.0 на обеих версиях Python дал `55 passed`.
- `python -m pytest --collect-only -q` собирает 3 исходных сценария, 35 сценариев расчёта и 17 сценариев оплаты из 28 тестовых функций. [Независимые прогоны аудита](SECURITY_REPORT.md#расширенные-независимые-проверки) идут отдельно от pytest.
- На обеих версиях `python checkout.py` напечатала `Checkout demo: 2300.00`. Импорты `money`, `quote` и `Store` из `checkout` возвращают те же объекты, что и импорты из пакета. Для вызова `quote` без даты сохранена исходная дата по умолчанию `2026-12-01`.
- `git diff --check` завершилась с кодом `0`. Хеши `tests/test_baseline.py`, `requirements.txt` и `data/orders.csv` совпадают с исходными.
- Перед коммитом реализации `git status --short` показала изменения в `README.md` и `checkout.py`, новые `TDD_REPORT.md`, `shopengine/`, `tests/test_payments.py` и `tests/test_pricing.py`.

## Расширенная проверка покрытия и тестов

Coverage.py 7.18.0 на Python 3.12.12 измерил **78 из 78 исполняемых строк и 22 из 22 ветвей** в пакете `shopengine` при прогоне pytest. Если включить `checkout.py`, результат pytest составил 81 из 82 строк и 23 из 24 ветвей. Отдельный `python checkout.py` покрыл путь демонстрационного запуска. Корректность расчёта и допустимые переходы состояния проверяются отдельно в [аудите](SECURITY_REPORT.md).

Временное окружение для проверки создаётся по инструкции в README. Coverage.py нужен только для этого измерения.

```bash
python -m pip install coverage==7.18.0
export COVERAGE_FILE="$(mktemp -d)/.coverage"
python -m coverage run --branch --source=shopengine,checkout -m pytest -q
python -m coverage report -m
python -m coverage run --append --branch --source=shopengine,checkout checkout.py
python -m coverage report -m
```

Кроме пяти поломок из задания, проверены ещё 12 изменений правил, по одному на временную копию. После сверки путей импорта адресный тест в каждой копии падал с кодом `1`. На исправленном проекте все перечисленные тесты прошли. Для воспроизведения укажите нужный ID после `python -m pytest -q` в соответствующей копии.

<details>
<summary>Двенадцать дополнительных поломок и фактические падения</summary>

| Изменение во временной копии | Адресный тест | Что произошло |
| --- | --- | --- |
| Заменить `ROUND_HALF_UP` на `ROUND_HALF_EVEN` | `tests/test_pricing.py::test_money_rounds_half_a_kopeck_up` | `1.00` вместо `1.01` |
| Убрать округление скидки перед вычитанием | `tests/test_pricing.py::test_quote_rounds_discount_before_subtracting_it` | `300.05` вместо `300.04` |
| Отклонить купон при `today >= _SALE_LAST_DAY` | `tests/test_pricing.py::test_quote_accepts_sale_on_last_valid_day` | `ValueError: expired coupon` 31.12.2026 |
| Увеличить скидку с 10% до 11% | `tests/test_pricing.py::test_quote_accepts_sale_on_last_valid_day` | `389.00` вместо `390.00` |
| Увеличить доставку с `300.00` до `300.01` | `tests/test_pricing.py::test_quote_accepts_zero_price` | `300.01` вместо `300.00` |
| Убрать проверку десятичных знаков цены | `tests/test_pricing.py::test_quote_rejects_invalid_price[third-place-is-zero]` | `DID NOT RAISE ValueError` для `1.230` |
| Убрать исключение `bool` из допустимых количеств | `tests/test_pricing.py::test_quote_rejects_invalid_quantity[bool]` | `DID NOT RAISE ValueError` для `True` |
| Проверять сумму платежа через `< 0` вместо `<= 0` | `tests/test_payments.py::test_pay_rejects_invalid_amount[zero]` | `DID NOT RAISE ValueError` для нуля |
| Отклонить покупку при `quantity >= self.stock` | `tests/test_payments.py::test_pay_repeats_paid_order_when_stock_is_empty` | `ValueError: out of stock` на первом платеже |
| Записывать заказ в `paid` до `charge` | `tests/test_payments.py::test_pay_preserves_state_on_gateway_failure_and_can_retry` | После сбоя в `paid` появился `NEW` |
| Убрать запись заказа в `paid` | `tests/test_payments.py::test_pay_charges_order_when_stock_is_sufficient` | После успеха `paid` осталось пустым |
| Убрать проверку остатка | `tests/test_payments.py::test_pay_rejects_insufficient_stock` | `DID NOT RAISE ValueError` для запроса 6 единиц из 5 |

</details>

## Коммиты

Коммиты были отложены до завершения проверок. `f79cc6e` содержит реализацию и тесты, `8c3e56c` добавил разбор дефектов. Изменения сделаны локально на `feat/artemch`, исходный `main` — `98f8205991fd32a1742616b7ccc277b4296f6a8e`. Push не выполнялся.
