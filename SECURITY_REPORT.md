# ShopEngine — аудит расчётов и состояния оплаты

В одном экземпляре `Store` при отказе шлюза сохраняется состояние. Из двух конкурирующих заказов на последнюю единицу товара оплачивается один. Повтор завершённого заказа не списывает товар снова. Шлюз во всех проверках подменялся через `Mock`.

На каждой из версий Python 3.10.20 и 3.12.12 расширенный прогон сверил **165 682 случая расчёта** и **210 912 переходов оплаты**. Два сценария конкурентной оплаты из аудита включены в [штатный набор pytest](tests/test_payments.py). [Отчёт TDD](TDD_REPORT.md) фиксирует исправления, покрытие ветвей и результаты намеренных поломок.

## Что проверялось

| Участок | Входы и граница ответственности |
| --- | --- |
| [Расчёт заказа](shopengine/pricing.py) | Вызывающий код передаёт цену, количество, код скидки и дату. `quote` проверяет их по бизнес-контракту и возвращает итог из товаров, скидки и доставки. |
| [Оплата и склад](shopengine/payments.py) | `Store.pay` получает ID заказа, количество, готовую сумму и шлюз. Один экземпляр `Store` отвечает за свой остаток и множество успешно оплаченных заказов. |
| Шлюз | Метод `charge(order_id, total)` сообщает о сбое исключением. Аудит воспроизвёл успешный вызов и исключение при помощи `Mock`. |

Проверены границы скидки и доставки, точность копеек и отклонение недопустимых значений. В оплате проверены порядок вызовов, сохранение состояния и конкуренция потоков в одном экземпляре магазина.

## Порядок оплаты

```mermaid
flowchart TD
  subgraph StoreLock["Блокировка одного Store"]
    Paid{"ID уже в paid?"}
    Validate{"Ввод допустим и остатка хватает?"}
    Charge["Вызвать gateway.charge"]
    Apply["Уменьшить stock и добавить ID в paid"]
    Result["Вернуть True"]
    Reject["ValueError, состояние сохраняется"]
    Failure["Исходное исключение, состояние сохраняется"]
    Paid -->|Да| Result
    Paid -->|Нет| Validate
    Validate -->|Да| Charge
    Validate -->|Нет| Reject
    Charge -->|Успех| Apply --> Result
    Charge -->|Исключение| Failure
  end
```

## Инварианты и доказательства

| Свойство | Защита в коде | Результат проверки |
| --- | --- | --- |
| Допустимый ввод | Единая проверка положительного целого количества исключает `bool`. Для цены проверяются знак, конечность и максимум два десятичных знака. Для суммы платежа проверяются конечность и положительный знак. | Нечисловые значения, `NaN`, бесконечности и другие недопустимые параметры дают `ValueError`. При отклонении нового заказа `charge` не вызывается, остаток и оплаченные ID сохраняются. [Тесты расчёта](tests/test_pricing.py) · [тесты оплаты](tests/test_payments.py) |
| Стоимость рассчитана точно | Скидка округляется до копеек перед вычитанием. Доставка бесплатна от 5 000 ₽ по сумме после скидки. Последний день `SALE10` включён. | Целочисленный эталон совпал во всех 672 сценариях. Тесты отдельно подтвердили отказ по просроченному или неизвестному купону. |
| Повтор заказа безопасен для остатка | Внутри блокировки проверка `paid` предшествует проверке остатка и вызову шлюза. | После покупки последней единицы повтор того же ID вернул `True`, `charge` вызван один раз. Тот же результат получен для двух перекрывающихся запросов одного ID. |
| Сбой шлюза не меняет состояние склада | `stock` и `paid` обновляются после успешного `charge`. | Исключение передаётся вызывающему коду тем же объектом. Два ранее оплаченных заказа и остаток 5 сохранились. Повтор с тем же ID завершился успешно, остаток стал 3. |
| Успешные платежи укладываются в остаток | Проверка остатка, `charge` и запись результата выполняются под одной блокировкой экземпляра. | Тест удерживал первый вызов `charge`, пока второй запрос ожидал. При остатке 1 два запроса с разными ID дали `True` и `ValueError`, один вызов шлюза и остаток 0. |
| Повтор возможен сразу после отказа | Исключение освобождает блокировку, состояние остаётся доступным для повторной попытки. | Для двух перекрывающихся запросов одного ID первый вернул исходное исключение, второй завершился успешно. Две попытки `charge` дали одно списание единицы товара и один ID в `paid`. |

## Расширенные независимые проверки

Оба прогона повторены на Python 3.10.20 и 3.12.12 с одинаковыми результатами.

