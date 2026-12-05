# Матрица проверок бизнес-контракта ShopEngine

Этап: **исследование и фиксация гипотез тестами**. Все ожидаемые суммы
посчитаны вручную (цена × количество, скидка, доставка, `ROUND_HALF_UP` до
копеек), а не через сам `quote()`.

> Статусы **FAIL (RED)** в таблицах ниже — это снимок состояния до
> исправлений. После минимальных исправлений все контрактные тесты стали
> GREEN; итоговые результаты и причины описаны в `REPORT.md`.

- Набор тестов: `tests/test_contract_matrix.py`
- Запуск: `.venv\Scripts\python.exe -m pytest -q --tb=line`
- Результат RED-прогона: **34 failed, 21 passed** (в числе passed — 3 исходных
  теста `tests/test_baseline.py`; новых тестов 52: 18 passed / 34 failed)

## 1. Корзина: цена и количество

| ID | Сценарий | Вход | Ожидание | Текущий код | Тест | Статус |
|----|----------|------|----------|-------------|------|--------|
| K1 | Обычный заказ | `price=1000, qty=2` | `2300.00` (2000 + 300) | `2300.00` | `test_cart_regular_order` | PASS |
| K2 | Нулевая цена допустима | `price=0, qty=1` | `300.00` (только доставка) | `300.00` | `test_cart_zero_price_is_allowed` | PASS |
| K3 | Два знака после запятой | `price=25.50, qty=3` | `376.50` (76.50 + 300) | `376.50` | `test_cart_two_decimal_price` | PASS |
| K4 | Минимальное допустимое количество | `price=1000, qty=1` | `1300.00` | `1300.00` | `test_cart_quantity_is_strictly_positive_integer` | PASS |
| K5 | Количество `0` | `qty=0` | `ValueError` | молча `300.00` | `test_cart_rejects_invalid_quantity[0]` | **FAIL (RED)** |
| K6 | Отрицательное количество | `qty=-1` | `ValueError` | молча `-700.00` | `...[ -1 ]` | **FAIL (RED)** |
| K7 | Дробное количество | `qty=1.5` | `ValueError` | `TypeError` | `...[ 1.5 ]` | **FAIL (RED)** |
| K8 | `bool` вместо целого | `qty=True` | `ValueError` | считается `1`, `1300.00` | `...[ True ]` | **FAIL (RED)** |
| K9 | `bool` вместо целого | `qty=False` | `ValueError` | считается `0`, `300.00` | `...[ False ]` | **FAIL (RED)** |
| K10 | Строка вместо целого | `qty="2"` | `ValueError` | `TypeError` | `...[ "2" ]` | **FAIL (RED)** |
| K11 | `None` вместо целого | `qty=None` | `ValueError` | `TypeError` | `...[ None ]` | **FAIL (RED)** |
| K12 | Отрицательная цена | `price=-0.01` | `ValueError` | `ValueError` | `test_cart_rejects_invalid_price[-0.01]` | PASS |
| K13 | `NaN` в цене | `price="NaN"` | `ValueError` | `decimal.InvalidOperation` | `...[ NaN ]` | **FAIL (RED)** |
| K14 | `Infinity` в цене | `price="Infinity"` | `ValueError` | `decimal.InvalidOperation` | `...[ Infinity ]` | **FAIL (RED)** |
| K15 | `-Infinity` в цене | `price="-Infinity"` | `ValueError` | `ValueError` | `...[ -Infinity ]` | PASS |
| K16 | Больше двух знаков в цене | `price=10.001` | `ValueError` | молча округляет до `10.00`, итог `310.00` | `...[ 10.001 ]` | **FAIL (RED)** |
| K17 | Нечисловая цена | `price="abc"` | `ValueError` | `decimal.InvalidOperation` | `...[ abc ]` | **FAIL (RED)** |

**Гипотеза K:** `quote()` не валидирует количество и «финитность»/масштаб цены;
вместо `ValueError` появляются `TypeError`, `InvalidOperation` или молчаливый
неверный расчёт.

## 2. Скидки: SALE10, срок, неизвестные коды, округление

