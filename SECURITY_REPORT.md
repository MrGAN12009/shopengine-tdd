# ShopEngine — аудит расчётов и состояния оплаты

В одном экземпляре `Store` при отказе шлюза сохраняется состояние. Из двух конкурирующих заказов на последнюю единицу товара оплачивается один. Повтор завершённого заказа не списывает товар снова. Шлюз во всех проверках подменялся через `Mock`.

Денежный расчёт совпал с независимым эталоном в **672 сценариях** на каждой из версий Python 3.10.20 и 3.12.12. Два сценария конкурентной оплаты из аудита также включены в [штатный набор pytest](tests/test_payments.py). Аудит относится к коду реализации из `f79cc6e` локальной ветки `feat/artemch`. Ход исправлений и результаты намеренных поломок приведены в [TDD_REPORT.md](TDD_REPORT.md).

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

## Пределы результата

Эти условия важны при расширении учебного проекта. Они следуют из проверки интерфейсов и исходного кода.

| При каких условиях проявится ограничение | Что следует из текущего кода | Что потребуется в таком сценарии |
| --- | --- | --- |
| Сумма или время поступают из внешнего запроса | `pay` проверяет допустимость переданного `total`, а `quote` при отсутствии даты использует фиксированное 1 декабря 2026 года для совместимости. | Привязывать сумму к сохранённому заказу и явно передавать дату из доверенного источника. |
| Идентификаторы приходят извне или тот же ID повторно используется с другими параметрами | `paid` хранит хешируемые ID. Повтор известного ID возвращает `True` независимо от нового количества и суммы. | Задать единый тип ID и фиксировать параметры успешной оплаты вместе с ним. |
| Один остаток обслуживают несколько экземпляров процесса или процесс перезапускается | Блокировка, `stock` и `paid` принадлежат конкретному объекту в памяти. | Проверять остаток и фиксировать заказ в общем устойчивом хранилище с атомарным изменением состояния. |
| Реальный шлюз сообщил о тайм-ауте после возможного списания | Исключение сохраняет локальное состояние. Оно не подтверждает, произошла ли операция на стороне шлюза. | Сверять неопределённые операции со шлюзом и использовать стабильный ключ идемпотентности провайдера при повторе. |
| Шлюз долго отвечает | Блокировка действует всё время вызова `charge`, поэтому другие операции этого магазина ждут. | При подключении внешнего шлюза ограничить ожидание и проверить архитектуру резервирования и подтверждения оплаты. |

Выводы по блокировке опираются на вызовы через `Store.pay`. Вызывающий код может напрямую изменить публичные `stock` и `paid`, поэтому сам объект предполагает доверенного владельца состояния. В проверенной версии нет HTTP-обработчиков, базы или реализации внешнего платёжного шлюза.

## Воспроизведение

В активированном окружении из корня проекта запустите `python -m pytest -q -p no:cacheprovider`. Итог расширенного набора на Python 3.10.20 и 3.12.12 — `52 passed` на каждой версии. Независимую проверку целочисленным эталоном можно запустить отдельной командой ниже.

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
