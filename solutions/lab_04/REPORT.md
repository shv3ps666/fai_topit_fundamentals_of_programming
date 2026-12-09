# Лабораторная работа № 4. Итераторы, генераторы и объектная модель Python

## Цель работы

Понять механизмы, лежащие в основе цикла `for`, научиться создавать ленивые последовательности и проектировать собственные типы, поддерживающие стандартные протоколы Python.


## Задание 1. Протокол итерации

Создайте `task1.py` и исследуйте следующий код:

```python
values = [10, 20, 30]
iterator = iter(values)

print(iterator is values)
print(iter(iterator) is iterator)
print(next(iterator))
print(next(iterator))
print(next(iterator))
```
Вывод:
```
False
True
10
20
30
```
Добавьте четвертый вызов `next()` и зафиксируйте возникшее исключение. После этого закомментируйте строку, чтобы файл завершался без ошибки.

```
    print(next(iterator))
          ~~~~^^^^^^^^^^
StopIteration
```

Реализуйте функцию:

```python
def consume(iterable) -> list:
    """Собирает элементы iterable, вручную используя iter() и next()."""
    a=[]
    iterator = iter(iterable)
    while True:
        try:
            a.append(next(iterator))
        except StopIteration:
            return a
# Список
print('list: ', consume([10, 20, 30]))
# Кортеж
print("tuple: ", consume((1, 2, 3)))
# Строка
print("string: ", consume("hello"))
# range
print("range: ", consume(range(5)))
# Частично использованный итератор
it = iter([100, 200, 300, 400])
next(it)  # пропустили 100
next(it)  # пропустили 200
print("iterator: ", consume(it))
```
Проверьте функцию на:

- списке;
- кортеже;
- строке;
- объекте `range`;
- уже частично использованном итераторе.

Вывод:
```
list:  [10, 20, 30]
tuple:  [1, 2, 3]
string:  ['h', 'e', 'l', 'l', 'o']
range:  [0, 1, 2, 3, 4]
iterator:  [300, 400]
```


Сравните повторный обход списка и повторный обход его итератора. Объясните, почему результаты отличаются.
```python
lst = [1, 2, 3]

# Повторный обход списка - каждый раз создаётся НОВЫЙ итератор
print(consume(lst))   # [1, 2, 3]
print(consume(lst))   # [1, 2, 3]  снова всё с начала

# Повторный обход итератора - итератор ОДНОРАЗОВЫЙ
it = iter(lst)
print(consume(it))    # [1, 2, 3]
print(consume(it))    # []
```
Вывод:
```
[1, 2, 3]
[1, 2, 3]
[1, 2, 3]
[]
```
Для списка каждый вызов `iter(lst)` внутри `consume` создаёт новый независимый итератор, который начинает проход с самого начала. Поэтому повторные вызовы дают одинаковый результат, а уже исчерпанный итератор возвращает `[]`.

### Практическое расширение

Не используя встроенные `enumerate()` и `zip()`, реализуйте их упрощенные аналоги:

```python
def my_enumerate(iterable, start=0):
    a=[]
    it = iter(iterable)
    while True:
        try:
            a.append((start,next(it)))
            start += 1
        except StopIteration:
            return a

print(my_enumerate(['safs', 'faffa', 'faefaed'],5))
print(my_enumerate('aaababababa'))
print(my_enumerate(x ** 2 for x in range(5)))

print('--------------------------------')

def my_zip(first, second):
    first=iter(first)
    second = iter(second)
    a=[]
    while True:
        try:
            a.append((next(first), next(second)))
        except StopIteration:
            return a
print(my_zip(['safs', 'faffa', 'faefaed'], [3,56,567,4757,444]))
print(my_zip('moababababa', ['afafe','aeefef','cvxbcxb']))
print(my_zip((x ** 2 for x in range(5)), 'sjaekfjebdekf'))
print('--------------------------------')
from task2 import StepRange
print(my_enumerate(StepRange(0, 5, 1)))
print(my_zip(StepRange(0, 5, 1), StepRange(2, 11, 3)))
```
Вывод:
```
[(5, 'safs'), (6, 'faffa'), (7, 'faefaed')]
[(0, 'a'), (1, 'a'), (2, 'a'), (3, 'b'), (4, 'a'), (5, 'b'), (6, 'a'), (7, 'b'), (8, 'a'), (9, 'b'), (10, 'a')]
[(0, 0), (1, 1), (2, 4), (3, 9), (4, 16)]
--------------------------------
[('safs', 3), ('faffa', 56), ('faefaed', 567)]
[('m', 'afafe'), ('o', 'aeefef'), ('a', 'cvxbcxb')]
[(0, 's'), (1, 'j'), (4, 'a'), (9, 'e'), (16, 'k')]
--------------------------------
[(0, 0), (1, 1), (2, 2), (3, 3), (4, 4)]
[(0, 2), (1, 5), (2, 8)]
```
Обе функции должны работать с любыми итерируемыми объектами, а не только со списками. `my_zip()` завершает работу по окончании самого короткого источника. Проверьте функции на списках, строках, генераторах и объектах `StepRange` из следующего задания.


### Вопросы для анализа

1. Что должен возвращать `iter()` для итерируемого объекта?

Возвращать объект типа итератор.

2. Что должен делать `next()` после исчерпания данных?

После исчерпания данных `next()` должен вызывать исключение `StopIteration`.

3. Почему итератор обычно возвращает себя при вызове `iter(iterator)`?

Итератор возвращает себя, чтобы сам итератор был итерируемым объектом и можно было многократно вызывать `iter` без сброса состояния — за счет этого работает `for`.

---

## Задание 2. Собственный итератор

Создайте класс `StepRange`, представляющий последовательность целых чисел с произвольным ненулевым шагом. Не используйте встроенный `range` для хранения или выдачи значений.

