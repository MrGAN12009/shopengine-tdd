# ShopEngine и OfficeHub — бонусные находки

**Дата проверки** — 5 декабря 2026 года. Источники — локальные копии исходных репозиториев и презентации к обоим заданиям.

## ShopEngine — неверный итог заказа в CSV

В `data/orders.csv` на исходном коммите `98f8205` проверены 1 000 вымышленных заказов. Идентификаторы уникальны, поля всех строк прошли проверку формата и допустимости входных данных. Найдена одна строка, в которой сохранённый итог расходится с расчётом по README. Это заказ **`ORD-0731`**, строка **732** с учётом заголовка.

```csv
order_id,price,quantity,coupon,date,recorded_total
ORD-0731,5000,1,SALE10,2026-12-01,4500.00
```

| Шаг | Сумма |
| --- | ---: |
| Стоимость товара | 5 000,00 ₽ |
| Скидка `SALE10` на 01.12.2026 | 500,00 ₽ |
| Сумма после скидки | 4 500,00 ₽ |
| Доставка, так как сумма после скидки ниже 5 000 ₽ | 300,00 ₽ |
| **Ожидаемый итог** | **4 800,00 ₽** |
| Итог в CSV | 4 500,00 ₽ |

Сохранённый итог совпадает с суммой после скидки. В нём отсутствуют 300 ₽ доставки. Пересчёт всех записей выполнен в целых копейках по правилам README, а для найденной строки повторён отдельно через `Decimal` с `ROUND_HALF_UP`.

Для этого заказа `quote()` возвращает `4800.00` как на исходном коммите `98f8205`, так и после исправления доставки на `38df9b3`. Исходное условие использует строгое сравнение, поэтому при сумме до скидки ровно 5 000 ₽ оно уже добавляет доставку. Ошибка в бонусном примере находится в сохранённых данных. Для регрессионной проверки набора данных нужно независимо вычислять итог по полям строки и сравнивать его с `recorded_total`.

### Воспроизведение и исправление данных

Тест `test_historical_totals_match_contract` пересчитывает все 1 000 записей по README и собирает расхождения `(order_id, recorded_total, expected_total)`. Он использует `Decimal` и `ROUND_HALF_UP` и запускается отдельно от тестов `quote()`.

Ниже — проверенная реализация. Для воспроизведения сохраните её как `test_historical_orders.py` и запустите `python -m pytest -q --tb=short test_historical_orders.py` из корня ShopEngine. Переменная `SHOPENGINE_ORDERS_CSV` позволяет передать путь к копии CSV.

```python
import csv
import os
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def test_historical_totals_match_contract():
    path = Path(os.environ.get("SHOPENGINE_ORDERS_CSV", "data/orders.csv"))
    mismatches = []
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))

    assert len(rows) == 1000
    for row in rows:
        subtotal = Decimal(row["price"]) * int(row["quantity"])
        coupon = row["coupon"]
        if coupon:
            assert coupon == "SALE10"
            assert date.fromisoformat(row["date"]) <= date(2026, 12, 31)
        discount = (subtotal * Decimal("0.10")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ) if coupon else Decimal("0.00")
        net = subtotal - discount
        shipping = Decimal("0.00") if net >= Decimal("5000.00") else Decimal("300.00")
        expected = net + shipping
        recorded = Decimal(row["recorded_total"])
        if recorded != expected:
            mismatches.append((row["order_id"], f"{recorded:.2f}", f"{expected:.2f}"))

    assert mismatches == []
```

**RED.** На исходном CSV получен один сбой. Единственная запись в списке расхождений — `('ORD-0731', '4500.00', '4800.00')`. Pytest завершился с результатом `1 failed`, код выхода `1`.

**Исправление.** В копии CSV изменено одно поле — `recorded_total` у `ORD-0731`.

```csv
order_id,price,quantity,coupon,date,recorded_total
ORD-0731,5000,1,SALE10,2026-12-01,4800.00
```

**GREEN.** Тот же тест на исправленной копии заново проверил 1 000 строк и завершился с результатом `1 passed`, код выхода `0`. Исходный CSV сохранён как вход для воспроизведения задания.


## OfficeHub — учебный артефакт в истории Git

**Флаг** — `ZEROCODER{LOOK_BEYOND_THE_CODE}`.

Файл `archive_note.txt` добавлен в коммите `d3b8b2e` (`Add fictional onboarding archive`). Следующий коммит `67cbd17` удалил его из дерева проекта при публикации симулятора. Git сохраняет снимок файлов для каждого коммита, поэтому версия файла осталась доступна по адресу `коммит:путь`.

Команды выполняются из корня OfficeHub.

```powershell
git log main --oneline --name-status -- archive_note.txt
git show d3b8b2e:archive_note.txt
```

Вторая команда выводит содержимое учебного файла.

```text
Учебный артефакт: ZEROCODER{LOOK_BEYOND_THE_CODE}
```
