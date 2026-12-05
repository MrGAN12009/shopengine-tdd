# REPORT — расследование контракта ShopEngine

Дата: 2026-12-05  
Ветка: `tdd/contract-matrix`  
База: `98f8205 Initial ShopEngine challenge with historical orders`  
Python: 3.13.17, pytest из `requirements.txt`

## 1. Итог

Проведён TDD-разбор бизнес-контракта из `README.md`. Найдено и исправлено
7 групп дефектов в `checkout.py`:

1. отсутствие валидации количества в `quote()`;
2. отсутствие валидации цены (конечность, неотрицательность, ≤ 2 знаков);
3. отсутствие проверки срока и неизвестных промокодов;
4. неверная база и граница расчёта бесплатной доставки;
5. отсутствие валидации `quantity`/`total` в `Store.pay()`;
6. отсутствие идемпотентности повторной оплаты;
7. изменение остатка до вызова шлюза без отката при исключении.

Дополнительно пересчитаны 1000 исторических заказов: найдено одно
расхождение — `ORD-0731` (записано `4500.00`, по контракту `4800.00`).

**Итоговый прогон: `58 passed`.**

| Набор | Тестов | Назначение |
|---|---:|---|
| `tests/test_baseline.py` | 3 | исходные тесты проекта |
| `tests/test_contract_matrix.py` | 52 | матрица правил, границ и ошибок |
| `tests/test_selected_rule.py` | 1 | отдельный RED-тест правила доставки |
| `tests/test_orders_bonus.py` | 2 | независимый аудит 1000 исторических заказов |
| **Всего** | **58** | **58 passed** |

Полная матрица сценариев: [`TDD_MATRIX.md`](TDD_MATRIX.md).  
Безопасность: [`SECURITY_REPORT.md`](SECURITY_REPORT.md).

## 2. Методика

1. Правила из `README.md` сопоставлены с `quote()` и `Store.pay()`.
2. Для каждого правила составлена матрица: обычный случай, граница, ошибка,
   комбинация правил, повторное действие.
3. Ожидаемые суммы посчитаны вручную или независимым кодом, без использования
   `quote()` как эталона.
4. Сначала зафиксирован RED: 34 из 52 контрактных тестов падали.
5. Затем реализация минимально исправлена; ожидаемые результаты тестов не
   менялись.
6. После исправлений весь набор — GREEN.

## 3. Дефекты: RED → причина → исправление → GREEN

### D1. Валидация количества в `quote()`

- **Правило:** количество — строго положительное целое; `bool` не считается
  целым; иначе `ValueError`.
- **Тесты:** `test_cart_rejects_invalid_quantity[...]`.
- **RED:**
  - `qty=0` → `DID NOT RAISE`, возвращалось `300.00`;
  - `qty=-1` → `DID NOT RAISE`, возвращалось `-700.00`;
  - `qty=True` → считалось как `1`, возвращалось `1300.00`;
  - `qty=1.5` → `TypeError`, `qty="2"`/`None` → `TypeError`.
- **Причина:** количество не проверялось; `bool` и дробные значения попадали
  в арифметику.
- **Исправление:** `_positive_int()` проверяет `int`, исключает `bool`,
  требует `> 0`.
- **GREEN:** все 7 параметров дают `ValueError`, реализация не меняет
  ожидаемые результаты.

### D2. Валидация цены

- **Правило:** цена неотрицательная, конечная, не более двух знаков после
  запятой; иначе `ValueError`.
- **Тесты:** `test_cart_rejects_invalid_price[...]`.
- **RED:**
  - `price="NaN"` / `"Infinity"` → `decimal.InvalidOperation`;
  - `price="10.001"` → `DID NOT RAISE`, значение молча округлялось;
  - `price="abc"` → `decimal.InvalidOperation`.
- **Причина:** выполнялась только проверка `price < 0`; конечность и масштаб
  не контролировались.
- **Исправление:** `_decimal()` отлавливает ошибки конвертации и требует
  `is_finite()`; дополнительно проверяется нормализованный exponent `>= -2`.
- **GREEN:** `-0.01`, `NaN`, `Infinity`, `-Infinity`, `10.001`, `abc` дают
  `ValueError`.

