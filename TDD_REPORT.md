# TDD Report — ShopEngine

Ветка: `tdd/team`. Исходные тесты не изменялись, ожидаемые результаты в них не подгонялись под код.
Все дефекты найдены через цикл **RED → минимальный фикс → GREEN → рефакторинг**.
Каждый цикл зафиксирован двумя коммитами: тест (RED) и исправление (GREEN).

Команды запуска:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe data_audit.py
```

Итог: **57 passed** (3 исходных + 54 новых), исторические данные не изменялись.

---

## 0. Baseline (до изменений)

```text
$ .\.venv\Scripts\python.exe -m pytest -q
...                                                                      [100%]
3 passed in 0.05s
```

Исходная ветка `main` не изменялась; работа велась в `tdd/team`.

---

## 1. Матрица границ и негативных сценариев

| Область | Вход | Правило | Ожидание | Статус до фикса |
|---|---|---|---|---|
| Цена | `-0.001` | цена неотрицательна | `ValueError` | уже работало |
| Цена | `NaN`, `Infinity` | цена конечна | `ValueError` | падало `InvalidOperation` |
| Цена | `1.005`, `10.999` | не более 2 знаков | `ValueError` | молча округлялось |
| Цена | `abc`, `None`, `object()` | цена — число | `ValueError` | падало `InvalidOperation` |
| Цена | `0` | неотрицательная | `300.00` (только доставка) | работало |
| Количество | `0`, `-1` | строго положительное | `ValueError` | считалось |
| Количество | `2.5`, `Decimal("2.5")`, `"2"` | целое число | `ValueError` | `TypeError`/считалось |
| Количество | `True`, `False` | bool не целое | `ValueError` | считалось как 1/0 |
| Купон | `""` | без скидки | сумма без скидки | работало |
| Купон | `BOGUS`, `sale10`, `" "` | неизвестный код | `ValueError` | молча без скидки |
| Купон | `SALE10`, дата `2027-01-01` | срок до 31.12.2026 | `ValueError` | скидка применялась |
| Купон | `SALE10`, дата `2026-12-31` | последний день включительно | скидка | работало |
| Округление | `100.05`, `SALE10` | HALF_UP до копеек | `390.04` | работало |
| Доставка | net `4999.99` | платная | `+300` | работало |
| Доставка | net `5000.00` | бесплатная при `>= 5000` | без доставки | брало `+300` |
| Доставка | `5555.56` + SALE10 → net `5000.00` | порог `>= 5000` | без доставки, `5000.00` | работало после D4 |
| Доставка | subtotal `5100`, скидка 510 | порог по net (4590) | `+300` = `4890` | доставка не бралась |
| Оплата | повтор оплаченного `order_id` | идемпотентность | `True`, один charge | списывало дважды |
| Оплата | количество `0`, `-1`, `2.5`, `True`, `"2"` | положительное целое | `ValueError` | меняло склад |
| Оплата | остаток меньше количества | достаточно остатка | `ValueError` | работало |
| Оплата | количество ровно равно остатку | достаточно остатка | успех, склад `0` | работало |
| Оплата | total `0`, `<0`, `NaN`, `Inf`, `abc`, `None` | положительная конечная сумма | `ValueError` | charge вызывался |
| Оплата | исключение шлюза | атомарность | склад и `paid` без изменений | склад уменьшался |
| Оплата | успешная оплата | списание и учёт | склад −qty, `paid += id` | работало |

---

## 2. Дефекты

### D1. Цена: конечность, числовой тип и масштаб

- **Правило.** Цена неотрицательна, конечна и имеет не более двух знаков после запятой; недопустимое значение → `ValueError`.
- **Тест.** `tests/test_checkout.py::test_quote_rejects_non_finite_or_overprecise_price`, `::test_quote_rejects_non_numeric_price` (параметризация: `NaN`, `Infinity`, `-Infinity`, `1.005`, `10.999`, `-0.001`, `abc`, `None`, `object()`).
- **RED.** `7 failed, 2 passed`:

```text
price = 'NaN'
>       if price < 0:
E       decimal.InvalidOperation: [<class 'decimal.InvalidOperation'>]