Пример:

```python
numbers = StepRange(2, 11, 3)
print(list(numbers))
# [2, 5, 8]
```

### Требования к классу

1. Конструктор принимает `start`, `stop` и `step`.
2. Нулевой шаг отклоняется с понятным сообщением.
3. Поддерживаются положительный и отрицательный шаги.
4. Объект `StepRange` можно обходить несколько раз.
5. Два независимых итератора одного объекта не влияют друг на друга.
6. Сам `StepRange` не должен хранить список всех значений.

Проверьте случаи:

```python
list(StepRange(0, 5, 1))
list(StepRange(5, 0, -1))
list(StepRange(0, 0, 1))
list(StepRange(0, 5, -1))
```
```python
from __future__ import annotations


class StepRangeIterator:
    def __init__(self, start: int, stop: int, step: int) -> None:
        self.current: int = start
        self.stop: int = stop
        self.step: int = step

    def __iter__(self) -> StepRangeIterator:
        return self

    def __next__(self) -> int:
        # Положительный шаг
        if self.step > 0 and self.current >= self.stop:
            raise StopIteration
        # Отрицательный шаг
        if self.step < 0 and self.current <= self.stop:
            raise StopIteration

        value = self.current
        self.current += self.step
        return value


class StepRange:
    def __init__(self, start: int, stop: int | None = None, step: int = 1) -> None:
        if step == 0:
            raise ValueError("Шаг не может быть равен нулю")

        # Переобозначаем start и stop, если дан только 1 аргумент
        if stop is None:
            self.start: int = 0
            self.stop: int = start
        else:
            self.start = start
            self.stop = stop

        self.step: int = step

    def __iter__(self) -> StepRangeIterator:
        return StepRangeIterator(self.start, self.stop, self.step)

print(list(StepRange(0, 5, 1)))
print(len(StepRange(0, 5, 1)))

print(list(StepRange(5, 0, -1)))
print(len(StepRange(5, 0, -1)))

print(list(StepRange(0, 0, 1)))
print(len(StepRange(0, 0, 1)))

print(list(StepRange(0, 5, -1)))
print(len(StepRange(0, 5, -1)))
```
Вывод:
```
[0, 1, 2, 3, 4]
5
[5, 4, 3, 2, 1]
5
[]
0
[]
0
```

Создайте два итератора одного диапазона и вызывайте `next()` поочередно. В отчете нарисуйте состояние обоих итераторов после каждого шага.
```python
numbers = StepRange(2, 11, 3)
print(len(numbers))
a = iter(numbers)
b = iter(numbers)

print(next(a))
print(next(b))
print(next(a))
print(next(b))
print(next(a))
print(next(b))
```
Вывод:
```
3
2
2
5
5
8
8
```
```mermaid
sequenceDiagram
    autonumber
    Note over a,b: Инициализация: numbers = StepRange(2, 11, 3)<br/>a = iter(numbers), b = iter(numbers)

    rect rgb(245, 245, 245)
        Note over a,b: Старт: a.current = 2 | b.current = 2
    end

    Note over a: Вызов next(a)
    rect rgb(240, 248, 255)
        Note over a,b: Результат: возвращает 2<br/>Состояние: a.current = 5 | b.current = 2
    end

    Note over b: Вызов next(b)
    rect rgb(255, 240, 245)
        Note over a,b: Результат: возвращает 2<br/>Состояние: a.current = 5 | b.current = 5
    end

    Note over a: Вызов next(a)
    rect rgb(240, 248, 255)
        Note over a,b: Результат: возвращает 5<br/>Состояние: a.current = 8 | b.current = 5
    end

    Note over b: Вызов next(b)
    rect rgb(255, 240, 245)
        Note over a,b: Результат: возвращает 5<br/>Состояние: a.current = 8 | b.current = 8
    end

    Note over a: Вызов next(a)
    rect rgb(240, 248, 255)
        Note over a,b: Результат: возвращает 8<br/>Состояние: a.current = 11 (исчерпан) | b.current = 8
    end

    Note over b: Вызов next(b)
    rect rgb(255, 240, 245)
        Note over a,b: Результат: возвращает 8<br/>Состояние: a.current = 11 (исчерпан) | b.current = 11 (исчерпан)
    end
```

### Практическое расширение

Добавьте к `StepRange` методы `__len__()`, `__contains__()` и `__repr__()`. Проверка принадлежности должна выполняться вычислением, без полного перебора диапазона. Сравните число операций при проверке через собственный `__contains__()` и через явный последовательный обход большого диапазона.

```python
    def __len__(self) -> int:
        if self.step > 0:
            if self.start >= self.stop:
                return 0
            return (self.stop - self.start + self.step - 1) // self.step
        if self.stop >= self.start:
            return 0
        return (self.start - self.stop + abs(self.step) - 1) // abs(self.step)

    def __contains__(self, value: object) -> bool:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        # Проверяем попадание в границы
        if self.step > 0:
            if not (self.start <= value < self.stop):
                return False
        else:
            if not (self.stop < value <= self.start):
                return False
        # Проверяем кратность шагу (остаток от деления)
        return (value - self.start) % self.step == 0

    def __repr__(self) -> str:
        return f"StepRange({self.start}, {self.stop}, {self.step})"
```

Проверка:
```python
print(StepRange.__contains__(numbers, 5))  # True
```
Через собственный `__contains__()` — `O(1)` операций (одно арифметическое вычисление без потери точности `float`, так как `__len__` использует целочисленное деление `//`), а через явный обход — `O(n)`.

### Вопросы для анализа

1. Почему состояние обхода лучше хранить в отдельном объекте?

Если хранить состояние обхода (например, текущий указатель `current`) внутри самого объекта `StepRange`, то этот объект сможет поддерживать только один активный процесс обхода одновременно. Выделение состояния в отдельный класс `StepRangeIterator` позволяет создавать независимые друг от друга итераторы.