### D3. Промокоды: срок и неизвестные коды

- **Правило:** `SALE10` действует до 2026-12-31 включительно; пустой код —
  без скидки; неизвестный/просроченный код — `ValueError`.
- **Тесты:** `test_discount_rejects_unknown_or_expired_coupon[...]`.
- **RED:**
  - `SALE20` и `sale10` → `DID NOT RAISE`, скидка не применялась;
  - `SALE10` при `today=2027-01-01` / `2027-12-31` → `DID NOT RAISE`,
    скидка всё равно применялась.
- **Причина:** параметр `today` не использовался; любая строка кроме
  `SALE10` молча трактовалась как «без скидки».
- **Исправление:** добавлена константа `COUPON_DEADLINE`; для `SALE10`
  проверяется `today > 2026-12-31`; неизвестный код вызывает `ValueError`.
- **GREEN:** граница 2026-12-31 включительно проходит, просроченные и
  неизвестные коды падают с `ValueError`.

### D4. База и граница бесплатной доставки

- **Правило:** доставка `300.00`, бесплатна при сумме **после скидки**
  `>= 5000`.
- **Тесты:** `test_selected_rule.py`,
  `test_shipping_is_free_at_exactly_5000_subtotal`,
  `test_shipping_is_charged_when_net_after_discount_is_4999_99`,
  `test_shipping_uses_net_not_gross_subtotal`.
- **RED:**
  - `quote("5100", 1, "SALE10")` → `Decimal('4590.00')` вместо `4890.00`;
  - ровно `5000` без скидки → `5300.00` вместо `5000.00`;
  - валовая `5001` после скидки `4500.90` → доставка ошибочно не добавлялась.
- **Причина:** использовалась валовая `subtotal` и строгое `>`.
- **Исправление:**
  `shipping = 0 if net >= 5000 else 300`.
- **GREEN:** все 5 тестов доставки проходят, включая границу `5000`.

### D5. Валидация оплаты

- **Правило:** `quantity` — положительное целое, `total` — положительная
  конечная сумма; иначе `ValueError` без побочных эффектов.
- **Тесты:** `test_payment_rejects_invalid_quantity_without_side_effects[...]`,
  `test_payment_rejects_invalid_total_without_side_effects[...]`.
- **RED:**
  - `qty=0/-1/True/False` → `DID NOT RAISE`, шлюз вызывался, остаток менялся;
  - `qty=1.5` → остаток становился `3.5`;
  - `total=0/-0.01/NaN/Infinity/-Infinity` → `DID NOT RAISE`, шлюз вызывался.
- **Причина:** `Store.pay()` проверял только `quantity > stock`.
- **Исправление:** те же `_positive_int()` и `_decimal()` + проверка
  `total > 0` до изменения состояния.
- **GREEN:** все некорректные входы дают `ValueError`; `stock`/`paid` не
  меняются, шлюз не вызывается.

### D6. Идемпотентность повторной оплаты

- **Правило:** повтор успешно оплаченного `order_id` возвращает `True` без
  повторного списания и вызова шлюза.
- **Тесты:** `test_payment_repeat_is_idempotent`,
  `test_payment_repeat_works_even_when_stock_is_depleted`.
- **RED:**
  - после первой оплаты `A` второй вызов снова уменьшал остаток
    (`assert 2 == 3`) и вызывал шлюз второй раз;
  - при нулевом остатке повтор падал с `ValueError: out of stock`.
- **Причина:** множество `self.paid` пополнялось, но никогда не проверялось.
- **Исправление:** в начале `pay()` — `if order_id in self.paid: return True`.
- **GREEN:** повтор возвращает `True`, остаток не меняется, шлюз вызывается
  ровно один раз.

### D7. Сбой шлюза: отсутствие отката

- **Правило:** при исключении шлюза остаток и множество оплаченных заказов не
  изменяются.
- **Тесты:** `test_payment_gateway_failure_keeps_state_unchanged`,
  `test_payment_retry_after_gateway_failure_charges_once`.
- **RED:**
  - после `RuntimeError` остаток был `3` вместо `5` (`assert 3 == 5`);
  - повтор после сбоя списывал ещё раз: остаток `1` вместо `3`.