price = '1.005'
>       with pytest.raises(ValueError):
E       Failed: DID NOT RAISE ValueError
```

- **Причина.** `Decimal(str(price))` не проверялся на `is_finite()`; `NaN` ронял сравнение, `Infinity` — `quantize`. Масштаб вообще не проверялся, `1.005` округлялось до `1.01` вместо ошибки.
- **Исправление.** Хелпер `_decimal()` конвертирует с перехватом `InvalidOperation`/`ValueError` и проверяет `is_finite()`; `_price()` дополнительно сравнивает цену с `quantize(CENT)` и отклоняет более двух знаков.
- **GREEN.** `12 passed`.
- **Регрессия.** Все исходные тесты + последующие 40 тестов остаются зелёными.
- **Коммиты.** `cc4acf6` (RED) → `e910e2b` (GREEN).

### D2. Количество в `quote`: положительное целое, bool не целое

- **Правило.** Количество — строго положительное целое число; `bool` не считается целым; иначе `ValueError`.
- **Тест.** `test_quote_rejects_invalid_quantity` (параметризация `0, -1, 2.5, Decimal("2.5"), "2", True, False`), `test_quote_accepts_positive_integer_quantity`.
- **RED.** `7 failed, 10 passed`:

```text
quantity = 0
E       Failed: DID NOT RAISE ValueError
quantity = 2.5
E       TypeError: unsupported operand type(s) for *: 'decimal.Decimal' and 'float'
```

- **Причина.** В `quote` не было валидации количества: `0`, отрицательные и `bool` проходили в расчёт, дробные и строки падали `TypeError` вместо `ValueError`.
- **Исправление.** `_quantity()` проверяет `isinstance(value, int)`, исключает `bool` и требует `value > 0`.
- **GREEN.** `20 passed`.
- **Регрессия.** Заказ `quote("1000", 2)` по-прежнему `2300.00`.
- **Коммиты.** `d30f795` (RED) → `e8ebc81` (GREEN).

### D3. Купоны: неизвестный и просроченный код

- **Правило.** Пустой код — без скидки; `SALE10` действует до 31.12.2026 включительно; неизвестный или просроченный код → `ValueError`.
- **Тест.** `test_quote_rejects_unknown_coupon` (`BOGUS`, `sale10`, `SALE-10`, `" "`), `test_quote_rejects_expired_sale10`, `test_quote_accepts_sale10_on_last_valid_day`, `test_quote_empty_coupon_has_no_discount`, `test_quote_discount_rounds_half_up_to_kopecks`.
- **RED.** `5 failed, 20 passed`:

```text
coupon = 'BOGUS'
E       Failed: DID NOT RAISE ValueError

