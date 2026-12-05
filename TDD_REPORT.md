# TDD_REPORT.md — ShopEngine

Дата: 5 декабря 2026 года.

## Результат и границы работы

Выполнены два цикла RED → GREEN: исправлен расчёт бесплатной доставки и сохранение состояния Store при исключении платёжного шлюза. Итоговый прогон второго TDD-цикла: **12 passed in 0.13s**. После размещения отчёта и доказательств в репозитории повторная проверка перед PR также дала **12 passed in 0.21s**. Это подтверждает перечисленные ниже сценарии, но не полное соответствие приложения всему бизнес-контракту.

Источник требований: README.md, раздел «Бизнес-контракт», репозиторий [MrGAN12009/shopengine-tdd](https://github.com/MrGAN12009/shopengine-tdd), исходный commit `98f8205991fd32a1742616b7ccc277b4296f6a8e`.

Среда: Windows, Python 3.12.10, pytest 9.2.0. Зависимости установлены в `work/qa-venv` из requirements.txt. Все вызовы платёжного шлюза имитировались через unittest.mock.Mock; реальных платежей не было.

Новые тесты:

- `tests/test_shipping_contract.py`: 5 параметризованных сценариев, паттерн AAA.
- `tests/test_payment_failure.py`: 4 комбинации параметров, паттерн AAA, Mock и pytest.raises.

Три существующих теста `tests/test_baseline.py` оставлены без изменений. Ожидаемые значения новых тестов между RED и GREEN не менялись. Изменения реализации ограничены условием доставки и порядком вызова шлюза относительно списания остатка. Дополнительного рефакторинга не потребовалось.

## 1. Проверенные правила контракта

| Правило | Доказательство | Объём проверки |
|---|---|---|
| Сумма товаров = цена × количество; итог включает доставку | baseline `test_regular_order`: 1000 × 2 + 300 = 2300 | Один обычный заказ; не все типы и границы |
| SALE10 даёт скидку 10% | baseline `test_coupon`: 2000 − 200 + 300 = 2100; новые сценарии с 5500 и 6000 | Корректный код на допустимой дате; границы срока не проверены |
| При net < 5000 доставка стоит 300 | `below-threshold`: 4999.99 → 5299.99 | Граница снизу без скидки |
| При net = 5000 доставка бесплатна | `at-threshold`: 5000 → 5000 | Точное равенство; ранее RED |
| При net > 5000 доставка бесплатна | `above-threshold`: 5000.01 → 5000.01 | Граница сверху без скидки |
| Порог доставки применяется после скидки | `discount-below-threshold`: 5500 − 550 + 300 = 5250 | Сумма до скидки выше порога, после — ниже; ранее RED |
| После скидки выше порога доставка остаётся бесплатной | `discount-above-threshold`: 6000 − 600 = 5400 | Контрольный сценарий со скидкой |
| Успешная оплата возвращает истинное значение, уменьшает остаток и вызывает шлюз | baseline `test_payment`: stock 5 → 3; charge вызван один раз | Baseline использует truthy assert, не `is True`; добавление в paid при успехе отдельно не утверждается |
| Исключение шлюза не уменьшает stock | Новый тест, quantity=2 и quantity=5 при stock=5 | Частичное и полное списание, обе ветви paid |
| Исключение шлюза не добавляет заказ в paid и сохраняет ранее оплаченные ID | Новый тест, initial_paid пустое или {"B"}; оплачиваемый order_id="A" | Сравнивается всё множество с копией до вызова |

В тесте сбоя дополнительно проверяются точные аргументы единственного вызова charge и распространение того же экземпляра RuntimeError. Неизменность состояния прямо требуется контрактом; распространение исходного исключения — выбранное и сохранённое поведение интерфейса, а не отдельная цитата из README.

## 2. Журнал RED → GREEN: доставка

### 2.1. Исходное состояние

Первый запуск baseline до добавления новых тестов дал `3 passed in 0.09s`. Отдельный файл этого первоначального вывода не сохранялся; прохождение тех же трёх тестов также видно в сохранённых последующих логах RED и GREEN.

### 2.2. Тест до исправления

`test_shipping_uses_net_amount_and_inclusive_threshold` сравнивает фактический результат quote с заранее рассчитанным Decimal. Дата зафиксирована как 2026-12-01, количество равно 1. Ожидаемые суммы не вычисляются через quote.

| ID параметра | price | coupon | expected_total |
|---|---:|---|---:|
| below-threshold | 4999.99 | пустой | 5299.99 |
| at-threshold | 5000.00 | пустой | 5000.00 |
| above-threshold | 5000.01 | пустой | 5000.01 |
| discount-below-threshold | 5500.00 | SALE10 | 5250.00 |
| discount-above-threshold | 6000.00 | SALE10 | 5400.00 |

### 2.3. RED: фактический вывод

Команда из корня скачанного репозитория:

```powershell
& ../qa-venv/Scripts/python.exe -m pytest -v --tb=short -p no:cacheprovider
```

```text
[at-threshold]
tests\test_shipping_contract.py:29: in test_shipping_uses_net_amount_and_inclusive_threshold
    assert actual == expected
E   AssertionError: assert Decimal('5300.00') == Decimal('5000.00')

[discount-below-threshold]
tests\test_shipping_contract.py:29: in test_shipping_uses_net_amount_and_inclusive_threshold
    assert actual == expected
E   AssertionError: assert Decimal('4950.00') == Decimal('5250.00')

2 failed, 6 passed in 0.29s
```

Код выхода: 1. Из пяти новых сценариев два упали, три прошли; все три baseline-теста прошли. Полный исходный вывод: [pytest-red.txt](docs/tdd/pytest-red.txt).

### 2.4. Причина и математическая разница

Код использовал `subtotal > 5000`. Здесь одновременно неверны база сравнения и оператор.

- При 5000 без скидки контракт даёт 5000 >= 5000, поэтому доставка 0 и итог 5000. Реализация проверяла строгое `5000 > 5000`, добавляла 300 и возвращала 5300. Факт − ожидание = **+300.00**.
- При 5500 с SALE10 скидка равна 550; net=4950. Поскольку 4950 < 5000, итог должен быть 4950+300=5250. Реализация проверяла исходные 5500, отменяла доставку и возвращала 4950. Факт − ожидание = **−300.00**.

### 2.5. Минимальное исправление

```diff
-    shipping = Decimal("0.00") if subtotal > 5000 else Decimal("300.00")
+    shipping = Decimal("0.00") if net >= 5000 else Decimal("300.00")
```

### 2.6. GREEN и регрессия

Повторён тот же полный запуск без изменения ожидаемых результатов:

```text
8 passed in 0.16s
```

Код выхода: 0. Пять новых сценариев стали зелёными, три baseline-теста сохранили GREEN. Полный вывод: [pytest-green.txt](docs/tdd/pytest-green.txt).

## 3. Журнал RED → GREEN: сбой шлюза

### 3.1. Тест до исправления

`test_gateway_failure_preserves_stock_and_paid` использует `Mock(spec=["charge"])` и `gateway.charge.side_effect = RuntimeError("payment gateway unavailable")`.

Arrange: новый Store(5), копии stock и paid, order_id="A", total=Decimal("2300.00"). Параметризация образует четыре комбинации: quantity в {2, 5}, initial_paid в {пустое множество, {"B"}}.

Act: вызов Store.pay внутри pytest.raises(RuntimeError).

Assert:

```python
assert raised.value is error
gateway.charge.assert_called_once_with(order_id, total)
assert (store.stock, store.paid) == (stock_before, paid_before)
```

Сравнение пары проверяет оба инварианта, включая сохранение ранее оплаченного B и отсутствие нового A.

### 3.2. RED: фактический вывод

```powershell
& ../qa-venv/Scripts/python.exe -m pytest tests/test_payment_failure.py -v --tb=short -p no:cacheprovider
```

Во всех случаях падал assert на строке 32:

```python
assert (store.stock, store.paid) == (stock_before, paid_before)
```

Выдержки всех четырёх падений:

```text
[no-paid-orders-partial-stock]
E   AssertionError: assert (3, set()) == (5, set())

[no-paid-orders-all-stock]
E   AssertionError: assert (0, set()) == (5, set())

[existing-paid-order-partial-stock]
E   AssertionError: assert (3, {'B'}) == (5, {'B'})

[existing-paid-order-all-stock]
E   AssertionError: assert (0, {'B'}) == (5, {'B'})

4 failed in 0.18s
```

Код выхода: 1. Проверки типа/экземпляра исключения и вызова Mock прошли до упавшего assert. Полный вывод: [payment-red.txt](docs/tdd/payment-red.txt).

### 3.3. Причина

`self.stock -= quantity` выполнялось до `gateway.charge`. Исключение прерывало метод, когда остаток уже был уменьшен. При исходных 5 единицах оставалось 5−2=3 либо 5−5=0 вместо требуемых 5. Множество paid уже сохранялось корректно: его изменение находилось после charge и при исключении не выполнялось.

### 3.4. Минимальное исправление

```diff
-        self.stock -= quantity
         gateway.charge(order_id, total)
+        self.stock -= quantity
         self.paid.add(order_id)
```

Состояние меняется после успешного возврата charge. При исключении управление не доходит ни до списания, ни до добавления ID в paid; отдельное компенсирующее увеличение stock не требуется. Проверка достаточности остатка перед шлюзом сохранена.

### 3.5. GREEN и регрессия

Запущен весь набор:

```powershell
& ../qa-venv/Scripts/python.exe -m pytest -v --tb=short -p no:cacheprovider
```

```text
12 passed in 0.13s
```

Код выхода: 0. Прошли 4 сценария сбоя шлюза, 5 сценариев доставки и 3 baseline-теста. Полный вывод: [payment-green.txt](docs/tdd/payment-green.txt).

## 4. Итоговый diff реализации относительно исходного commit

```diff
diff --git a/checkout.py b/checkout.py
index 094a511..bd69f03 100644
--- a/checkout.py
+++ b/checkout.py
@@ -11,7 +11,7 @@ def quote(price, quantity, coupon="", today=date(2026,12,1)):
     subtotal = money(price * quantity)
     discount = money(subtotal * Decimal("0.10")) if coupon == "SALE10" else Decimal("0.00")
     net = subtotal - discount
-    shipping = Decimal("0.00") if subtotal > 5000 else Decimal("300.00")
+    shipping = Decimal("0.00") if net >= 5000 else Decimal("300.00")
     return money(net + shipping)

 class Store:
@@ -21,8 +21,8 @@ class Store:
     def pay(self, order_id, quantity, total, gateway):
         if quantity > self.stock:
             raise ValueError("out of stock")
-        self.stock -= quantity
         gateway.charge(order_id, total)
+        self.stock -= quantity
         self.paid.add(order_id)
         return True

```

`git diff --check` завершился без ошибок. `git diff --exit-code -- tests/test_baseline.py` подтвердил отсутствие изменений исходных тестов. Оба новых файла тестов пока не отслеживаются Git, поэтому обычный `git diff` их не показывает; полный текст приведён ниже.

## 5. Полный текст новых тестов

### tests/test_shipping_contract.py

```python
from datetime import date
from decimal import Decimal

import pytest

from checkout import quote


@pytest.mark.parametrize(
    "price,coupon,expected_total",
    [
        pytest.param("4999.99", "", "5299.99", id="below-threshold"),
        pytest.param("5000.00", "", "5000.00", id="at-threshold"),
        pytest.param("5000.01", "", "5000.01", id="above-threshold"),
        pytest.param("5500.00", "SALE10", "5250.00", id="discount-below-threshold"),
        pytest.param("6000.00", "SALE10", "5400.00", id="discount-above-threshold"),
    ],
)
def test_shipping_uses_net_amount_and_inclusive_threshold(price, coupon, expected_total):
    # Arrange
    quantity = 1
    today = date(2026, 12, 1)
    expected = Decimal(expected_total)

    # Act
    actual = quote(price, quantity, coupon=coupon, today=today)

    # Assert
    assert actual == expected
```

### tests/test_payment_failure.py

```python
from decimal import Decimal
from unittest.mock import Mock

import pytest

from checkout import Store


@pytest.mark.parametrize("quantity", [2, 5], ids=["partial-stock", "all-stock"])
@pytest.mark.parametrize(
    "initial_paid", [frozenset(), frozenset({"B"})], ids=["no-paid-orders", "existing-paid-order"]
)
def test_gateway_failure_preserves_stock_and_paid(quantity, initial_paid):
    # Arrange
    store = Store(5)
    store.paid.update(initial_paid)
    stock_before = store.stock
    paid_before = store.paid.copy()
    order_id = "A"
    total = Decimal("2300.00")
    error = RuntimeError("payment gateway unavailable")
    gateway = Mock(spec=["charge"])
    gateway.charge.side_effect = error

    # Act
    with pytest.raises(RuntimeError, match="payment gateway unavailable") as raised:
        store.pay(order_id, quantity, total, gateway)

    # Assert
    assert raised.value is error
    gateway.charge.assert_called_once_with(order_id, total)
    assert (store.stock, store.paid) == (stock_before, paid_before)
```

## 6. Непроверенные и неустранённые нарушения

Полная [матрица границ и негативных сценариев](docs/tdd/BVA_MATRIX.md) была составлена до исправлений и содержит исторический снимок исходных дефектов. Текущее состояние двух исправленных правил и журнал изменений зафиксированы в настоящем отчёте. Матрица не является доказательством выполнения всех перечисленных в ней тестов.

За рамками выполненных RED → GREEN циклов остаются:

- ROUND_HALF_UP на половине копейки, точность входной цены, конечность чисел, денежные пограничные значения. Текущие зелёные тесты не доказывают соблюдение всех правил округления.
- Валидация количества: bool, ноль, отрицательные и дробные значения, неподдерживаемые типы.
- Неизвестные промокоды, дата 2026-12-31 и первый просроченный день 2027-01-01.
- Валидация положительной конечной суммы оплаты и отдельный тест нехватки stock.
- Идемпотентность успешно оплаченного order_id; в Store.pay по-прежнему нет проверки принадлежности ID множеству paid.
- Повтор оплаты после сбоя шлюза и другие комбинации нескольких последовательных вызовов.
- Бонусный анализ data/orders.csv.

Ранее прямыми диагностическими вызовами были обнаружены нарушения ряда этих правил, но они не оформлены здесь как выполненные TDD-циклы и не объявлены исправленными.

Требуют уточнения контракта: политика регистра и нормализации промокода, порядок промежуточного округления скидки/net, поддерживаемые формы входных типов. Например, при цене 1.05 и SALE10 округление скидки даёт итог 300.94, а округление net — 300.95. В выполненных тестах используются однозначные суммы без такой развилки.

Перенос списания после charge обеспечивает неизменность локального состояния при синхронном исключении Mock. Конкурентные оплаты и ситуация, когда внешний шлюз фактически списал деньги, но ответ потерялся, этими тестами не проверялись и исходным контрактом отдельно не описаны.

## 7. Коммиты и воспроизводимость

Во время выполнения циклов отдельные коммиты RED/GREEN не создавались. Все этапы были выполнены в рабочем дереве поверх исходного `98f8205991fd32a1742616b7ccc277b4296f6a8e`. Исторические RED/GREEN подтверждаются сохранёнными логами; отдельных Git-снимков этих этапов нет.

Состояние Git после GREEN, до подготовки ветки PR:

```text
 M checkout.py
?? tests/test_payment_failure.py
?? tests/test_shipping_contract.py
```

В исходной локальной сессии скачанный репозиторий находился в `work/shopengine-tdd` относительно каталога задачи. Команды выше выполнялись из его корня. После итоговых исправлений повторный запуск текущего дерева должен дать GREEN; для исторического RED понадобилось бы отдельно восстановить соответствующую старую реализацию. Логи RED сохранены до её изменения.

При включении в репозиторий в копиях логов удалены только пробелы в конце строк; исходные локальные логи не менялись.

## 8. Файлы доказательств

- [RED доставки](docs/tdd/pytest-red.txt): 2 failed, 6 passed.
- [GREEN доставки](docs/tdd/pytest-green.txt): 8 passed.
- [RED сбоя шлюза](docs/tdd/payment-red.txt): 4 failed.
- [Итоговый GREEN всего набора](docs/tdd/payment-green.txt): 12 passed.
- [Копия теста доставки](docs/tdd/test_shipping_contract.py.txt).
- [Копия теста сбоя шлюза](docs/tdd/test_payment_failure.py.txt).
- [Первоначальная матрица BVA и негативных проверок](docs/tdd/BVA_MATRIX.md).

Доказательства размещены в docs/tdd относительно корня репозитория. Два новых теста также находятся в tests; копии в docs/tdd сохраняют состояние на момент соответствующих прогонов. При подготовке PR исправления, тесты и доказательства объединены в один коммит; отдельных исторических коммитов RED/GREEN нет.
