# ShopEngine — TDD_REPORT.md

## 1. Резюме и область проверки

Учебный кейс: финансовые расхождения интернет-магазина. Проверены `README.md`, `checkout.py`, `tests/test_baseline.py`, `data/orders.csv`. Платежи имитируются Mock, реальных транзакций нет. Источник требований — README, а не текущий код.

Исходный репозиторий: [MrGAN12009/shopengine-tdd](https://github.com/MrGAN12009/shopengine-tdd). Исходный tree: `98f8205991fd32a1742616b7ccc277b4296f6a8e`.

| Показатель | RED | GREEN |
|---|---:|---:|
| Новые сценарии | 12 PASS / 29 FAIL | 41 PASS |
| Baseline | 3 PASS | 3 PASS |
| Всего | 15 PASS / 29 FAIL | 44 PASS |

10 групп нарушений (BUG-10 разбит на два самостоятельных сценария). Историческое расхождение в CSV: 300 ₽; его тест уже проходил до исправлений.

## 2. Дефекты и матрица границ

| ID | Нарушенное требование | checkout.py RED → GREEN | Сценарий и ожидаемый результат | Статус |
|---|---|---|---|---|
| BUG-01 | Только положительное целое число, исключая bool. | 7–11 → 7–9, 21 | 0, −1, Decimal(1.5), 1.0, True, False → ValueError. | GREEN |
| BUG-02 | Конечная неотрицательная цена, недопустимый ввод → ValueError. | 8–11 → 11–18, 22–24 | NaN, Infinity, −Infinity, некорректная строка → ValueError. | GREEN |
| BUG-03 | Не более двух знаков после запятой. | 8–11 → 25–26 | 100.123 → ValueError, а не округление входа. | GREEN |
| BUG-04 | Только пустой код или SALE10; остальные → ValueError. | 12 → 27–28 | UNKNOWN → ValueError. | GREEN |
| BUG-05 | SALE10 действует до 31.12.2026 включительно. | 7, 12 → 27–28 | 01.01.2027 → ValueError. | GREEN |
| BUG-06 | Доставка бесплатна при сумме после скидки ≥ 5000 ₽. | 14 → 31–32 | 5500 с SALE10 → 5250.00; 5555.55 с SALE10 → 5299.99. | GREEN |
| BUG-07 | При ровно 5000 ₽ после скидки доставка бесплатна. | 14 → 32 | 5000 без скидки → 5000.00. | GREEN |
| BUG-08 | Только положительное целое количество; при отказе нет изменения остатка, paid и вызова шлюза. | 21–25 → 7–9, 42–44 | 0, −1, Decimal(1.5), 1.0, True, False → ValueError, состояние и шлюз неизменны. | GREEN |
| BUG-09 | Сумма положительная и конечная; отказ без побочных эффектов. | 21–25 → 11–18, 45–47 | 0, −1, NaN, ±Infinity → ValueError, состояние и шлюз неизменны. | GREEN |
| BUG-10A | Повтор оплаченного ID возвращает True без списания и вызова шлюза. | 21–27 → 39–41 | Повтор заказа A при остатке 3 и при остатке 0 → True, состояние и число вызовов не меняются. | GREEN |
| BUG-10B | При исключении шлюза stock и paid неизменны. | 24–26 → 48–50 | RuntimeError имитатора → то же исключение, stock=4, paid={previous}, один вызов шлюза. | GREEN |

Контрольные позитивные и граничные сценарии: цена 0 → 300.00; −1 → ValueError; доставка при 4999.99 → 5299.99, 5000.01 → 5000.01; 5555.56 с SALE10 → 5000.00; округление скидки на 100.05 → итог 390.04; SALE10 31.12.2026 → 1200.00 при цене 1000; пустой код 01.01.2027 → 1300.00; недостаток остатка → отказ без вызова шлюза; точный остаток → успех и stock=0; ORD-0731 → 4800.00. Три baseline-теста также сохранены.

## 3. Доказательства RED → GREEN по каждому дефекту

Фактические запуски полного набора: `python -m pytest -q --tb=short --color=no` (RED), `python -m pytest -q --color=no` (GREEN). Ниже дословные строки FAILED из полного RED-лога и число прошедших параметров в GREEN (все 41 новых теста прошли). Команды с `::` приведены для изолированного воспроизведения; отдельный запуск каждой группы не требуется для подтверждения полного прогона. Полные логи: [RED](audit/pytest-red.txt), [GREEN](audit/pytest-green.txt).

### BUG-01. Количество в корзине

**Дефект:** Только положительное целое число, исключая bool. 0, −1, Decimal(1.5), 1.0, True, False → ValueError.

**RED.** Тест: [`tests/test_business_contract.py::test_bug01_quote_invalid_quantity`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug01_quote_invalid_quantity
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug01_quote_invalid_quantity[zero] - Failed: DID NOT RAISE <class 'ValueError'>
FAILED tests/test_business_contract.py::test_bug01_quote_invalid_quantity[negative] - Failed: DID NOT RAISE <class 'ValueError'>
FAILED tests/test_business_contract.py::test_bug01_quote_invalid_quantity[fractional] - Failed: DID NOT RAISE <class 'ValueError'>
FAILED tests/test_business_contract.py::test_bug01_quote_invalid_quantity[float] - TypeError: unsupported operand type(s) for *: 'decimal.Decimal' and 'float'
FAILED tests/test_business_contract.py::test_bug01_quote_invalid_quantity[true] - Failed: DID NOT RAISE <class 'ValueError'>
FAILED tests/test_business_contract.py::test_bug01_quote_invalid_quantity[false] - Failed: DID NOT RAISE <class 'ValueError'>
```

**Причина и исправление (GREEN):** Количество не проверялось перед умножением; возможен неверный итог или TypeError. Вызов общей проверки `_validate_quantity()` до расчёта.

**GREEN:** 6/6 параметров PASS (в составе полного прогона 44 passed). До исправления: 6 FAIL, 0 PASS.

### BUG-02. Конечность и формат цены

**Дефект:** Конечная неотрицательная цена, недопустимый ввод → ValueError. NaN, Infinity, −Infinity, некорректная строка → ValueError.

**RED.** Тест: [`tests/test_business_contract.py::test_bug02_quote_invalid_price`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug02_quote_invalid_price
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug02_quote_invalid_price[nan] - decimal.InvalidOperation: [<class 'decimal.InvalidOperation'>]
FAILED tests/test_business_contract.py::test_bug02_quote_invalid_price[infinity] - decimal.InvalidOperation: [<class 'decimal.InvalidOperation'>]
FAILED tests/test_business_contract.py::test_bug02_quote_invalid_price[malformed] - decimal.InvalidOperation: [<class 'decimal.ConversionSyntax'>]
```

**Причина и исправление (GREEN):** Преобразование и арифметика могли выдавать InvalidOperation вместо ValueError. Нормализация ошибок Decimal и проверка is_finite(); сохранена проверка отрицательной цены. −Infinity уже отклонялся в RED.

**GREEN:** 4/4 параметров PASS (в составе полного прогона 44 passed). До исправления: 3 FAIL, 1 PASS.

### BUG-03. Точность цены

**Дефект:** Не более двух знаков после запятой. 100.123 → ValueError, а не округление входа.

**RED.** Тест: [`tests/test_business_contract.py::test_bug03_quote_price_precision`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug03_quote_price_precision
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug03_quote_price_precision - Failed: DID NOT RAISE <class 'ValueError'>
```

**Причина и исправление (GREEN):** Недопустимая точность скрывалась округлением суммы. Проверка exponent до расчёта.

**GREEN:** 1/1 параметров PASS (в составе полного прогона 44 passed). До исправления: 1 FAIL, 0 PASS.

### BUG-04. Неизвестный промокод

**Дефект:** Только пустой код или SALE10; остальные → ValueError. UNKNOWN → ValueError.

**RED.** Тест: [`tests/test_business_contract.py::test_bug04_unknown_coupon`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug04_unknown_coupon
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug04_unknown_coupon - Failed: DID NOT RAISE <class 'ValueError'>
```

**Причина и исправление (GREEN):** Неизвестный код трактовался как отсутствие скидки. Явный список допустимых кодов.

**GREEN:** 1/1 параметров PASS (в составе полного прогона 44 passed). До исправления: 1 FAIL, 0 PASS.

### BUG-05. Срок промокода

**Дефект:** SALE10 действует до 31.12.2026 включительно. 01.01.2027 → ValueError.

**RED.** Тест: [`tests/test_business_contract.py::test_bug05_expired_coupon`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug05_expired_coupon
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug05_expired_coupon - Failed: DID NOT RAISE <class 'ValueError'>
```

**Причина и исправление (GREEN):** Дата не использовалась; необоснованная скидка 10%. Проверка today > date(2026, 12, 31).

**GREEN:** 1/1 параметров PASS (в составе полного прогона 44 passed). До исправления: 1 FAIL, 0 PASS.

### BUG-06. База расчёта доставки

**Дефект:** Доставка бесплатна при сумме после скидки ≥ 5000 ₽. 5500 с SALE10 → 5250.00; 5555.55 с SALE10 → 5299.99.

**RED.** Тест: [`tests/test_business_contract.py::test_bug06_shipping_uses_discounted_subtotal`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug06_shipping_uses_discounted_subtotal
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug06_shipping_uses_discounted_subtotal[5500-5250.00] - AssertionError: assert Decimal('4950.00') == Decimal('5250.00')
FAILED tests/test_business_contract.py::test_bug06_shipping_uses_discounted_subtotal[5555.55-5299.99] - AssertionError: assert Decimal('4999.99') == Decimal('5299.99')
```

**Причина и исправление (GREEN):** Порог применялся к subtotal; недополучение 300 ₽ на каждом таком заказе. Порог применяется к net.

**GREEN:** 2/2 параметров PASS (в составе полного прогона 44 passed). До исправления: 2 FAIL, 0 PASS.

### BUG-07. Граница бесплатной доставки

**Дефект:** При ровно 5000 ₽ после скидки доставка бесплатна. 5000 без скидки → 5000.00.

**RED.** Тест: [`tests/test_business_contract.py::test_bug07_shipping_exact_threshold`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug07_shipping_exact_threshold
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug07_shipping_exact_threshold - AssertionError: assert Decimal('5300.00') == Decimal('5000.00')
```

**Причина и исправление (GREEN):** Строгое > вместо ≥; лишние 300 ₽ клиенту. Условие net >= Decimal("5000").

**GREEN:** 1/1 параметров PASS (в составе полного прогона 44 passed). До исправления: 1 FAIL, 0 PASS.

### BUG-08. Количество при оплате

**Дефект:** Только положительное целое количество; при отказе нет изменения остатка, paid и вызова шлюза. 0, −1, Decimal(1.5), 1.0, True, False → ValueError, состояние и шлюз неизменны.

**RED.** Тест: [`tests/test_business_contract.py::test_bug08_payment_invalid_quantity`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug08_payment_invalid_quantity
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug08_payment_invalid_quantity[zero] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug08_payment_invalid_quantity[negative] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug08_payment_invalid_quantity[fractional] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug08_payment_invalid_quantity[float] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug08_payment_invalid_quantity[true] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug08_payment_invalid_quantity[false] - AssertionError: Rejected payment changed state or called gateway
```

**Причина и исправление (GREEN):** Проверялось лишь превышение остатка; отрицательное количество увеличивало запас. Общая проверка количества перед любыми побочными эффектами.

**GREEN:** 6/6 параметров PASS (в составе полного прогона 44 passed). До исправления: 6 FAIL, 0 PASS.

### BUG-09. Сумма платежа

**Дефект:** Сумма положительная и конечная; отказ без побочных эффектов. 0, −1, NaN, ±Infinity → ValueError, состояние и шлюз неизменны.

**RED.** Тест: [`tests/test_business_contract.py::test_bug09_payment_invalid_total`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug09_payment_invalid_total
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug09_payment_invalid_total[zero] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug09_payment_invalid_total[negative] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug09_payment_invalid_total[nan] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug09_payment_invalid_total[infinity] - AssertionError: Rejected payment changed state or called gateway
FAILED tests/test_business_contract.py::test_bug09_payment_invalid_total[negative_infinity] - AssertionError: Rejected payment changed state or called gateway
```

**Причина и исправление (GREEN):** Шлюз получал недопустимую сумму без проверки. Преобразование в конечный Decimal и проверка > 0 до вызова шлюза.

**GREEN:** 5/5 параметров PASS (в составе полного прогона 44 passed). До исправления: 5 FAIL, 0 PASS.

### BUG-10A. Идемпотентность оплаты

**Дефект:** Повтор оплаченного ID возвращает True без списания и вызова шлюза. Повтор заказа A при остатке 3 и при остатке 0 → True, состояние и число вызовов не меняются.

**RED.** Тест: [`tests/test_business_contract.py::test_bug10a_payment_idempotency`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug10a_payment_idempotency
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug10a_payment_idempotency[stock_remaining] - AssertionError: Repeated payment changed state or called gateway again
FAILED tests/test_business_contract.py::test_bug10a_payment_idempotency[stock_exhausted] - ValueError: out of stock
```

**Причина и исправление (GREEN):** Множество paid не проверялось; повтор списывал остаток или ошибочно отклонялся. Ранний возврат True для оплаченного ID до проверки остатка.

**GREEN:** 2/2 параметров PASS (в составе полного прогона 44 passed). До исправления: 2 FAIL, 0 PASS.

### BUG-10B. Атомарность локального состояния

**Дефект:** При исключении шлюза stock и paid неизменны. RuntimeError имитатора → то же исключение, stock=4, paid={previous}, один вызов шлюза.

**RED.** Тест: [`tests/test_business_contract.py::test_bug10b_gateway_exception_atomicity`](tests/test_business_contract.py). Команда для изолированного воспроизведения в обеих версиях:

```bash
python -m pytest -q --tb=short --color=no tests/test_business_contract.py::test_bug10b_gateway_exception_atomicity
```

Фактический фрагмент полного RED-прогона:

```text
FAILED tests/test_business_contract.py::test_bug10b_gateway_exception_atomicity - AssertionError: Gateway failure changed state
```

**Причина и исправление (GREEN):** Остаток уменьшался до вызова шлюза. Перенос изменения stock и paid после успешного возврата gateway.charge().

**GREEN:** 1/1 параметров PASS (в составе полного прогона 44 passed). До исправления: 1 FAIL, 0 PASS.

## 4. REFACTOR

Отдельный рефакторинг после GREEN не выполнялся: изменения минимальны, правила валидации уже вынесены в `_validate_quantity()` и `_finite_decimal()` при исправлении. Это устраняет дублирование между quote и pay; такое выделение было частью GREEN, а не отдельным поведениенейтральным коммитом. Дополнительное переписывание архитектуры не нужно для данного контракта.

## 5. Регрессия

Python 3.13.5, pytest 9.0.2. Исходный контракт, CSV, baseline и новые тесты не менялись между RED и GREEN.

Фактический вывод GREEN:

```text
Python 3.13.5
pytest 9.0.2
$ python -m pytest -q tests/test_business_contract.py --color=no
.........................................                                [100%]
41 passed in 0.09s
$ python -m pytest -q tests/test_baseline.py --color=no
...                                                                      [100%]
3 passed in 0.04s
$ python -m pytest -q --color=no
............................................                             [100%]
44 passed in 0.09s
```

Повторный полный запуск перед формированием отчёта:

```text
............................................                             [100%]
44 passed in 0.09s
```

Повторный RED на исходном коде: `29 failed, 15 passed in 0.25s` (exit 1); GREEN exit 0. Тесты не помечались xfail, не отключались и их ожидания не подгонялись.

## 6. Бонус: независимый финансовый пересчёт

Команда: `python audit/reconcile_orders.py`. Алгоритм использует Decimal, ROUND_HALF_UP и правила README, не импортирует checkout. Для каждого из 1000 уникальных ID вычислены subtotal, discount, net, shipping, expected_total; delta = recorded_total − expected_total.

| Показатель | Значение |
|---|---:|
| Заказов | 1000 |
| Совпадений | 999 |
| Расхождений | 1 |
| Ожидаемая сумма | 863840.00 ₽ |
| Записанная сумма | 863540.00 ₽ |
| Разница | −300.00 ₽ |

**ORD-0731:** 01.12.2026, цена 5000, количество 1, SALE10. Скидка 500, net 4500, доставка 300, итог 4800.00 вместо записанных 4500.00. Историческое расхождение соответствует отсутствию платы за доставку; конкретная историческая реализация неизвестна. Текущий исходный код уже возвращает 4800.00 для этого заказа (условие subtotal > 5000 ложно), поэтому тест `test_historical_ord_0731` был GREEN до исправления и остался GREEN. Для воспроизведения актуальных ошибок использованы BUG-06 и BUG-07.

Проверка quote против независимого эталона по всем 1000 строкам после исправления: 1000/1000 совпадений. Это не отменяет историческую ошибку и не доказывает отсутствия других дефектов. Данные синтетические; выводы о фактических потерях реального бизнеса не делаются.

Материалы: [алгоритм](audit/reconcile_orders.py), [все результаты](audit/reconciled_orders.csv), [сводка](audit/reconciliation-summary.txt), [историческая регрессия](audit/pytest-historical.txt), [сверка GREEN](audit/green-historical-check.txt).

## 7. Коммиты и сдача

- RED: [26de864](https://github.com/khuzink/shopengine-tdd/commit/26de8644e818c32c62dbd61fed7a1e93e2c36bbf) — тесты и независимая сверка.
- GREEN: [efbea88](https://github.com/khuzink/shopengine-tdd/commit/efbea88c50d0bf4d9d4ce56216cea41a2df828d4) — точечные исправления и логи.
- Отчёт добавляется отдельным коммитом документации.

Коммиты опубликованы в форке `khuzink/shopengine-tdd` на основе оригинальной истории Git. Ветка: `tdd/business-contract`. Ссылки выше ведут на опубликованные коммиты.

## 8. Ограничения и остаточные риски

Фиксированная дата по умолчанию в quote сохранена из симулятора; для проверки реального срока передавать фактическую дату. Порядок операций защищает локальное состояние при исключении имитируемого шлюза, но не гарантирует транзакционность распределённой оплаты, конкурентную идемпотентность или возврат средств при неопределённом результате внешнего платежа. Контракт не задаёт предел денежных величин или отдельное поведение при возвращённом шлюзом False. Такие случаи не заявлены как проверенные.