def test_quote_rejects_expired_sale10():
E       Failed: DID NOT RAISE ValueError
```

- **Причина.** Скидка была тернарным выражением `coupon == "SALE10"`, поэтому любой другой код молча игнорировался, а дата `today` не использовалась вовсе.
- **Исправление.** `_discount()`: пустой код → `0.00`, не `SALE10` → `ValueError`, `today > 2026-12-31` → `ValueError`.
- **GREEN.** `28 passed`.
- **Регрессия.** Скидка `10%` и округление `100.05 → 10.01` сохранены.
- **Коммиты.** `018771d` (RED) → `71dd8d7` (GREEN).

### D4. Бесплатная доставка: порог по сумме после скидки, `>= 5000`

- **Правило.** Доставка 300 ₽; бесплатна, если сумма **после скидки** `>= 5000`; итог = net + доставка.
- **Тест.** `test_shipping_free_at_exactly_5000`, `test_shipping_charged_when_discount_drops_net_below_threshold`, `test_shipping_threshold_uses_net_sum_not_subtotal`, `test_shipping_charged_just_below_threshold`.
- **RED.** `2 failed, 27 passed`:

```text
assert Decimal('5300.00') == Decimal('5000.00')
assert Decimal('4590.00') == Decimal('4890.00')
```

- **Причина.** Проверялось `subtotal > 5000` вместо `net >= 5000`: строгий порог терял ровно 5000, а скидка не учитывалась при решении о доставке (именно этот дефект виден в `ORD-0731`).
- **Исправление.** `shipping = 0 if net >= FREE_SHIPPING_FROM else SHIPPING_FEE`.
- **GREEN.** `32 passed`.
- **Регрессия.** `quote("1000", 2) == 2300.00`, `quote("1000", 2, "SALE10") == 2100.00`.
- **Коммиты.** `11cec4d` (RED) → `64f880a` (GREEN).

### D5. Повторная оплата: идемпотентность

- **Правило.** Повтор успешно оплаченного `order_id` возвращает `True` без повторного списания и вызова шлюза.
- **Тест.** `test_repeat_payment_returns_true_without_recharging`.
- **RED.** `1 failed, 29 passed`:

```text
E       AssertionError: Expected 'charge' to be called once. Called 2 times.
Calls: [call('A', Decimal('2300.00')), call('A', Decimal('2300.00'))]
```

- **Причина.** Множество `paid` заполнялось, но никогда не проверялось в начале `pay`.
- **Исправление.** Ранний выход `if order_id in self.paid: return True` до валидации и любых изменений.
- **GREEN.** `33 passed`.
- **Регрессия.** Первая оплата по-прежнему списывает остаток и вызывает шлюз ровно один раз.
- **Коммиты.** `99840dc` (RED) → `d92c111` (GREEN).

### D6. Количество при оплате: положительное целое до любых эффектов

- **Правило.** Количество при оплате — положительное целое; недопустимое значение → `ValueError`, склад и `paid` не меняются.
- **Тест.** `test_pay_rejects_invalid_quantity` (`0, -1, 2.5, Decimal("2.5"), True, "2"`), `test_pay_rejects_out_of_stock_without_charging`, `test_successful_payment_deducts_stock_once`.
- **RED.** `6 failed, 32 passed`:

```text
quantity = 0
E       Failed: DID NOT RAISE ValueError
quantity = -1
E       Failed: DID NOT RAISE ValueError
quantity = True
E       Failed: DID NOT RAISE ValueError
quantity = '2'
E       TypeError: '>' not supported between instances of 'str' and 'int'
```

- **Причина.** `pay` сравнивал количество с остатком без валидации: `0` и `True` проходили, `-1` увеличивал склад, дробное оставляло дробный остаток.
- **Исправление.** Общий `_quantity()` вызывается сразу после проверки идемпотентности, до проверки остатка и вызова шлюза.
- **GREEN.** `41 passed`.
- **Регрессия.** Недостаток остатка (`6` при `stock=5`) даёт `ValueError` без charge.
- **Коммиты.** `20d7ffe` (RED) → `3d1923c` (GREEN).

### D7. Сумма оплаты: положительная и конечная

- **Правило.** Сумма оплаты положительная и конечная; иначе `ValueError` без побочных эффектов.
- **Тест.** `test_pay_rejects_invalid_total` (`0, -0.01, NaN, Infinity, -Infinity, "abc", None`).
- **RED.** `7 failed, 38 passed` — все случаи `DID NOT RAISE ValueError`, шлюз вызывался с `NaN`/строкой.
- **Причина.** `total` передавался в `gateway.charge` без проверки; `Mock` принимал любое значение.
- **Исправление.** `total = _decimal(total, "total")`, затем `if total <= 0: raise ValueError`.
- **GREEN.** `48 passed`.
- **Регрессия.** Успешная оплата `Decimal("2300.00")` проходит и списывает остаток.
- **Коммиты.** `08215ae` (RED) → `412712c` (GREEN).

### D8. Атомарность при исключении шлюза

- **Правило.** При исключении шлюза остаток и множество оплаченных заказов не изменяются.
- **Тест.** `test_gateway_failure_leaves_store_unchanged`, `test_retry_after_gateway_failure_charges_once` (mock `side_effect`).
- **RED.** `2 failed, 45 passed`:

```text
assert store.stock == 5
E       assert 3 == 5