2. Что произойдет, если `__iter__()` всегда будет возвращать один и тот же изменяемый итератор?

Пропадет возможность многократного обхода (так как для повторного прохода итератор уже исчерпан).

3. Сколько памяти относительно числа элементов требует `StepRange`?

`StepRange` требует `O(1)` (константный объем) памяти, так как хранит только `start`, `stop` и `step`, вне зависимости от числа элементов.

---

## Задание 3. Генераторы и ленивый конвейер

Создайте `task3.py` и реализуйте генераторы:

```python
from collections import deque
import tracemalloc


def read_measurements(lines):
    """Преобразует непустые строки в вещественные числа."""
    for line in lines:
        line = line.strip()
        if line:
            yield float(line)


def filter_range(values, minimum: float, maximum: float):
    """Пропускает только значения из закрытого диапазона."""
    for value in values:
        if value >= minimum and value <= maximum:
            yield value


def moving_average(values, window_size: int):
    """Выдает скользящее среднее для заданного размера окна."""
    if not isinstance(window_size, int) or isinstance(window_size, bool) or window_size <= 0:
        raise ValueError("window_size должен быть положительным")
    window = deque(maxlen=window_size)
    for value in values:
        window.append(float(value))
        if len(window) == window_size:
            yield sum(window) / window_size


raw_lines = ["10.0", "", "12.5", "100.0", "11.5", "13.0", "9.5"]
print(list(moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)))
```
Вывод:
```
[11.25, 12.0, 12.25, 11.25]
```
Требования:

1. Промежуточные последовательности не преобразуются в списки.
2. Каждая функция выдает данные с помощью `yield`.
3. Окно хранит только минимально необходимое количество последних элементов.
4. Некорректный размер окна отклоняется.
5. Исходная последовательность не изменяется.

Затем:

- получите первые два значения конвейера через `next()`;
- соберите оставшиеся значения в список;
- попробуйте обойти исчерпанный генератор еще раз;
- создайте новый конвейер и сравните поведение.

```python
a = moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)
print(next(a))
print(next(a))
print(list(a))
#print(next(a)) StopIteration

new = moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)
print(list(new))
```
Вывод:
```
11.25
12.0
[12.25, 11.25]
[11.25, 12.0, 12.25, 11.25]
```
Дополнительно создайте:

- список квадратов четных чисел от 1 до 20;
- множество длин непустых строк;
- словарь `число: квадрат` для чисел от 1 до 10;
- генераторное выражение для суммы квадратов большого диапазона.

```python
even_squares = [x**2 for x in range(1, 21) if x % 2 == 0]
print(even_squares)

lengths = {len(s) for s in raw_lines if s}
print(lengths)

dict_squares = {n: n**2 for n in range(1, 11)}
print(dict_squares)

sum_gen = sum(x**2 for x in range(1, 100001))
print(sum_gen)
```
Вывод:
```
[4, 16, 36, 64, 100, 144, 196, 256, 324, 400]
{3, 4, 5}
{1: 1, 2: 4, 3: 9, 4: 16, 5: 25, 6: 36, 7: 49, 8: 64, 9: 81, 10: 100}
333338333350000
```

Объясните различия между включением и генераторным выражением с точки зрения времени вычисления и памяти.

Включение (список) вычисляет и сохраняет весь список целиком в оперативную память сразу в момент выполнения, работает за `O(n)` по памяти и позволяет многократно проходить по списку.
Генераторное выражение вычисляет элементы лениво, по одному значению при запросе, хранит только текущее состояние, работает за `O(1)` по памяти. Нельзя индексировать и повторно обходить.

### Практическое расширение

Создайте универсальные генераторы `take(n, iterable)`, `drop(n, iterable)` и `batch(iterable, size)`. Объедините их с конвейером измерений и сформируйте несколько пакетов обработанных значений. Запрещено преобразовывать весь входной источник в список внутри этих генераторов.

С помощью `tracemalloc` сравните пиковую память ленивого конвейера и варианта, который на каждом этапе создает новый список из 100 000 чисел.

```python
def check(n):
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("n(или size) должен быть целым числом >= 0")


def take(n, iterable):
    check(n)
    it = iter(iterable)
    for i in range(n):
        try:
            yield next(it)
        except StopIteration:
            return


def drop(n, iterable):
    check(n)
    it = iter(iterable)
    for i in range(n):
        try:
            next(it)
        except StopIteration:
            return
    yield from it


def batch(iterable, size):
    check(size)
    current = []
    for item in iterable:
        current.append(item)
        if len(current) == size:
            yield current
            current = []
    if current:
        yield current


# take(n, it) делает ровно n обращений к next() и останавливается
p = moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)
print(list(take(2, p)))
# drop(n, it) пропускает n элементов через next(), затем делает yield из it
dr = moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)
print(list(drop(2, dr)))
# batch(it, size) копит не больше size элементов в буфере, при заполнении отдаёт list и очищает буфер. Остаток отдаётся последним пакетом
bat = moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)
print(list(batch(bat, 2)))

# Совместное объединение конвейера с drop -> take -> batch в одну цепочку
pipe_chain = moving_average(filter_range(read_measurements(raw_lines), 0.0, 50.0), 2)
packets = list(batch(take(3, drop(1, pipe_chain)), 2))
print("Пакеты (drop 1 -> take 3 -> batch по 2):", packets)


mem_test = (str(x**2) for x in range(100_000))


def gen():
    pipe = moving_average(filter_range(read_measurements(mem_test), 0, 100_000), 3)
    for i in pipe:
        pass


def with_lists():
    a = [x**2 for x in range(100_000)]
    b = [float(s) for s in a]
    c = [x for x in b if 0 <= x < 100_000]
    d = [sum(c[i:i + 3]) / 3 for i in range(len(c) - 2)]


tracemalloc.start()
gen()
current, peak = tracemalloc.get_traced_memory()
print('Lazy generator:')
print("Current memory: %.1f KiB" % (current / 1024))
print("Peak memory: %.1f KiB" % (peak / 1024))
tracemalloc.stop()

tracemalloc.start()
with_lists()
current1, peak1 = tracemalloc.get_traced_memory()
print('With lists:')
print("Current memory: %.1f KiB" % (current1 / 1024))
print("Peak memory: %.1f KiB" % (peak1 / 1024))
tracemalloc.stop()
```
Вывод:
```
[11.25, 12.0]
[12.25, 11.25]
[[11.25, 12.0], [12.25, 11.25]]
Пакеты (drop 1 -> take 3 -> batch по 2): [[12.0, 12.25], [11.25]]
Lazy generator:
Current memory: 0.0 KiB
Peak memory: 2.2 KiB
With lists:
Current memory: 2.3 KiB
Peak memory: 7045.4 KiB
```
---

