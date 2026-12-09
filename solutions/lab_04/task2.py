from __future__ import annotations
from math import ceil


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


if __name__ == "__main__":
    print(list(StepRange(0, 5, 1)))
    print(len(StepRange(0, 5, 1)))

    print(list(StepRange(5, 0, -1)))
    print(len(StepRange(5, 0, -1)))

    print(list(StepRange(0, 0, 1)))
    print(len(StepRange(0, 0, 1)))

    print(list(StepRange(0, 5, -1)))
    print(len(StepRange(0, 5, -1)))

    print('---------')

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

    print(StepRange.__contains__(numbers, 5))