- **Причина:** `self.stock -= quantity` выполнялся до `gateway.charge()`.
- **Исправление:** сначала успешный `gateway.charge()`, затем изменение
  остатка и `paid`.
- **GREEN:** при сбое состояние не меняется; повтор после сбоя списывает
  ровно один раз.

## 4. Итоговый diff `checkout.py`

```diff
-from decimal import Decimal, ROUND_HALF_UP
+from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
 from datetime import date
 
+COUPON_DEADLINE = date(2026, 12, 31)
+
 def money(value):
     return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
 
+def _decimal(value, name):
+    try:
+        result = Decimal(str(value))
+    except (InvalidOperation, TypeError, ValueError):
+        raise ValueError(f"invalid {name}") from None
+    if not result.is_finite():
+        raise ValueError(f"invalid {name}")
+    return result
+
+def _positive_int(value, name):
+    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
+        raise ValueError(f"invalid {name}")
+    return value
+
 def quote(price, quantity, coupon="", today=date(2026,12,1)):
-    price = Decimal(str(price))
+    price = _decimal(price, "price")
     if price < 0:
         raise ValueError("negative price")
+    if price.normalize().as_tuple().exponent < -2:
+        raise ValueError("price has more than two decimals")
+    quantity = _positive_int(quantity, "quantity")
+
     subtotal = money(price * quantity)
-    discount = money(subtotal * Decimal("0.10")) if coupon == "SALE10" else Decimal("0.00")
+    if coupon == "":
+        discount = Decimal("0.00")
+    elif coupon == "SALE10":
+        if today > COUPON_DEADLINE:
+            raise ValueError("expired coupon")
+        discount = money(subtotal * Decimal("0.10"))
+    else:
+        raise ValueError("unknown coupon")
+
     net = subtotal - discount
-    shipping = Decimal("0.00") if subtotal > 5000 else Decimal("300.00")
+    shipping = Decimal("0.00") if net >= 5000 else Decimal("300.00")
     return money(net + shipping)
 
 class Store:
@@
     def pay(self, order_id, quantity, total, gateway):
+        if order_id in self.paid:
+            return True
+        quantity = _positive_int(quantity, "quantity")
+        total = _decimal(total, "total")
+        if total <= 0:
+            raise ValueError("invalid total")
         if quantity > self.stock:
             raise ValueError("out of stock")
-        self.stock -= quantity
         gateway.charge(order_id, total)
+        self.stock -= quantity
         self.paid.add(order_id)
         return True
```

## 5. Бонус: исторические заказы

Независимый пересчёт 1000 строк `data/orders.csv` по контракту (без
использования `quote()` как эталона) выявил **одно** расхождение:

| order_id | price | qty | coupon | date | recorded_total | expected | причина |
|---|---:|---:|---|---|---:|---:|---|
| `ORD-0731` | 5000 | 1 | SALE10 | 2026-12-01 | 4500.00 | **4800.00** | доставка ошибочно признана бесплатной по валовой сумме 5000, хотя после скидки 4500 < 5000 |

Расчёт: `5000.00 − 500.00 = 4500.00`; `4500.00 < 5000`, значит
`+300.00 = 4800.00`.

Регрессионные тесты: `tests/test_orders_bonus.py`.
Исходный CSV не изменялся — расхождение сохранено как историческое
доказательство и проверяется тестом.

## 6. Проверки и воспроизводимость

```bash
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Результат:

```text
..........................................................               [100%]
58 passed in 0.12s
```

Регрессия исходных тестов:

```text
tests/test_baseline.py ...                                               [100%]
3 passed
```

## 7. Коммиты

- `test: add contract matrix, shipping regression and historical order audit`
- `fix: enforce checkout contract and payment idempotency`
- `docs: add investigation and security reports`

## 8. Вывод

Расследование подтвердило, что исходные тесты покрывали только «счастливый
путь». Матрица из 52 контрактных тестов выявила 7 групп дефектов, все они
исправлены минимальными изменениями без подгонки ожидаемых результатов.
Итоговый набор из 58 тестов полностью зелёный; отдельно зафиксировано
историческое расхождение `ORD-0731`.
