# ShopEngine TDD Challenge

## Итог и исходное состояние

Исправлены проверки цены и количества, срок купона, расчёт доставки и обработка оплаты. Набор вырос с 3 до 47 тестов. До исправлений 30 новых сценариев дали RED, ещё 14 прошли как контрольные.

- Исходный `HEAD` — `98f8205991fd32a1742616b7ccc277b4296f6a8e`. Ветка `main` отслеживала `origin/main`, `git status --short` и `git diff --cached --stat` не выводили изменений.
- В исходном `PATH` команды `python` не было. Системная команда `python3` показывала Python 3.15.2, а `python3 -m pytest -q` завершалась с `No module named pytest`. Для проверок создано временное окружение на Python 3.12.12 с pytest 9.2.0 из `requirements.txt`.
- `python -m pytest -q` в чистой копии исходного коммита, извлечённой через `git archive 98f8205991fd32a1742616b7ccc277b4296f6a8e`, дал `3 passed in 0.02s`.
- Первый прогон новых тестов расчёта дал `14 failed, 12 passed`. В оплате 12 сценариев дали RED и 2 прошли сразу. Все падения были в проверках поведения кода.

## Матрица сценариев

В матрице `pricing` означает `tests/test_pricing.py`, `payments` — `tests/test_payments.py`. Сценарий помечен как «контроль», если прошёл при первом запуске. Идентификаторы параметров указаны в квадратных скобках.

| Правило | Сценарий | Тест | Результат |
| --- | --- | --- | --- |
| Цена ≥ 0 | `0.00`, 1 шт. | `pricing::test_quote_accepts_zero_price` | Контроль, `300.00` |
| Цена ≥ 0 | `-0.01` | `pricing::test_quote_rejects_invalid_price[negative]` | Контроль, `ValueError` |
| Не более двух знаков | `1.001`, `1.230` | `pricing::test_quote_rejects_invalid_price[three-decimal-places]`, `[third-place-is-zero]` | RED → GREEN, `ValueError` |
| Числовая цена | `invalid` | `pricing::test_quote_rejects_invalid_price[nonnumeric]` | RED → GREEN, `ValueError` |
| Конечная цена | `NaN`, `Infinity`, `-Infinity` | `pricing::test_quote_rejects_invalid_price[nan]`, `[positive-infinity]`, `[negative-infinity]` | Первые два RED → GREEN, последний контроль, `ValueError` |
| Строго положительное целое количество | `0`, `-1`, `1.5`, `2.0`, `True` | `pricing::test_quote_rejects_invalid_quantity[zero]`, `[negative]`, `[fractional]`, `[integral-float]`, `[bool]` | RED → GREEN, `ValueError` |
| Округление до копеек | `1.005` | `pricing::test_money_rounds_half_a_kopeck_up` | Контроль, `1.01` |
| Точность округления и расчёта | Перенос `9.995` в `10.00`, крупный заказ со скидкой, обычный заказ с `prec=5` | `pricing::test_money_preserves_carry_with_low_decimal_precision`, `pricing::test_quote_preserves_kopecks_on_large_amount`, `pricing::test_quote_does_not_lose_kopecks_with_low_decimal_precision` | RED → GREEN, копейки сохранены |
| Порядок округления | Скидка `0.005` от `0.05` | `pricing::test_quote_rounds_discount_before_subtracting_it` | Контроль, `300.04` |
| Пустой и неизвестный купоны | `""` на 01.01.2027, `OTHER` | `pricing::test_quote_accepts_empty_coupon_after_sale_expires`, `pricing::test_quote_rejects_unknown_coupon` | Контроль `400.00`, RED → GREEN для `OTHER` |
| Срок `SALE10` включителен | 31.12.2026 и 01.01.2027 | `pricing::test_quote_accepts_sale_on_last_valid_day`, `pricing::test_quote_rejects_sale_after_expiration` | Контроль `390.00`, RED → GREEN с `ValueError` на следующий день |
| Доставка от `5000.00` | `4999.99`, `5000.00`, `5000.01` без скидки | `pricing::test_quote_shipping_threshold[below]`, `[at]`, `[above]` | Контроль `5299.99`, RED → GREEN `5000.00`, контроль `5000.01` |
| Порог применяется после скидки | `5500.00`, `5555.56`, `5555.57` с `SALE10` | `pricing::test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]`, `[net-at-threshold]`, `[net-above-threshold]` | RED → GREEN `5250.00`, контроли `5000.00` и `5000.01` |
| Исторический заказ | `ORD-0731`, `5000.00` с `SALE10` | `pricing::test_quote_shipping_uses_discounted_subtotal[ORD-0731]` | Контроль, `4800.00` |
| Допустимое количество для оплаты | `0`, `-1`, `1.5`, `True` | `payments::test_pay_rejects_invalid_quantity[zero]`, `[negative]`, `[fractional]`, `[bool]` | RED → GREEN, `ValueError` |
| Положительная конечная сумма платежа | Ноль, отрицательная, нечисло, `NaN`, `±Infinity` | `payments::test_pay_rejects_invalid_amount[zero]`, `[negative]`, `[nonnumeric]`, `[nan]`, `[positive-infinity]`, `[negative-infinity]` | RED → GREEN, `ValueError` |
| Остаток | Запрос 6 из 5 и 2 из 3 | `payments::test_pay_rejects_insufficient_stock`, `payments::test_pay_charges_order_when_stock_is_sufficient` | Контроли, отклонение и успешное списание |
| Повтор оплаченного заказа | Первый платёж исчерпывает остаток | `payments::test_pay_repeats_paid_order_when_stock_is_empty` | RED → GREEN, оба вызова дают `True`, шлюз вызван один раз |
| Одновременные запросы одного заказа | Два запроса на единственную единицу остатка | `payments::test_pay_charges_overlapping_requests_for_one_order_once` | RED → GREEN, оба вызова дают `True`, шлюз вызван один раз, остаток `0` |
| Сбой и повтор платежа | `RuntimeError` от шлюза, затем успех с тем же ID | `payments::test_pay_preserves_state_on_gateway_failure_and_can_retry` | RED → GREEN, состояние сохранено при сбое, покупка завершена при повторе |