## Задание 4. Модель предметной области

Создайте объектную модель системы сдачи лабораторных работ.

### Класс `Submission`

Оформите класс как `dataclass`. Он должен содержать:

- `student_id: str`;
- `laboratory_id: str`;
- `attempt: int`;
- `score: float`;
- `comment: str = ""`.

Добавьте проверку основных инвариантов в `__post_init__()`:

- идентификаторы не пустые;
- номер попытки положительный;
- результат находится в диапазоне от 0 до 100.

```python
from dataclasses import dataclass


@dataclass(frozen=True)  # делаем неизменяемым
class Submission:
    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        if not self.student_id.strip():
            raise ValueError("student_id не должен быть пустым")
        if not self.laboratory_id.strip():
            raise ValueError("laboratory_id не должен быть пустым")
        if self.attempt <= 0:
            raise ValueError("attempt должен быть положительным числом")
        if not 0 <= self.score <= 100:
            raise ValueError("score должен быть в диапазоне от 0 до 100")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Submission):
            return NotImplemented
        return (
            self.student_id == other.student_id
            and self.laboratory_id == other.laboratory_id
            and self.attempt == other.attempt
            and self.score == other.score
            and self.comment == other.comment
        )
```

### Класс `Student`

Класс должен содержать идентификатор, имя и приватный список работ.

Реализуйте:

- `add_submission()`;
- свойство `submissions`, не позволяющее изменить внутренний список снаружи;
- свойство `average_score`;
- `best_score(laboratory_id)`;
- `__len__()` — количество попыток;
- `__iter__()` — обход работ студента;
- `__str__()` — человекочитаемое представление;
- `__repr__()` — однозначное отладочное представление.

```python
class Student:
    def __init__(self, student_id: str, student_name: str) -> None:
        if not self.is_valid_id(student_id):
            raise ValueError(f"Некорректный ID студента: {student_id!r}")
        if not isinstance(student_name, str) or not student_name.strip():
            raise ValueError("Имя студента не должно быть пустым")
        self.student_id = student_id
        self._submissions: list[Submission] = []
        self.student_name = student_name.strip()

    def add_submission(self, submission: Submission) -> None:
        if submission.student_id != self.student_id:
            raise ValueError(
                f"ID студента в работе ({submission.student_id}) не совпадает с ID текущего студента ({self.student_id})."
            )
        self._submissions.append(submission)

    @property
    def submissions(self):
        """Возвращает кортеж работ, защищая внутренний список от мутаций извне."""
        return tuple(self._submissions)

    @property
    def average_score(self):
        """Вычисляет средний балл по всем попыткам"""
        if not self._submissions:
            return 0.0
        return sum(sub.score for sub in self._submissions) / len(self._submissions)

    def best_score(self, laboratory_id: str):
        """Возвращает максимальный балл по конкретной лабораторной или None, если попыток не было"""
        scores = [sub.score for sub in self._submissions if sub.laboratory_id == laboratory_id]
        return max(scores) if scores else None

    @classmethod
    def from_full_name(cls, student_id: str, student_name: str) -> "Student":
        cleaned_name = " ".join(part.capitalize() for part in student_name.split())
        return cls(student_id=student_id.strip(), student_name=cleaned_name)

    @staticmethod
    def is_valid_id(identifier: str) -> bool:
        return (
            isinstance(identifier, str)
            and bool(identifier)
            and not any(ch.isspace() for ch in identifier)
        )

    @property
    def sorted_submissions(self):
        return sorted(self._submissions, key=lambda x: (x.attempt, x.score))

    def __len__(self):
        return len(self._submissions)

    def __iter__(self):
        return iter(self._submissions)

    def __str__(self):
        return f"Студент: {self.student_name} (ID: {self.student_id}) - попыток: {len(self)}, средний балл: {self.average_score:.2f}"

    def __repr__(self):
        return f"Student(student_id: {self.student_id}, student_name: {self.student_name})"
```

### Класс `Course`

Класс хранит студентов по идентификатору и предоставляет:

- `add_student()`;
- `get_student()`;
- `submit()`;
- `top_students(limit=3)`;
- `__contains__()` для проверки идентификатора студента;
- `__len__()` для числа зарегистрированных студентов;
- `__iter__()` для обхода студентов.