assert store.stock == 3
E       assert 1 == 3
```

- **Причина.** `self.stock -= quantity` выполнялся **до** `gateway.charge`; исключение оставляло склад уже списанным, а повторная оплата списывала второй раз.
- **Исправление.** Сначала `gateway.charge`, затем мутация склада и `paid`. При исключении побочных эффектов нет.
- **GREEN.** `50 passed`.
- **Регрессия.** Повтор после сбоя проходит успешно и списывает остаток ровно один раз.
- **Коммиты.** `f9c6975` (RED) → `943d4e5` (GREEN).

### Рефакторинг

После GREEN вынесены константы `SALE10_RATE`, `FREE_SHIPPING_FROM`, `SHIPPING_FEE` и добавлен пропуск строки между методами `Store`; поведение не менялось. Коммит `035f5dd`.

Дополнительно закрыты границы: net ровно `5000` после скидки, цена `0`, оплата ровно всего остатка. Коммит `fe00ac6`; итог — `57 passed`.

---

## 3. Проверка качества тестов (мутации)

Сила тестов проверена временной порчей бизнес-правил. После каждой мутации код восстановлен, мутации в репозитории не остались.

| Мутация | Обнаружившие тесты | Результат |
|---|---|---|
| `net >= FREE_SHIPPING_FROM` → `net > FREE_SHIPPING_FROM` | `test_shipping_free_at_exactly_5000`, `test_shipping_free_when_net_after_discount_is_exactly_5000` | `2 failed, 55 passed` |
| `SALE10_RATE = 0.10` → `0.09` | скидки, порог, `ORD-0731`, сверка всех 1000 строк | `8 failed, 49 passed` |
| `quantity > self.stock` → `quantity >= self.stock` | `test_pay_exactly_all_remaining_stock` | `1 failed, 56 passed` |

После восстановления исходного кода: **`57 passed`**.

---

## 4. Бонус: аудит 1000 исторических заказов

- **Инструмент.** `data_audit.py` — независимый пересчёт по контракту, **не импортирует** `quote`; своя реализация Decimal/ROUND_HALF_UP, купона и порога доставки.
- **Метод.** Для каждой строки `data/orders.csv`: `subtotal = price × quantity`, скидка `SALE10` только при дате `<= 2026-12-31`, доставка 300 если `net < 5000`, итог округляется HALF_UP до копеек. Сравнение с `recorded_total`.
- **Результат.**

```text
checked=1000 matched=999 mismatched=1
ORD-0731: recorded=4500.00 expected=4800.00 reason=shipping was waived because the
free-shipping threshold was checked against the pre-discount subtotal instead of the net sum
```

- **Расхождение.**
  - ID: **ORD-0731**
  - Данные: `price=5000`, `quantity=1`, `coupon=SALE10`, `date=2026-12-01`, `recorded_total=4500.00`
  - Пересчёт: subtotal `5000.00`, скидка `500.00`, net `4500.00`; net `< 5000` → доставка `300.00` → **ожидаемо `4800.00`**.
  - Причина: в момент формирования записи бесплатная доставка определялась по сумме до скидки (`subtotal >= 5000`), а не по net. Это тот же дефект D4; записанный итог занижен на 300 ₽.
- **Регрессионный тест.**
  - `tests/test_orders.py::test_ord_0731_regression_uses_net_sum_for_free_shipping` — `quote("5000", 1, "SALE10") == 4800.00`.
  - `::test_quote_agrees_with_independent_recompute_for_all_historical_rows` — `quote` совпадает с независимым пересчётом на всех 1000 строках.
  - `::test_audit_scans_all_rows_and_flags_only_known_discrepancy` — аудит проверяет 1000 строк, фиксирует 999 совпадений и ровно одно известное расхождение `ORD-0731`.
- **Коммит.** `f8c9df1`. Файл `data/orders.csv` не изменялся.

---

## 5. Коммиты

| Коммит | Содержание |
|---|---|
| `cc4acf6` | RED: границы цены |
| `e910e2b` | GREEN: валидация цены |
| `d30f795` | RED: границы количества в `quote` |
| `e8ebc81` | GREEN: валидация количества в `quote` |
| `018771d` | RED: купоны и срок |
| `71dd8d7` | GREEN: неизвестный/просроченный купон |
| `11cec4d` | RED: порог бесплатной доставки |
| `64f880a` | GREEN: порог по net, `>= 5000` |
| `99840dc` | RED: идемпотентность оплаты |
| `d92c111` | GREEN: ранний выход для оплаченного заказа |
| `20d7ffe` | RED: количество при оплате |
| `3d1923c` | GREEN: валидация количества при оплате |
| `08215ae` | RED: сумма оплаты |
| `412712c` | GREEN: положительная конечная сумма |
| `f9c6975` | RED: атомарность при сбое шлюза |
| `943d4e5` | GREEN: charge до мутации склада |
| `f8c9df1` | Бонус: независимый аудит данных + регрессия `ORD-0731` |
| `035f5dd` | Рефакторинг: именованные константы |
| `fe00ac6` | Границы: ровно 5000 после скидки, цена 0, оплата ровно остатка |

Исходные ожидания `tests/test_baseline.py` не изменялись; все три исходных теста проходят.

---

## 6. Приложение: diff GREEN-коммитов

Полные изменения доступны через `git show <commit> -- checkout.py`; ниже — ключевые hunks.

### D1 — `e910e2b`

```diff
+def _decimal(value, field):
+    try:
+        number = Decimal(str(value))
+    except (InvalidOperation, ValueError):
+        raise ValueError(f"invalid {field}") from None
+    if not number.is_finite():
+        raise ValueError(f"invalid {field}")
+    return number
+
+def _price(value):
+    price = _decimal(value, "price")
+    if price < 0:
+        raise ValueError("negative price")
+    if price != price.quantize(CENT):
+        raise ValueError("price must have at most two decimals")
+    return price
```

### D2 — `e8ebc81`

```diff
+def _quantity(value):
+    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
+        raise ValueError("quantity must be a positive integer")
+    return value
+
 def quote(price, quantity, coupon="", today=date(2026,12,1)):
     price = _price(price)