## Наблюдавшиеся циклы RED → GREEN

Для каждой строки команда в таблице выполнялась до исправления и после него. Запуски RED завершились с кодом `1`, соответствующие GREEN — с кодом `0`. Ожидания тестов в ходе исправлений сохранились.

| Команда | Фактический RED и причина | Исправление и GREEN |
| --- | --- | --- |
| `python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_invalid_price` | `5 failed, 2 passed`. `[three-decimal-places]` и `[third-place-is-zero]` дали `DID NOT RAISE ValueError`, поскольку цена округлялась вместе с произведением без проверки точности. У `[nonnumeric]` возникал `decimal.InvalidOperation` при разборе, у `[nan]` — при сравнении, у `[positive-infinity]` — при округлении. | Преобразование ошибки разбора в `ValueError`, проверка конечности до сравнения и проверка десятичного показателя. `7 passed`. |
| `python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_invalid_quantity` | `5 failed`. `[zero]`, `[negative]` и `[bool]` принимались. `[fractional]` и `[integral-float]` приводили к `TypeError` при умножении `Decimal` на `float`. | Проверка типа и знака до умножения. `5 passed`. |
| `python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_unknown_coupon` | `1 failed`, `DID NOT RAISE ValueError`. `OTHER` обрабатывался как отсутствие скидки. | Допускаются пустой код и `SALE10`. `1 passed`. |
| `python -m pytest -q --tb=short tests/test_pricing.py::test_quote_rejects_sale_after_expiration` | `1 failed`, `DID NOT RAISE ValueError`. Расчёт `SALE10` игнорировал дату. | Скидка действует по 31.12.2026 включительно. `1 passed`. |
| `python -m pytest -q --tb=short 'tests/test_pricing.py::test_quote_shipping_threshold[at]'` | `1 failed`, `5300.00` вместо `5000.00` из-за строгого сравнения. | Использован включительный порог `>=`. `1 passed`. |
| `python -m pytest -q --tb=short 'tests/test_pricing.py::test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]'` | `1 failed`, `4950.00` вместо `5250.00`. Порог проверялся по `5500.00` до скидки. | Порог проверяется по `4950.00` после скидки. `1 passed`. |
| `python -m pytest -q --tb=short tests/test_payments.py::test_pay_rejects_invalid_quantity` | `4 failed`, `DID NOT RAISE ValueError` для `[zero]`, `[negative]`, `[fractional]` и `[bool]`. Проверялся только верхний предел количества. | До обращения к шлюзу добавлена проверка положительного целого количества с исключением `bool`. `4 passed`. |
| `python -m pytest -q --tb=short tests/test_payments.py::test_pay_rejects_invalid_amount` | `6 failed`, `DID NOT RAISE ValueError` во всех параметрах. Сумма передавалась шлюзу без проверки. | Добавлена проверка преобразования в `Decimal`, конечности и положительного знака. `6 passed`. |
| `python -m pytest -q --tb=short tests/test_payments.py::test_pay_repeats_paid_order_when_stock_is_empty` | `1 failed`, повтор вызвал `ValueError: out of stock`. Множество `paid` не читалось. | Идентификатор проверяется до валидации нового платежа и остатка. `1 passed`. |
| `python -m pytest -q --tb=short tests/test_payments.py::test_pay_preserves_state_on_gateway_failure_and_can_retry` | `1 failed`, после исключения остаток `3` вместо `5`. Списание было до вызова `charge`. | Списание и запись в `paid` после успешного `charge`. `1 passed`. |