```python
class Course:
    def __init__(self) -> None:
        self._students: dict[str, Student] = {}

    def add_student(self, student: Student):
        if student.student_id in self._students:
            raise ValueError(f"Студент с ID {student.student_id} уже зарегистрирован на курсе")
        self._students[student.student_id] = student

    def get_student(self, student_id: str):
        if student_id not in self._students:
            raise KeyError(f"Студент с ID {student_id} не найден на курсе")
        return self._students[student_id]

    def submit(self, submission: Submission):
        student = self.get_student(submission.student_id)
        student.add_submission(submission)

    def top_students(self, limit: int = 3):
        if limit < 0:
            raise ValueError("Параметр limit не может быть отрицательным")
        ranked = sorted(self._students.values(), key=lambda student: student.average_score, reverse=True)
        return ranked[:limit]

    def __len__(self):
        return len(self._students)

    def __iter__(self):
        return iter(self._students.values())

    def __contains__(self, student_id: str):
        return student_id in self._students
```
Добавлен альтернативный конструктор `Student.from_full_name(student_id, student_name)` и статический метод проверки корректности идентификатора `Student.is_valid_id`.

Дополнительно реализованы сравнение объектов `Submission` по содержимому (`__eq__`) и сортировка работ по номеру попытки и результату (`sorted_submissions`) без изменения исходного списка.

### Анализ архитектуры

В `REPORT.md`:

1. Постройте Mermaid-диаграмму классов.

```mermaid
classDiagram
    class Course {
        -dict~str, Student~ _students
        +add_student(student: Student) None
        +get_student(student_id: str) Student
        +submit(submission: Submission) None
        +top_students(limit: int = 3) list~Student~
        +__contains__(student_id: str) bool
        +__len__() int
        +__iter__() Iterator~Student~
    }

    class Student {
        +str student_id
        +str student_name
        -list~Submission~ _submissions
        +from_full_name(student_id: str, student_name: str)$ Student
        +is_valid_id(identifier: str)$ bool
        +add_submission(submission: Submission) None
        +submissions tuple~Submission~
        +sorted_submissions list~Submission~
        +average_score float
        +best_score(laboratory_id: str) float | None
        +__len__() int
        +__iter__() Iterator~Submission~
        +__str__() str
        +__repr__() str
    }

    class Submission {
        <<dataclass>>
        +str student_id
        +str laboratory_id
        +int attempt
        +float score
        +str comment
        +__post_init__() None
        +__eq__(other: object) bool
    }

    Course o-- Student : хранит
    Student *-- Submission : содержит
```
2. Покажите, где используется композиция.

`Student` -> `Submission`, объект `Student` хранит внутри себя приватный список `_submissions: list[Submission]`. Сданная работа принадлежит студенту и управляется через его методы.

`Course` -> `Student`, объект `Course` хранит словарь `_students: dict[str, Student]` и делегирует студентам обработку их работ в методе `submit()`.

3. Объясните, почему наследование между `Student` и `Submission` было бы некорректным.

Наследование выражает отношение **"является"** (*is-a*):
* Студент не является сданной работой, и сданная работа не является студентом.
* Между ними отношение **"имеет"** (*has-a*): у одного студента может быть много работ (связь "один ко многим").
* Если бы `Student` наследовался от `Submission`, то у студента появились бы бессмысленные атрибуты вроде `attempt` и `laboratory_id`, и он смог бы хранить только одну попытку вместо списка.

4. Объясните, какие инварианты защищает каждый класс.

| Класс | Защищаемые инварианты |
|---|---|
| **`Submission`** | • `student_id` и `laboratory_id` — непустые строки.<br>• `attempt` — строго положительное число (больше 0).<br>• `score` — число строго в диапазоне от `0` до `100`.<br>• При `frozen=True` состояние объекта нельзя изменить после создания. |
| **`Student`** | • `student_id` валиден (`is_valid_id`: без пробелов и не пустой), `student_name` не пустое.<br>• В `_submissions` попадают только работы с совпадающим `student_id`.<br>• Внутренний список `_submissions` защищён от мутаций извне (свойство `submissions` возвращает неизменяемый `tuple`, а `sorted_submissions` возвращает новый список). |
| **`Course`** | • Уникальность студентов: нельзя зарегистрировать двух студентов с одинаковым `student_id`.<br>• Работу через `submit()` можно сдать только за уже зарегистрированного на курсе студента.<br>• Параметр `limit` в `top_students()` не может быть отрицательным. |

5. Приведите примеры работы стандартных функций `len()`, `iter()` и оператора `in` с созданными объектами.

```python
course1 = Course()
s1 = Student("s101", "Иван Петров")
s2 = Student("s102", "Анна Смирнова")

course1.add_student(s1)
course1.add_student(s2)

course1.submit(Submission("s101", "lab_1", attempt=1, score=80.0))
course1.submit(Submission("s101", "lab_1", attempt=2, score=95.0))
course1.submit(Submission("s102", "lab_1", attempt=1, score=90.0))

# Функция len() вызывает __len__
print(len(course1))  # 2 (количество зарегистрированных студентов)
print(len(s1))       # 2 (количество попыток у студента s1)

# Функция iter() и цикл for вызывают __iter__
# Обход студентов на курсе
for student in course:
    print(student.student_name)

# Явное получение итератора по работам студента
sub_iterator = iter(s1)
print(next(sub_iterator))  # Submission(student_id='s101', laboratory_id='lab_1', attempt=1, score=80.0, comment='')
print(next(sub_iterator))  # Submission(student_id='s101', laboratory_id='lab_1', attempt=2, score=95.0, comment='')

# Оператор in вызывает __contains__
print("s101" in course1)  # True
print("s999" in course1)  # False

target = Submission("s101", "lab_1", attempt=2, score=95.0)
print(target in s1)       # True
```
Вывод сценария `task4.py`:
```
Студент: Иван Петров (ID: s101) - попыток: 3, средний балл: 85.17
Student(student_id: s101, student_name: Иван Петров)
Всего попыток: 3
Лучший за lab_1: 95.0
lab_1 (попытка 1): 72.5
lab_1 (попытка 2): 95.0
lab_2 (попытка 1): 88.0
---------
True
s101
Иван Петров
Студент: Иван Петров (ID: s101) - попыток: 0, средний балл: 0.00
True
False
True
False
[(1, 75.0), (1, 95.0), (2, 90.0)]
[(2, 90.0), (1, 75.0), (1, 95.0)]
2
2
Иван Петров
Submission(student_id='s101', laboratory_id='lab_1', attempt=1, score=80.0, comment='')
Submission(student_id='s101', laboratory_id='lab_1', attempt=2, score=95.0, comment='')
True
False
True
```