| ID | Сценарий | Вход | Ожидание | Текущий код | Тест | Статус |
|----|----------|------|----------|-------------|------|--------|
| S1 | Пустой купон | `coupon=""` | без скидки, `2300.00` | `2300.00` | `test_discount_empty_coupon_means_no_discount` | PASS |
| S2 | SALE10 | `coupon="SALE10"` | `2100.00` (2000 − 200 + 300) | `2100.00` | `test_discount_sale10_applies_ten_percent` | PASS |
| S3 | Последний день срока | `today=2026-12-31` | скидка, `2100.00` | `2100.00` | `test_discount_sale10_valid_through_2026_12_31` | PASS |
| S4 | До дедлайна | `today=2026-12-01` | скидка, `2100.00` | `2100.00` | `test_discount_sale10_valid_before_deadline` | PASS |
| S5 | Неизвестный код | `coupon="SALE20"` | `ValueError` | молча без скидки, `2300.00` | `test_discount_rejects_unknown_or_expired_coupon[SALE20-today0]` | **FAIL (RED)** |
| S6 | Другой регистр | `coupon="sale10"` | `ValueError` | молча без скидки, `2300.00` | `...[sale10-today1]` | **FAIL (RED)** |
| S7 | Просрочен на 1 день | `coupon="SALE10", today=2027-01-01` | `ValueError` | скидка применяется, `2100.00` | `...[SALE10-today2]` | **FAIL (RED)** |
| S8 | Давно просрочен | `coupon="SALE10", today=2027-12-31` | `ValueError` | скидка применяется, `2100.00` | `...[SALE10-today3]` | **FAIL (RED)** |
| S9 | Округление скидки | `price=333.35, coupon="SALE10"` | `600.01` (33.335 → 33.34) | `600.01` | `test_discount_rounds_half_up_to_kopecks` | PASS |
| S10 | Округление половины копейки | `price=0.05, coupon="SALE10"` | `300.04` (0.005 → 0.01) | `300.04` | `test_discount_rounds_small_half_kopeck_up` | PASS |
| S11 | Скидка на нулевую сумму | `price=0, qty=5, coupon="SALE10"` | `300.00` | `300.00` | `test_discount_on_zero_subtotal_stays_zero` | PASS |

**Гипотеза S:** параметр `today` не используется, срок действия SALE10 не
проверяется; неизвестный/просроченный код не вызывает `ValueError`.
Округление `ROUND_HALF_UP` при этом работает корректно.

## 3. Доставка: порог 5000 и база расчёта

| ID | Сценарий | Вход | Ожидание | Текущий код | Тест | Статус |
|----|----------|------|----------|-------------|------|--------|
| D1 | Ровно 5000 до скидки | `price=5000, qty=1` | бесплатно, `5000.00` | `5300.00` | `test_shipping_is_free_at_exactly_5000_subtotal` | **FAIL (RED)** |
| D2 | Чуть ниже порога | `price=4999.99` | `5299.99` | `5299.99` | `test_shipping_is_charged_below_5000_subtotal` | PASS |
| D3 | После скидки ровно 5000 | `price=5555.56, SALE10` | бесплатно, `5000.00` | `5000.00` | `test_shipping_is_free_when_net_after_discount_equals_5000` | PASS |
| D4 | После скидки 4999.99 | `price=5555.55, SALE10` | `5299.99` | `4999.99` (доставка не добавлена) | `test_shipping_is_charged_when_net_after_discount_is_4999_99` | **FAIL (RED)** |
| D5 | Валовая сумма > 5000, чистая < 5000 | `price=5001, SALE10` | `4800.90` (4500.90 + 300) | `4500.90` | `test_shipping_uses_net_not_gross_subtotal` | **FAIL (RED)** |

**Гипотеза D:** доставка считается по `subtotal` до скидки и по строгому `>`,
а контракт требует `net` после скидки и нестрогого `>=`.

## 4. Оплата: валидация, остаток, идемпотентность, сбой шлюза

Фикстуры: `Store(5)`, `gateway = Mock()`.