После переноса первичный прогон дал те же `43 passed`. Независимое ревью выявило ещё два дефекта. Для них выполнены отдельные циклы с теми же командами до исправления и после него.

| Команда | Фактический RED и причина | Исправление и GREEN |
| --- | --- | --- |
| `python -m pytest -q --tb=short tests/test_pricing.py::test_money_preserves_carry_with_low_decimal_precision tests/test_pricing.py::test_quote_preserves_kopecks_on_large_amount tests/test_pricing.py::test_quote_does_not_lose_kopecks_with_low_decimal_precision` | `3 failed`. Все три завершились с `decimal.InvalidOperation` при `quantize`. Точности контекста не хватало для переноса разряда, копеек крупного заказа и обычного заказа при `prec=5`. | Локальный контекст даёт достаточную точность для произведения, скидки и округления до копеек. `3 passed`. |
| `python -m pytest -q --tb=short tests/test_payments.py::test_pay_charges_overlapping_requests_for_one_order_once` | `1 failed`, остаток `−1` вместо `0`. Оба запроса прошли проверку до завершения первого списания. | Блокировка на экземпляр `Store` охватывает проверки, вызов шлюза и изменение состояния. `1 passed`. |

### Деньги и состояние оплаты

Сохранён исходный порядок `ROUND_HALF_UP`. Сначала округляется сумма товаров, затем скидка, затем итог после прибавления доставки. Например, скидка `0.05 × 0.10 = 0.005` округляется до `0.01`, и итог составляет `0.05 − 0.01 + 300.00 = 300.04`. При округлении только в конце `300.045` превратилось бы в `300.05`.

Все вызовы шлюза в тестах выполнял `Mock`. При отклонении нового заказа тесты проверили отсутствие вызова `charge`, остаток `5` и множество `{"EARLIER-A", "EARLIER-B"}`. При сбое шлюз получил `charge("NEW", Decimal("12.34"))`, а вызывающий код получил тот же экземпляр `RuntimeError`. Остаток и ранее оплаченные заказы сохранились. Повтор с тем же ID вызвал `charge` с теми же аргументами, уменьшил остаток до `3` и добавил `NEW` в `paid`. Для уже оплаченного заказа при нулевом остатке два запроса дали `True`, а `charge` был вызван один раз.

## Разбор дефектов по коду

Фрагменты со знаком `−` взяты из исходного `checkout.py` на `main`, со знаком `+` — из `shopengine/pricing.py` и `shopengine/payments.py` на `feat/artemch`. Показаны строки, от которых зависело поведение.

### Доставка использовала неверную сумму и исключала сам порог