## Задание 5. Расширяемый журнал учебного курса

На основе задания 4 создайте небольшую объектную систему учета активности студентов.

### Иерархия событий

Создайте абстрактный базовый класс `CourseEvent`:

- абстрактное свойство `student_id`;
- абстрактный метод `describe()`;
- общее поле или свойство времени создания события.

Создайте наследников:

- `SubmissionEvent` — сдача лабораторной работы;
- `AttendanceEvent` — посещение занятия;
- `CommentEvent` — текстовая обратная связь.

Каждый класс должен реализовать `describe()` и содержать только относящиеся к нему данные.
```python
from abc import ABC, abstractmethod
from datetime import datetime, date
from task4 import Student, Submission


class CourseEvent(ABC):
    """Общая информация о событиях курса"""
    @property
    @abstractmethod
    def created_at(self) -> datetime:
        """Время создания события (только для чтения)"""
        pass

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Идентификатор студента, к которому относится событие"""
        pass

    @abstractmethod
    def describe(self) -> str:
        """Человекочитаемое описание события"""
        pass


class SubmissionEvent(CourseEvent):
    """Сдача работы"""
    def __init__(self, submission: Submission):
        super().__init__()
        self.submission = submission
        self._created_at = datetime.now()

    @property
    def student_id(self) -> str:
        return self.submission.student_id

    @property
    def created_at(self) -> datetime:
        return self._created_at

    def describe(self):
        return f'Сдача. Студент {self.student_id} сдал {self.submission.laboratory_id}, попытка {self.submission.attempt}. Дата: {self.created_at}'


class AttendanceEvent(CourseEvent):
    """Посещение"""
    def __init__(self, student_id, att_date):
        super().__init__()
        self.att_date = att_date
        self._student_id = student_id
        self._created_at = datetime.now()

    @property
    def student_id(self):
        return self._student_id

    @property
    def created_at(self):
        return self._created_at

    def describe(self):
        return f"Посещение. id студента: {self.student_id}. Создан: {self.created_at}. Дата посещения: {self.att_date}"


class CommentEvent(CourseEvent):
    """Событие с комментарием"""
    def __init__(self, student_id, comment):
        super().__init__()
        self.comment = comment
        self._student_id = student_id
        self._created_at = datetime.now()

    @property
    def student_id(self):
        return self._student_id

    @property
    def created_at(self):
        return self._created_at

    def describe(self):
        return f"Комментарий: {self.comment}. id студента: {self.student_id}. Создан: {self.created_at}"
```
### Класс `CourseJournal`

Журнал должен:

1. Хранить события в порядке добавления.
2. Поддерживать `len(journal)`.
3. Поддерживать обход `for event in journal`.
4. Поддерживать доступ по индексу и срезу через `__getitem__()`.
5. Иметь информативные `__str__()` и `__repr__()`.
6. Предоставлять генератор `events_for_student(student_id)`.
7. Предоставлять генератор `events_by_type(event_type)`.
8. Предоставлять метод `summary()`, возвращающий агрегированные данные без раскрытия внутреннего изменяемого списка.

```python
class CourseJournal:
    """Журнал событий"""
    def __init__(self):
        self._events: list[CourseEvent] = []

    def __len__(self):
        return len(self._events)

    def __iter__(self):
        return iter(self._events)

    def __getitem__(self, item):
        return self._events[item]

    def add_event(self, event: CourseEvent):
        self._events.append(event)

    def events_for_student(self, student_id):
        """Генератор событий для конкретного студента."""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type):
        """Генератор событий определённого типа"""
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def __str__(self):
        return f"Журнал курса ({len(self)} событий)"

    def __repr__(self):
        return f"CourseJournal(events={len(self)})"

    def summary(self):
        """Возвращает сводку без раскрытия внутреннего списка"""
        by_type = {}
        by_student = {}
        for event in self._events:
            type_name = type(event).__name__
            by_type[type_name] = by_type.get(type_name, 0) + 1
            by_student[event.student_id] = by_student.get(event.student_id, 0) + 1
        return {
            "by_type": by_type,
            "by_student": by_student,
            "total_events": len(self._events),
            "unique_students": len(by_student),
        }
```
### Полиморфная обработка

Напишите функцию:

```python
def render_timeline(events) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события."""
```

Функция не должна проверять конкретный тип каждого события цепочкой `isinstance`. Она должна опираться на общий интерфейс.
```python
def render_timeline(events) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события."""
    res = []
    for event in sorted(events, key=lambda event: event.created_at):
        res.append(event.describe())
    return "\n".join(res)
```

### Пользовательский протокол

Создайте класс `ScoreView`, который лениво обходит только результаты событий сдачи. Он должен быть отдельным итерируемым объектом и поддерживать повторный обход.

```python
class ScoreView:
    """Ленивое представление результатов только для событий сдачи."""
    def __init__(self, events) -> None:
        self._events = events

    def __iter__(self):
        for event in self._events:
            if isinstance(event, SubmissionEvent):
                yield event.submission.score
```

### Демонстрационный сценарий

Создайте не менее:

- трех студентов;
- десяти событий разных типов;
- двух попыток сдачи одной работы;
- выборки событий одного студента;
- выборки событий одного типа;
- среза журнала;
- временной шкалы;
- расчета статистики по `ScoreView`.