| Область | Метод | Результат на каждой версии Python |
| --- | --- | --- |
| Цена, скидка и доставка | Ожидаемые суммы вычислялись целыми копейками. Проверена общая сетка цен и количеств, явные даты для купонов, 1 434 случая вокруг порога доставки, 6 194 скидки с половиной копейки и несколько настроек точности. | 165 682 проверки, расхождений нет |
| Оплата и остаток | Модель заранее классифицирует 13 форм запроса. Для двух ID и начальных остатков 0, 1, 2 и 3 перебраны все последовательности длиной 3. После каждого запроса сверены результат, исключение, `stock`, `paid` и новый вызов `charge` с точными аргументами. | 70 304 последовательности, 210 912 переходов, расхождений нет |
| Сбой и повтор оплаты | В последовательностях шлюз сообщает о сбое через заранее созданное исключение `RuntimeError`. Повтор проверяется тем же способом, что новый заказ. | Из 31 660 вызовов `charge` 10 836 завершились имитированным сбоем. Проверены 11 544 возврата `True` для уже оплаченных ID без обращения к шлюзу. |

Модель оплаты исчерпывает указанную конечную матрицу на глубине три. Наложение потоков проверяется отдельными тестами для одного экземпляра `Store`. При расширении десятичной сетки найден и исправлен сбой на нуле с предельным показателем степени. [RED и GREEN](TDD_REPORT.md#ноль-с-предельным-показателем-степени-decimal)

<details>
<summary>Воспроизвести 165 682 проверки расчёта</summary>

```bash
python - <<'PY'
"""Run from the project root. Compare pricing against an integer-cents oracle."""

from collections import Counter
from datetime import date
from decimal import (
    Decimal,
    ROUND_CEILING,
    ROUND_DOWN,
    localcontext,
)
from pathlib import Path
import platform

project = Path.cwd().resolve()
import shopengine.pricing as pricing

assert Path(pricing.__file__).resolve() == project / "shopengine/pricing.py"

LAST_DAY = date(2026, 12, 31)
NEXT_DAY = date(2027, 1, 1)
SHIPPING_CENTS = 30_000
FREE_SHIPPING_CENTS = 500_000
checks = Counter()
coverage = Counter()


def from_ticks(ticks, places=2):
    whole, fractional = divmod(abs(ticks), 10 ** places)
    return Decimal(f"{'-' if ticks < 0 else ''}{whole}.{fractional:0{places}d}")


def assert_money(actual, expected):
    assert isinstance(actual, Decimal)
    assert actual.as_tuple() == expected.as_tuple(), (actual, expected)


def expect_value_error(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def quote_case(unit_cents, quantity, coupon, order_date, group, price=None):
    if price is None:
        price = from_ticks(unit_cents)
    label = (group, price, quantity, coupon, order_date)
    try:
        if coupon not in ("", "SALE10") or (
            coupon == "SALE10" and order_date > LAST_DAY
        ):
            expect_value_error(
                lambda: pricing.quote(price, quantity, coupon, order_date)
            )
        else:
            subtotal = unit_cents * quantity
            # One tenth of a kopeck is the smallest fraction at a 10% rate.
            discount = (subtotal + 5) // 10 if coupon else 0
            net = subtotal - discount
            expected = net + (SHIPPING_CENTS if net < FREE_SHIPPING_CENTS else 0)
            assert_money(
                pricing.quote(price, quantity, coupon, order_date),
                from_ticks(expected),
            )
            if group == "shipping":
                distance = net - FREE_SHIPPING_CENTS
                coverage[coupon or "no-code", (distance > 0) - (distance < 0)] += 1
            if coupon == "SALE10" and subtotal % 10 == 5:
                coverage["discount-half-kopeck"] += 1
    except Exception as error:
        raise AssertionError(label) from error
    checks[group] += 1


sale_dates = (
    ("", date(2026, 1, 1)),
    ("", LAST_DAY),
    ("", NEXT_DAY),
    ("SALE10", date(2026, 1, 1)),
    ("SALE10", date(2026, 12, 30)),
    ("SALE10", LAST_DAY),
    ("SALE10", NEXT_DAY),
    ("OTHER", LAST_DAY),
    ("OTHER", NEXT_DAY),
)
for cents in range(2_001):
    for qty in (1, 2, 3, 7, 10, 11, 25, 100, 999):
        for code, day in sale_dates:
            price = str(from_ticks(cents)) if qty % 2 else from_ticks(cents)
            quote_case(cents, qty, code, day, "general", price)

for code, subtotal_threshold in (("", 500_000), ("SALE10", 555_555)):
    for qty in (*range(1, 26), 100, 999, 10_000, 123_456):
        centre = subtotal_threshold // qty
        for cents in range(max(0, centre - 12), centre + 13):
            quote_case(cents, qty, code, LAST_DAY, "shipping")
for code in ("no-code", "SALE10"):
    assert all(coverage[code, sign] for sign in (-1, 0, 1))

# Every fractional region around a half kopeck, including a carry.
for cents in (0, 1, 2, 9, 10, 49, 98, 99, 199, 999, 9999, 499999, 500000, 555555,
              10**25 - 1, 10**60 - 1):
    for remainder in range(10):
        for sign in (-1, 1):
            mills = sign * (10 * cents + remainder)
            expected_cents = sign * ((abs(mills) + 5) // 10)
            expected = from_ticks(expected_cents)
            if mills < 0 and not expected_cents:
                expected = expected.copy_negate()
            assert_money(pricing.money(from_ticks(mills, 3)), expected)
            checks["money"] += 1

for precision in (1, 2, 5, 6, 7, 28, 64):
    for rounding in (ROUND_DOWN, ROUND_CEILING):
        with localcontext() as context:
            context.prec = precision
            context.rounding = rounding
            for cents in (
                0, 1, 5, 9, 499_999, 500_000, 500_001, 555_554, 555_555,
                555_556, 555_557, 10**26 + 9, 10**60 + 15,
            ):
                for qty in (1, 2, 9, 1_000_000, 10**56 + 1):
                    for code in ("", "SALE10"):
                        quote_case(cents, qty, code, LAST_DAY, "decimal-context")
            assert context.prec == precision and context.rounding == rounding

for price, cents in (
    (0, 0), (12, 1200), (1.23, 123), ("500e1", 500000),
    (Decimal("-0.00"), 0), ("0E+1000", 0), (Decimal("1E+40"), 10**42),
):
    quote_case(cents, 1, "SALE10", LAST_DAY, "accepted-representations", price)
for bad_price in (
    "-0.01", "1.001", "1.230", "bad", "", "NaN", "sNaN", "Infinity",
    "-Infinity", float("inf"), False,
):
    expect_value_error(lambda: pricing.quote(bad_price, 1, "", LAST_DAY))
    checks["invalid-price"] += 1
for bad_quantity in (0, -1, True, False, 1.0, 1.5, Decimal("1"), "1", None):
    expect_value_error(lambda: pricing.quote("1.00", bad_quantity, "", LAST_DAY))
    checks["invalid-quantity"] += 1

print(f"python={platform.python_version()}, implementation={pricing.__file__}")
for name, count in sorted(checks.items()):
    print(f"{name}={count}")
print(f"verified={checks.total()}")
print(f"half-kopeck discounts={coverage['discount-half-kopeck']}")
for code in ("no-code", "SALE10"):
    print(f"shipping {code}, below/exact/above="
          f"{[coverage[code, sign] for sign in (-1, 0, 1)]}")
PY
```

</details>

<details>
<summary>Воспроизвести 210 912 переходов состояния оплаты</summary>

```bash
python - <<'PY'
"""Finite payment state check against independently classified inputs."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from itertools import product
from unittest.mock import Mock, call

from checkout import Store


@dataclass(frozen=True)
class Request:
    name: str
    quantity: int | float
    amount: Decimal | float | int | str
    invalid: str = ""
    fails: bool = False


forms = (
    Request("one", 1, Decimal("12.34")),
    Request("two", 2, "7.50"),
    Request("three", 3, 2.5),
    Request("zero-qty", 0, Decimal("12.34"), "invalid-quantity"),
    Request("negative-qty", -1, Decimal("12.34"), "invalid-quantity"),
    Request("bool-qty", True, Decimal("12.34"), "invalid-quantity"),
    Request("fractional-qty", 1.5, Decimal("12.34"), "invalid-quantity"),
    Request("zero-amount", 1, 0, "invalid-amount"),
    Request("negative-amount", 1, -1, "invalid-amount"),
    Request("nan-amount", 1, Decimal("NaN"), "invalid-amount"),
    Request("infinite-amount", 1, Decimal("Infinity"), "invalid-amount"),
    Request("nonnumeric-amount", 1, "invalid", "invalid-amount"),
    Request("gateway-failure", 1, Decimal("12.34"), fails=True),
)


@dataclass(frozen=True)
class State:
    stock: int
    paid: frozenset[str]


def transition(state, order_id, request):
    """Return expected status, next state, and whether to call charge."""
    if order_id in state.paid:
        return "repeat", state, False
    if request.invalid:
        return request.invalid, state, False
    if state.stock < request.quantity:
        return "out-of-stock", state, False
    if request.fails:
        return "gateway-failure", state, True
    return (
        "charged",
        State(state.stock - request.quantity, state.paid | {order_id}),
        True,
    )


initial_stocks = (0, 1, 2, 3)
order_ids = ("A", "B")
depth = 3
requests = tuple(product(order_ids, forms))
gateway = Mock(spec_set=["charge"])
error = RuntimeError("simulated charge failure")
outcomes = Counter()
sequences = 0

for initial_stock in initial_stocks:
    for sequence in product(requests, repeat=depth):
        gateway.reset_mock()
        store = Store(initial_stock)
        state = State(initial_stock, frozenset())
        for step, (order_id, request) in enumerate(sequence, 1):
            evidence = (initial_stock, [f"{i}:{r.name}" for i, r in sequence], step)
            status, state, should_charge = transition(state, order_id, request)
            gateway.charge.side_effect = error.with_traceback(None) if request.fails else None
            before = len(gateway.charge.call_args_list)
            actual_error = None
            result = None
            try:
                result = store.pay(order_id, request.quantity, request.amount, gateway)
            except Exception as exc:
                actual_error = exc
            if status in ("charged", "repeat"):
                assert actual_error is None and result is True, (evidence, status, actual_error)
            elif status == "gateway-failure":
                assert actual_error is error, (evidence, status, actual_error)
            else:
                assert type(actual_error) is ValueError, (evidence, status, actual_error)
            assert type(store.stock) is int and store.stock == state.stock, (
                evidence, store.stock, state.stock
            )
            assert store.paid == state.paid, (evidence, store.paid, state.paid)
            expected_calls = [call(order_id, request.amount)] if should_charge else []
            new_calls = gateway.charge.call_args_list[before:]
            assert new_calls == expected_calls, (evidence, new_calls, expected_calls)
            if should_charge:
                assert new_calls[0].args[1] is request.amount, (evidence, new_calls)
            outcomes[status] += 1
        sequences += 1

assert sequences == len(initial_stocks) * len(requests) ** depth
assert sum(outcomes.values()) == sequences * depth
print(f"orders={len(order_ids)} forms={len(forms)} initial_stocks={initial_stocks} depth={depth}")
print(f"sequences={sequences} steps={sum(outcomes.values())} mismatches=0")
for name, count in sorted(outcomes.items()):
    print(f"{name}={count}")
print(f"charge_calls={outcomes['charged'] + outcomes['gateway-failure']}")
PY
```

</details>

## Пределы результата

Эти условия важны при расширении учебного проекта. Они следуют из проверки интерфейсов и исходного кода.

| При каких условиях проявится ограничение | Что следует из текущего кода | Что потребуется в таком сценарии |
| --- | --- | --- |
| Сумма или время поступают из внешнего запроса | `pay` проверяет допустимость переданного `total`, а `quote` при отсутствии даты использует фиксированное 1 декабря 2026 года для совместимости. | Привязывать сумму к сохранённому заказу и явно передавать дату из доверенного источника. |
| Идентификаторы приходят извне или тот же ID повторно используется с другими параметрами | `paid` хранит хешируемые ID. Повтор известного ID возвращает `True` независимо от нового количества и суммы. | Задать единый тип ID и фиксировать параметры успешной оплаты вместе с ним. |
| Один остаток обслуживают несколько экземпляров процесса или процесс перезапускается | Блокировка, `stock` и `paid` принадлежат конкретному объекту в памяти. | Проверять остаток и фиксировать заказ в общем устойчивом хранилище с атомарным изменением состояния. |
| Реальный шлюз сообщил о тайм-ауте после возможного списания | Исключение сохраняет локальное состояние. Оно не подтверждает, произошла ли операция на стороне шлюза. | Сверять неопределённые операции со шлюзом и использовать стабильный ключ идемпотентности провайдера при повторе. |
| Шлюз долго отвечает | Блокировка действует всё время вызова `charge`, поэтому другие операции этого магазина ждут. | При подключении внешнего шлюза ограничить ожидание и проверить архитектуру резервирования и подтверждения оплаты. |
| Вызывающий код запрещает округление ловушкой `Inexact` или ограничивает диапазон показателей степени `Decimal` | `localcontext()` наследует такие настройки. При включённой ловушке скидка `0.005` вызывает `Inexact`, а при `Emax=2` заказ на `4999.99` вызывает `Overflow`. | При интеграции определить настройки денежного контекста и диапазон допустимых сумм. |
| Ненулевая цена превосходит диапазон стандартного контекста | `quote("1E+1000000", 1)` завершилась с `decimal.Overflow`. Проверка конечности сама по себе пределов суммы не задаёт. | Если внешние данные допускают такие числа, зафиксировать и валидировать диапазон цен до умножения. |

Выводы по блокировке опираются на вызовы через `Store.pay`. Вызывающий код может напрямую изменить публичные `stock` и `paid`, поэтому сам объект предполагает доверенного владельца состояния. В проверенной версии нет HTTP-обработчиков, базы или реализации внешнего платёжного шлюза.

## Воспроизведение

В активированном окружении из корня проекта запустите `python -m pytest -q -p no:cacheprovider`. Итог на Python 3.10.20 и 3.12.12 — `55 passed` на каждой версии. Команда ниже воспроизводит исходную проверку 672 комбинаций и двух параллельных операций.

У целочисленного эталона цена и итог выражены в копейках. Округление скидки 10% для неотрицательной корзины соответствует формуле `(subtotal + 5) // 10`. Проверены 28 цен, четыре количества, два состояния купона и три значения точности `Decimal`. Синхронизация через `Event` удерживает первый шлюз открытым, пока запускается второй запрос. Проверка не зависит от того, какой поток планировщик выбрал бы первым без этой синхронизации.

<details>
<summary>Команда для независимой проверки расчётов и параллельной оплаты</summary>

```bash
python - <<'PY'
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from datetime import date
from decimal import Decimal, localcontext
from itertools import product
from threading import Event
from unittest.mock import Mock, call

from checkout import Store, quote


def rubles(kopecks):
    return f"{kopecks // 100}.{kopecks % 100:02d}"


def reference(price, quantity, coupon):
    subtotal = price * quantity
    discount = (subtotal + 5) // 10 if coupon else 0
    net = subtotal - discount
    return net + (30_000 if net < 500_000 else 0)


prices = [0, 1, 5, 15, 99, 10**28 + 5]
prices += list(range(499_995, 500_006))
prices += list(range(555_550, 555_561))
checked = 0
for precision, price, quantity, coupon in product(
    (1, 5, 28), prices, (1, 2, 7, 10**12), ("", "SALE10")
):
    expected = Decimal(rubles(reference(price, quantity, coupon)))
    with localcontext() as context:
        context.prec = precision
        actual = quote(rubles(price), quantity, coupon, date(2026, 12, 31))
    assert actual == expected, (precision, price, quantity, coupon, actual, expected)
    checked += 1
print(f"quote: checked={checked} mismatches=0")


def overlap(retry):
    total = Decimal("12.34")
    store = Store(1)
    failure = RuntimeError("mock gateway failed")
    entered, competing, release = Event(), Event(), Event()
    second_id = "A" if retry else "B"

    def charge(_order_id, _amount):
        if not entered.is_set():
            entered.set()
            assert release.wait(5)
            if retry:
                raise failure

    gateway = Mock(spec_set=["charge"])
    gateway.charge.side_effect = charge

    def pay(order_id):
        try:
            return store.pay(order_id, 1, total, gateway)
        except (RuntimeError, ValueError) as error:
            return error

    def pay_second():
        competing.set()
        return pay(second_id)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(pay, "A")
        try:
            assert entered.wait(5)
            second = pool.submit(pay_second)
            assert competing.wait(5)
            try:
                second.result(timeout=0.1)
            except TimeoutError:
                pass
            else:
                raise AssertionError("second pay finished during first charge")
            assert (store.stock, store.paid) == (1, set())
        finally:
            release.set()
        first_result, second_result = first.result(5), second.result(5)

    assert (store.stock, store.paid) == (0, {"A"})
    if retry:
        assert first_result is failure and second_result is True
        assert gateway.charge.call_args_list == [call("A", total), call("A", total)]
        print("retry: outcomes=RuntimeError,True calls=2 stock=0 paid=A")
    else:
        assert first_result is True and isinstance(second_result, ValueError)
        assert str(second_result) == "out of stock"
        gateway.charge.assert_called_once_with("A", total)
        print("last unit: outcomes=True,ValueError calls=1 stock=0 paid=A")


overlap(retry=False)
overlap(retry=True)
PY
```

</details>

Одинаковый фактический вывод на обеих версиях Python.

```text
quote: checked=672 mismatches=0
last unit: outcomes=True,ValueError calls=1 stock=0 paid=A
retry: outcomes=RuntimeError,True calls=2 stock=0 paid=A
```