```diff
- shipping = Decimal("0.00") if subtotal > 5000 else Decimal("300.00")
+ shipping = _ZERO if net >= _FREE_SHIPPING_THRESHOLD else _SHIPPING_FEE
```

`net` — сумма после округлённой скидки. При заказе на 5 000 ₽ оператор `>` ошибочно начислял 300 ₽ доставки. При заказе на 5 500 ₽ с `SALE10` исходное сравнение по `subtotal` пропускало доставку, хотя после скидки оставалось 4 950 ₽. Исправленная формула даёт соответственно 5 000 ₽ и 5 250 ₽. Это проверяют `test_quote_shipping_threshold[at]` и `test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]`.

### Купон проверялся только по имени

```diff
- discount = money(subtotal * Decimal("0.10")) if coupon == "SALE10" else Decimal("0.00")
+ if coupon not in ("", _SALE_CODE):
+     raise ValueError("unknown coupon")
+ if coupon == _SALE_CODE and today > _SALE_LAST_DAY:
+     raise ValueError("expired coupon")
```

Исходная ветка `else` приравнивала `OTHER` к пустому коду, а проверка `coupon == "SALE10"` давала скидку и 1 января 2027 года. Новые проверки отклоняют оба ввода с `ValueError`. После проверки `SALE10` по-прежнему даёт скидку 10%, в том числе в последний день 31 декабря 2026 года. См. тесты `test_quote_rejects_unknown_coupon`, `test_quote_accepts_sale_on_last_valid_day` и `test_quote_rejects_sale_after_expiration`.

### Некорректный ввод доходил до расчёта или шлюза

В `quote` исходный `Decimal(str(price))` пропускал цену `1.001`, а на строке `invalid` выбрасывал `InvalidOperation`. Отрицательное количество и `True` доходили до умножения. Теперь `_finite_decimal` переводит ошибку разбора в `ValueError` и проверяет конечность. В расчёте перед умножением действуют эти проверки.

```python
unit_price = _finite_decimal(price, "price")
if unit_price < 0:
    raise ValueError("price must be nonnegative")
if unit_price.as_tuple().exponent < -2:
    raise ValueError("price must have at most two decimal places")
_validate_quantity(quantity)
```

В исходном `pay` проверка `quantity > self.stock` пропускала, например, отрицательное количество и нулевую сумму. Теперь `pay` вызывает ту же `_validate_quantity`, проверяет `_finite_decimal(total, "total") <= 0` и только затем проверяет остаток. Тесты `test_pay_rejects_invalid_quantity` и `test_pay_rejects_invalid_amount` подтверждают `ValueError`, отсутствие вызова `charge` и сохранение состояния.

### Повтор заказа и сбой шлюза нарушали состояние оплаты

Исходный `pay` записывал заказ в `paid` после шлюза, но не проверял это множество при повторе. Если первый платёж исчерпывал остаток, второй запрос упирался в `ValueError: out of stock`. Теперь внутри блокировки `Store` проверка `if order_id in self.paid: return True` идёт перед валидацией и проверкой остатка. Блокировка сохраняет этот порядок и при двух одновременных запросах.

```diff
- self.stock -= quantity
  gateway.charge(order_id, total)
+ self.stock -= quantity
  self.paid.add(order_id)
```

Раньше при исключении из `charge` остаток уже уменьшался с 5 до 3. Теперь исключение прерывает выполнение до обоих изменений состояния. `test_pay_preserves_state_on_gateway_failure_and_can_retry` проверяет остаток 5, ранее оплаченные заказы, точные аргументы шлюза и успешную повторную попытку с тем же ID.

### Точности контекста `Decimal` не хватало для допустимых сумм

Исходный `quantize` использовал точность текущего контекста. При `prec=3` округление `9.995` завершалось с `InvalidOperation`, поскольку `10.00` требует четырёх цифр. `money` теперь повышает точность локально через `context.prec = max(context.prec, amount.adjusted() + 4)`. Расчёт заказа задаёт достаточную точность перед умножением цены на количество, поэтому сохраняет копейки крупного заказа и обычного заказа при `prec=5`. Эти случаи проверяют `test_money_preserves_carry_with_low_decimal_precision`, `test_quote_preserves_kopecks_on_large_amount` и `test_quote_does_not_lose_kopecks_with_low_decimal_precision`.