```python
# 1. Создаём 3 студентов
s1 = Student("s101", "Иван Петров")
s2 = Student("s102", "Анна Смирнова")
s3 = Student("s103", "Дмитрий Соколов")

# 2. Создаём журнал и добавляем 10 событий разных типов (включая 2 попытки сдачи одной работы lab_1 от студента s101)
journal = CourseJournal()

journal.add_event(AttendanceEvent(s1.student_id, date(2026, 5, 1)))
journal.add_event(AttendanceEvent(s2.student_id, date(2026, 5, 1)))
journal.add_event(AttendanceEvent(s3.student_id, date(2026, 5, 1)))

journal.add_event(SubmissionEvent(Submission(s1.student_id, "lab_1", attempt=1, score=65.0)))
journal.add_event(CommentEvent(s1.student_id, "Нужно доработать проверку инвариантов"))
journal.add_event(SubmissionEvent(Submission(s1.student_id, "lab_1", attempt=2, score=95.0)))

journal.add_event(SubmissionEvent(Submission(s2.student_id, "lab_1", attempt=1, score=88.5)))
journal.add_event(CommentEvent(s2.student_id, "Чистый код, отличная работа!"))

journal.add_event(SubmissionEvent(Submission(s3.student_id, "lab_1", attempt=1, score=74.0)))
journal.add_event(CommentEvent(s3.student_id, "Добавьте тесты для граничных случаев"))

# 3. Выборка событий одного студента (генератор)
print("=== События студента s103 ===")
for event in journal.events_for_student("s103"):
    print(" ", event.describe())

# 4. Выборка событий одного типа (генератор)
print("\n=== Все комментарии ===")
for event in journal.events_by_type(CommentEvent):
    print(" ", event.describe())

# 5. Срез журнала
print("\n=== Срез журнала [3:6] ===")
for event in journal[3:6]:
    print(" ", event.describe())

# 6. Временная шкала (полиморфная обработка)
print("\n=== Временная шкала всего курса ===")
print(render_timeline(journal))

# 7. Расчёт статистики по ScoreView (с проверкой повторного обхода)
scores = ScoreView(journal)

# Первый проход
count = sum(1 for i in scores)
# Второй проход
total = sum(scores)
# Третий и четвёртый проходы
min_score = min(scores)
max_score = max(scores)
avg_score = total / count if count else 0.0

print("\n=== Статистика по ScoreView ===")
print(f"Всего сдач: {count}")
print(f"Мин: {min_score}, Макс: {max_score}, Средний: {avg_score:.2f}")
print(f"Повторный обход (список): {list(scores)}")
```
В отчете сравните три механизма расширения поведения: наследование, композицию и протоколы Python. Объясните, какой механизм использован в каждой части решения и почему.

Наследование (отношение «является» (*is-a*)) задаёт строгий общий контракт через базовый класс (`ABC`) и позволяет переиспользовать общий код.

В композиции (отношение «содержит» (*has-a*)) один объект включает в себя другие и делегирует им работу. Легко менять части независимо друг от друга.

Протоколы Python («ведёт себя как» (*behaves-like*)) подразумевают реализацию магических методов (`__iter__`, `__len__`, `__getitem__`). Встраивает классы в стандартные функции и синтаксис Python без общего предка.

- **Наследование** — иерархия `CourseEvent`: `SubmissionEvent`, `AttendanceEvent`, `CommentEvent`, `DeadlineEvent` (все классы логически являются событиями курса).
- **Композиция** — `Student` + `Submission`, `Course` + `Student`, `CourseJournal` + `CourseEvent`, `SubmissionEvent` + `Submission`, `ScoreView` + `CourseJournal`, `FilteredJournalView` + `CourseJournal` (объекты хранят части или оборачивают источник событий и предикат).
- **Протоколы Python** — `CourseJournal`, `Student`, `Course`, `Submission`, `ScoreView`, `FilteredJournalView`, `render_timeline`.

### Практическое расширение

Добавьте новый тип `DeadlineEvent`, не изменяя `render_timeline()`. Затем создайте класс `FilteredJournalView`, который принимает журнал и предикат и лениво предоставляет только подходящие события. Покажите фильтрацию через именованную функцию и `lambda`, а также повторный обход представления.

```python
class DeadlineEvent(CourseEvent):
    """Событие с информацией о сроке сдачи работы."""
    def __init__(self, student_id: str, laboratory_id: str, deadline: date) -> None:
        self._student_id = student_id
        self.laboratory_id = laboratory_id
        self.deadline = deadline
        self._created_at = datetime.now()

    @property
    def student_id(self) -> str:
        return self._student_id

    @property
    def created_at(self) -> datetime:
        return self._created_at

    def describe(self) -> str:
        return f"Дедлайн. Студент {self.student_id}, работа {self.laboratory_id}. Срок сдачи: {self.deadline}"


class FilteredJournalView:
    """Ленивое фильтруемое представление журнала событий."""

    def __init__(self, journal, predicate) -> None:
        self._journal = journal
        self._predicate = predicate

    def __iter__(self):
        for event in self._journal:
            if self._predicate(event):
                yield event


# Добавляем события дедлайнов в существующий журнал
journal.add_event(DeadlineEvent("s101", "lab_5", date(2026, 5, 20)))
journal.add_event(DeadlineEvent("s102", "lab_5", date(2026, 5, 20)))

# 1. Полиморфизм: render_timeline() работает с DeadlineEvent без изменений
print("=== Временная шкала с учётом DeadlineEvent ===")
print(render_timeline(journal))

# 2. Фильтрация через именованную функцию (сдачи с баллом >= 85)
def is_high_score_submission(event: CourseEvent) -> bool:
    return isinstance(event, SubmissionEvent) and event.submission.score >= 85.0

high_scores_view = FilteredJournalView(journal, is_high_score_submission)
print("\n=== Сдачи с высоким баллом (именованная функция) ===")
print(render_timeline(high_scores_view))

# 3. Фильтрация через lambda (все дедлайны конкретного студента)
s101_deadlines = FilteredJournalView(
    journal,
    lambda event: isinstance(event, DeadlineEvent) and event.student_id == "s101",
)
print("\n=== Дедлайны студента s101 (lambda) ===")
for event in s101_deadlines:
    print(" ", event.describe())

# 4. Проверка повторного обхода одного и того же представления
first_pass = [event.describe() for event in high_scores_view]
second_pass = [event.describe() for event in high_scores_view]

print("\n=== Повторный обход FilteredJournalView ===")
print(f"Первый проход: {len(first_pass)} событий")
print(f"Второй проход: {len(second_pass)} событий")
assert first_pass == second_pass
```