+    quantity = _quantity(quantity)
```

### D3 — `71dd8d7`

```diff
+def _discount(subtotal, coupon, today):
+    if coupon == "":
+        return Decimal("0.00")
+    if coupon != "SALE10":
+        raise ValueError("unknown coupon")
+    if today > SALE10_LAST_DAY:
+        raise ValueError("coupon expired")
+    return money(subtotal * Decimal("0.10"))
+
 def quote(...):
-    discount = money(subtotal * Decimal("0.10")) if coupon == "SALE10" else Decimal("0.00")
+    discount = _discount(subtotal, coupon, today)
```

### D4 — `64f880a`

```diff
-    shipping = Decimal("0.00") if subtotal > 5000 else Decimal("300.00")
+    shipping = Decimal("0.00") if net >= 5000 else Decimal("300.00")
```

### D5 — `d92c111`

```diff
     def pay(self, order_id, quantity, total, gateway):
+        if order_id in self.paid:
+            return True
         if quantity > self.stock:
```

### D6 — `3d1923c`

```diff
     def pay(self, order_id, quantity, total, gateway):
+        quantity = _quantity(quantity)
         if quantity > self.stock:
```

### D7 — `412712c`

```diff
     def pay(self, order_id, quantity, total, gateway):
+        total = _decimal(total, "total")
+        if total <= 0:
+            raise ValueError("total must be positive")
         if quantity > self.stock:
```

### D8 — `943d4e5`

```diff
         if quantity > self.stock:
             raise ValueError("out of stock")
-        self.stock -= quantity
         gateway.charge(order_id, total)
+        self.stock -= quantity
         self.paid.add(order_id)
```

### R1 — `49fc821`

```diff
+        self._lock = threading.Lock()
 
     def pay(self, order_id, quantity, total, gateway):
-        if order_id in self.paid:
-            return True
-        ...
-        gateway.charge(order_id, total)
-        self.stock -= quantity
-        self.paid.add(order_id)
-        return True
+        with self._lock:
+            if order_id in self.paid:
+                return True
+            ...
+            gateway.charge(order_id, total)
+            self.stock -= quantity
+            self.paid.add(order_id)
+            return True
```