## Сверка CSV

Независимый расчёт по ставке, сроку купона и дате каждой из 1000 записей нашёл одно расхождение. `ORD-0731` от 01.12.2026, цена `5000.00`, количество `1`, купон `SALE10`. Записано `4500.00`, ожидается `4800.00`. Расчёт `5000.00 − ROUND_HALF_UP(5000.00 × 0.10) = 4500.00`. Эта сумма ниже порога, поэтому прибавляется `300.00` доставки.

Исходная `quote` уже возвращала `4800.00` для `ORD-0731`, поскольку её строгое сравнение суммы до скидки тоже приводило к платной доставке при `5000.00`. Строка стала контролем. При цене `5500.00` на ту же дату исходная `quote` возвращала `4950.00` вместо `5250.00`. Это подтверждённый RED `test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]`.

Воспроизведение независимой сверки из корня проекта:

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

Каждая поломка применена к отдельной временной копии финального проекта. До изменения адресный тест прошёл (`exit 0`), после изменения упал на проверке контракта (`exit 1`, `1 failed`). Перед обоими прогонами `__file__` модуля `checkout` и проверяемого модуля `shopengine` сверялся с абсолютными путями внутри этой копии. Изменения остались во временных копиях.

| Поломка в копии | ID для `python -m pytest -q '<ID>'` | Фактическое падение |
| --- | --- | --- |
| В `pricing.py` заменить `net >= _FREE_SHIPPING_THRESHOLD` на `net > _FREE_SHIPPING_THRESHOLD`. | `tests/test_pricing.py::test_quote_shipping_threshold[at]` | `5300.00` вместо `5000.00` |
| В `pricing.py` сравнить `subtotal` с порогом вместо `net`. | `tests/test_pricing.py::test_quote_shipping_uses_discounted_subtotal[discount-drops-below-threshold]` | `4950.00` вместо `5250.00` |
| В `pricing.py` заменить условие проверки срока `SALE10` на `if False:`. | `tests/test_pricing.py::test_quote_rejects_sale_after_expiration` | `DID NOT RAISE ValueError` |
| В `payments.py` убрать проверку `order_id in self.paid` вместе с её `return True`. | `tests/test_payments.py::test_pay_repeats_paid_order_when_stock_is_empty` | `ValueError: out of stock` на втором запросе |
| В `payments.py` перенести `self.stock -= quantity` перед `gateway.charge(order_id, total)`. | `tests/test_payments.py::test_pay_preserves_state_on_gateway_failure_and_can_retry` | После исключения `stock == 3`, ожидалось `5` |

## Совместимость и итоговая проверка

- До переноса из `checkout.py` и сразу после него команда `python -m pytest -q` дала `43 passed`. После дополнительных циклов на Python 3.12.12 и 3.10.20 итоговый набор дал `47 passed` с pytest 9.2.0.
- На обеих версиях `python checkout.py` напечатала `Checkout demo: 2300.00`. Импорты `money`, `quote` и `Store` из `checkout` возвращают те же объекты, что и импорты из пакета. Для вызова `quote` без даты сохранена исходная дата по умолчанию `2026-12-01`.
- `git diff --check` завершилась с кодом `0`. Хеши `tests/test_baseline.py`, `requirements.txt` и `data/orders.csv` совпадают с исходными.
- Перед финальным коммитом `git status --short` показала изменения в `README.md` и `checkout.py`, новые `TDD_REPORT.md`, `shopengine/`, `tests/test_payments.py` и `tests/test_pricing.py`.

## Коммиты

Коммиты были отложены до завершения проверок. Реализация сохранена на `feat/artemch` в `f79cc6e`, разбор дефектов по коду добавлен отдельным коммитом документации. На момент создания ветки `HEAD` и `main` указывали на исходный коммит `98f8205991fd32a1742616b7ccc277b4296f6a8e`. Push не выполнялся.