Вывод демонстрационного сценария `task5.py`:
```text
=== События студента s103 ===
  Посещение. id студента: s103. Создан: 2026-12-09 13:23:43.231334. Дата посещения: 2026-05-01
  Сдача. Студент s103 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231349
  Комментарий: Добавьте тесты для граничных случаев. id студента: s103. Создан: 2026-12-09 13:23:43.231350

=== Все комментарии ===
  Комментарий: Нужно доработать проверку инвариантов. id студента: s101. Создан: 2026-12-09 13:23:43.231340
  Комментарий: Чистый код, отличная работа!. id студента: s102. Создан: 2026-12-09 13:23:43.231346
  Комментарий: Добавьте тесты для граничных случаев. id студента: s103. Создан: 2026-12-09 13:23:43.231350

=== Срез журнала [3:6] ===
  Сдача. Студент s101 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231339
  Комментарий: Нужно доработать проверку инвариантов. id студента: s101. Создан: 2026-12-09 13:23:43.231340
  Сдача. Студент s101 сдал lab_1, попытка 2. Дата: 2026-12-09 13:23:43.231343

=== Временная шкала всего курса ===
Посещение. id студента: s101. Создан: 2026-12-09 13:23:43.231314. Дата посещения: 2026-05-01
Посещение. id студента: s102. Создан: 2026-12-09 13:23:43.231332. Дата посещения: 2026-05-01
Посещение. id студента: s103. Создан: 2026-12-09 13:23:43.231334. Дата посещения: 2026-05-01
Сдача. Студент s101 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231339
Комментарий: Нужно доработать проверку инвариантов. id студента: s101. Создан: 2026-12-09 13:23:43.231340
Сдача. Студент s101 сдал lab_1, попытка 2. Дата: 2026-12-09 13:23:43.231343
Сдача. Студент s102 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231345
Комментарий: Чистый код, отличная работа!. id студента: s102. Создан: 2026-12-09 13:23:43.231346
Сдача. Студент s103 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231349
Комментарий: Добавьте тесты для граничных случаев. id студента: s103. Создан: 2026-12-09 13:23:43.231350

=== Статистика по ScoreView ===
Всего сдач: 4
Мин: 65.0, Макс: 95.0, Средний: 80.62
Повторный обход (список): [65.0, 95.0, 88.5, 74.0]

=== Временная шкала с учётом DeadlineEvent ===
Посещение. id студента: s101. Создан: 2026-12-09 13:23:43.231314. Дата посещения: 2026-05-01
Посещение. id студента: s102. Создан: 2026-12-09 13:23:43.231332. Дата посещения: 2026-05-01
Посещение. id студента: s103. Создан: 2026-12-09 13:23:43.231334. Дата посещения: 2026-05-01
Сдача. Студент s101 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231339
Комментарий: Нужно доработать проверку инвариантов. id студента: s101. Создан: 2026-12-09 13:23:43.231340
Сдача. Студент s101 сдал lab_1, попытка 2. Дата: 2026-12-09 13:23:43.231343
Сдача. Студент s102 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231345
Комментарий: Чистый код, отличная работа!. id студента: s102. Создан: 2026-12-09 13:23:43.231346
Сдача. Студент s103 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231349
Комментарий: Добавьте тесты для граничных случаев. id студента: s103. Создан: 2026-12-09 13:23:43.231350
Дедлайн. Студент s101, работа lab_5. Срок сдачи: 2026-05-20
Дедлайн. Студент s102, работа lab_5. Срок сдачи: 2026-05-20

=== Сдачи с высоким баллом (именованная функция) ===
Сдача. Студент s101 сдал lab_1, попытка 2. Дата: 2026-12-09 13:23:43.231343
Сдача. Студент s102 сдал lab_1, попытка 1. Дата: 2026-12-09 13:23:43.231345

=== Дедлайны студента s101 (lambda) ===
  Дедлайн. Студент s101, работа lab_5. Срок сдачи: 2026-05-20

=== Повторный обход FilteredJournalView ===
Первый проход: 2 событий
Второй проход: 2 событий
```

Вывод о связи Python Data Model со встроенными операциями языка:

Python Data Model — это единый набор протоколов на основе специальных методов, через который пользовательские классы напрямую интегрируются во встроенные операции, операторы и функции языка.
То есть реализация магических методов внутри классов позволяет пользовательским объектам вести себя так же, как встроенным коллекциям.

---

## Результаты

После выполнения работы я научился:

- различать iterable и iterator;
- применять `iter()`, `next()` и протокол `StopIteration`;
- создавать собственные итераторы и генераторы;
- объяснять ленивое выполнение и одноразовость генератора;
- использовать list-, set- и dict-comprehension;
- проектировать классы с осмысленной ответственностью;
- применять композицию и наследование;
- использовать `dataclass`, `@property`, `@classmethod` и `@staticmethod`;
- реализовывать специальные методы Python Data Model;
- создавать пользовательский объект, совместимый со стандартными функциями Python.