| ID | Сценарий | Вход | Ожидание | Текущий код | Тест | Статус |
|----|----------|------|----------|-------------|------|--------|
| O1 | Успешная оплата | `pay("A", 2, 2300.00)` | `True`, stock 3, paid `{A}`, 1 вызов шлюза | совпадает | `test_payment_success` | PASS |
| O2 | Ровно весь остаток | stock 5, `qty=5` | `True`, stock 0 | совпадает | `test_payment_allows_using_exactly_all_stock` | PASS |
| O3 | Недостаточно товара | stock 5, `qty=6` | `ValueError`, состояние не меняется, шлюз не вызван | совпадает | `test_payment_rejects_insufficient_stock_without_side_effects` | PASS |
| O4 | Количество `0` | `qty=0` | `ValueError`, без списания и вызова шлюза | `True`, шлюз вызван, заказ добавлен | `...[0]` | **FAIL (RED)** |
| O5 | Количество `-1` | `qty=-1` | `ValueError`, без изменений | остаток увеличивается, шлюз вызван | `...[-1]` | **FAIL (RED)** |
| O6 | Дробное количество | `qty=1.5` | `ValueError` | stock `3.5`, шлюз вызван | `...[1.5]` | **FAIL (RED)** |
| O7 | `bool` количество | `qty=True` | `ValueError` | как `1`, шлюз вызван | `...[True]` | **FAIL (RED)** |
| O8 | `bool` количество | `qty=False` | `ValueError` | как `0`, шлюз вызван | `...[False]` | **FAIL (RED)** |
| O9 | Строка | `qty="2"` | `ValueError` | `TypeError` | `...["2"]` | **FAIL (RED)** |
| O10 | `None` | `qty=None` | `ValueError` | `TypeError` | `...[None]` | **FAIL (RED)** |
| O11 | Нулевая сумма | `total=0` | `ValueError`, без изменений | `True`, шлюз вызван | `...[bad_total0]` | **FAIL (RED)** |
| O12 | Отрицательная сумма | `total=-0.01` | `ValueError`, без изменений | `True`, шлюз вызван | `...[bad_total1]` | **FAIL (RED)** |
| O13 | `NaN` в сумме | `total=NaN` | `ValueError`, без изменений | `True`, шлюз вызван | `...[bad_total2]` | **FAIL (RED)** |
| O14 | `Infinity` в сумме | `total=Infinity` | `ValueError`, без изменений | `True`, шлюз вызван | `...[bad_total3]` | **FAIL (RED)** |
| O15 | `-Infinity` в сумме | `total=-Infinity` | `ValueError`, без изменений | `True`, шлюз вызван | `...[bad_total4]` | **FAIL (RED)** |
| O16 | Повтор оплаченного заказа | второй `pay("A", ...)` | `True`, без списания и повторного вызова шлюза | списывает остаток и вызывает шлюз снова | `test_payment_repeat_is_idempotent` | **FAIL (RED)** |
| O17 | Повтор при нулевом остатке | после оплаты всего stock, повтор `A` | `True`, stock 0, шлюз один раз | `ValueError: out of stock` | `test_payment_repeat_works_even_when_stock_is_depleted` | **FAIL (RED)** |
| O18 | Исключение шлюза | `gateway.charge` бросает `RuntimeError` | исключение пробрасывается, stock и paid без изменений | stock уменьшен до 3 | `test_payment_gateway_failure_keeps_state_unchanged` | **FAIL (RED)** |
| O19 | Повтор после сбоя шлюза | сбой, затем успешная попытка | после сбоя stock 5, после повтора stock 3, 2 вызова шлюза | после сбоя stock 3, после повтора stock 1 | `test_payment_retry_after_gateway_failure_charges_once` | **FAIL (RED)** |

**Гипотеза O:** `Store.pay()` не валидирует `quantity` и `total`, не проверяет
`self.paid` (идемпотентность), а остаток списывается **до** вызова шлюза, из-за
чего при исключении нет отката.

## Сводка подтверждённых гипотез (RED)

1. **Корзина / ошибки ввода.** Нет проверки количества (положительное целое,
   `bool` не считается) и цены (конечность, ≤ 2 знаков). Вместо `ValueError`
   возможны `TypeError`, `InvalidOperation` или молчаливый неверный расчёт.
2. **Скидки.** `today` игнорируется; срок SALE10 и неизвестные коды не
   проверяются. Округление `ROUND_HALF_UP` корректо.
3. **Доставка.** Используется валовая сумма и `>` вместо чистой суммы после
   скидки и `>=`; бесплатная доставка ошибочно включается/выключается на
   границах.
4. **Оплата.** Нет валидации входа; нет идемпотентности по `order_id`; нет
   отката состояния при сбое шлюза. Некорректный ввод создаёт «оплату» и
   лишние операции.

Реализация на этом этапе **не исправлялась** — зафиксирован RED.
