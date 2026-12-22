# Лабораторная работа № 5. Итоговое консольное приложение «CourseTracker»

## Цель работы

Собрать основные темы курса по Python в одном многофайловом консольном приложении **CourseTracker**: от базовых типов, ссылочной модели и алгоритмов до итераторов, генераторов, классов, исключений, файлов JSON/CSV, логирования, декораторов, контекстных менеджеров и тестов на `pytest`.


## Структура проекта

Приложение запускается командой `python -m course_tracker`. Весь код собран в 6 файлах внутри `course_tracker/`:

- `__init__.py` — версия пакета (`VERSION = "1.0"`)
- `__main__.py` — точка входа: включает `tracemalloc`, логирование, загружает `data/state.json` и запускает CLI
- `models.py` — свои исключения (`CourseTrackerError` и наследники), проверки полей, классы `Student`, `LaboratoryWork`, `Submission`, `SubmissionHistory`, `SubmissionHistoryIterator` и `Course`
- `storage.py` — загрузка и безопасное сохранение `data/state.json` (через `.tmp` и `os.replace()`), чтение и запись CSV/JSON
- `services.py` — настройка логов, декоратор `@log_operation`, замер памяти (`sys.getsizeof()` и `tracemalloc`), контекстный менеджер `CourseTransaction` и класс `CourseService`
- `cli.py` — интерактивная командная строка (`shlex.split()` + `match/case`), в которой нет бизнес-расчётов.


## 1. Диаграмма классов


```mermaid
classDiagram
    class Student {
        <<студент>>
        +student_id, full_name, group
        +is_active
    }

    class LaboratoryWork {
        <<лабораторная работа>>
        +laboratory_id, title, max_score
        +deadline, tags: set
    }

    class Submission {
        <<попытка сдачи>>
        +student_id, laboratory_id
        +attempt, score, status
    }

    class SubmissionHistory {
        <<история попыток>>
        +__iter__(), __len__()
        +by_status(), best()
    }

    class SubmissionHistoryIterator {
        <<итератор истории>>
        +__iter__(), __next__()
    }

    class Course {
        <<курс и коллекции данных>>
        -_students: dict
        -_labs: dict
        -_submissions: list
        +add_*(), get_*(), create_snapshot()
    }

    class CourseStorage {
        <<чтение и запись JSON>>
        +load(), save()
    }

    class CourseTransaction {
        <<откат при ошибке>>
        +__enter__(), __exit__()
    }

    class CourseService {
        <<вся логика и отчёты>>
        +add_*(), submit(), top_students()
        +import_*(), export_*(), undo()
    }

    class CourseTrackerCLI {
        <<консольный интерфейс>>
        +run(), dispatch()
    }

    Course *-- Student
    Course *-- LaboratoryWork
    Course *-- Submission
    SubmissionHistory ..> SubmissionHistoryIterator : создаёт
    Course ..> SubmissionHistory : возвращает
    CourseService --> Course : управляет
    CourseService --> CourseStorage : сохраняет
    CourseService ..> CourseTransaction : использует
    CourseTrackerCLI --> CourseService : вызывает
```


## 2. Диаграмма зависимостей модулей


```mermaid
flowchart TD
    INIT["__init__.py"]
    MAIN["__main__.py"]
    CLI["cli.py"]
    SRV["services.py"]
    STG["storage.py"]
    MOD["models.py"]

    MAIN --> CLI
    MAIN --> SRV
    MAIN --> STG
    MAIN --> MOD

    CLI --> INIT
    CLI --> MOD

    SRV --> STG
    SRV --> MOD

    STG --> MOD
```


## 3. Обоснование выбора коллекций

| Коллекция | Где используется | Почему выбрана | Сложность |
| --- | --- | --- | --- |
| `dict` | `Course._students`, `Course._labs` | Быстрый поиск и проверка дубликатов по `student_id` и `laboratory_id`, плюс сохраняется порядок добавления | Поиск/вставка: `O(1)` |
| `list` | `Course._submissions` | Удобно добавлять попытки в конец и хранить их по порядку | `append`: `O(1)`, обход: `O(M)` |
| `set` | `LaboratoryWork.tags` | Автоматически убирает повторы тегов | Проверка `in`: `O(1)` |
| `tuple` | `SubmissionHistory._items` | Неизменяемая копия истории, чтобы несколько итераторов спокойно читали её одновременно | Доступ по индексу: `O(1)` |
| `set` | `get_missing_labs`, отчёты | Быстрая проверка, сдана ли работа, без вложенного цикла | `add` / `in`: `O(1)` |


## 4. Псевдокод и сложность алгоритма

Рейтинг студентов с учётом одинаковых баллов (`top_students`)

Нужно отсортировать студентов, у которых есть хотя бы одна несброшенная (неотклонённая) попытка, по убыванию среднего балла. Если несколько человек набрали одинаковый балл, они получают одно место, а если ничья попала на границу `limit`, программа не обрезает остальных.

```text
функция top_students(course, limit):
    reports = []
    для каждого student из list_students():
        rep = build_student_report(student.student_id)
        если rep["completed_labs"] > 0:
            reports.append(rep)

    отсортировать reports по (-average_score, -completed_labs, student_id)

    result = []
    rank = 1
    для i от 0 до len(reports) - 1:
        rep = reports[i]
        если i > 0 и балл не равен баллу reports[i - 1]:
            rank = i + 1
        если len(result) >= limit и балл не равен баллу result[-1]:
            выйти из цикла
        добавить (rank, student, average_score, ...) в result
    вернуть result
```

**Сложность:**

`S` — число студентов, `L` — число работ, `M` — число попыток. Сбор отчётов занимает `O(S * (L + M))`, сортировка Timsort — `O(S log S)`, проход по списку — `O(S)`. Итого: **`O(S * (L + M) + S log S)`**. По памяти: **`O(S * L)`**.



## 5. Схема ссылок текущего состояния и снимка

В Python списки и словари хранят ссылки на объекты. Если сделать поверхностную копию (`copy.copy`), то словари будут новыми, а объекты `Student` и `Submission` внутри останутся общими — изменение студента испортит и снимок. Поэтому для снимков и `undo` используется `copy.deepcopy()`.

```mermaid
flowchart LR
    subgraph LIVE["Текущий курс (service.course)"]
        C1["Course #1"]
        D1["_students: dict #1"]
        S1["_submissions: list #1"]
        ST1["Student s001 (is_active=False)"]
        SUB1["Submission #1 (accepted)"]
        C1 --> D1 --> ST1
        C1 --> S1 --> SUB1
    end

    subgraph SNAP["Снимок (snapshots)"]
        C2["Course #2"]
        D2["_students: dict #2"]
        S2["_submissions: list #2"]
        ST2["Student s001 (is_active=True)"]
        SUB2["Submission #1 (submitted)"]
        C2 --> D2 --> ST2
        C2 --> S2 --> SUB2
    end

    C1 <-.->|"copy.deepcopy() — объекты не общие"| C2
```

В `Course.restore_from(snapshot)` тоже вызывается `copy.deepcopy(snapshot)`, чтобы после восстановления текущий курс и сохранённый снимок снова не начали ссылаться на одни и те же объекты.


## 6. Сравнение памяти списка и генератора

В модуле `services.py` используются `sys.getsizeof()` (размер самого контейнера) и `tracemalloc` (реальное выделение памяти с учётом вложенных объектов).

| Записей `N` | `sys.getsizeof(list)` | `sys.getsizeof(gen)` | Пик `list` (`tracemalloc`) | Пик `gen` (`tracemalloc`) | Во сколько раз экономнее |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 000 | 8 856 Б | 336 Б | 549 126 Б (536.3 КБ) | 2 102 Б (2.05 КБ) | ~261.2x |
| 5 000 | 41 880 Б | 336 Б | 2 782 150 Б (2.65 МБ) | 2 104 Б (2.05 КБ) | ~1322.3x |
| 10 000 | 85 176 Б | 336 Б | 5 575 448 Б (5.32 МБ) | 2 106 Б (2.06 КБ) | ~2647.4x |
| 25 000 | 219 064 Б | 336 Б | 13 989 336 Б (13.34 МБ) | 2 108 Б (2.06 КБ) | ~6636.3x |

Вывод: список хранит сразу все `N` словарей в памяти (`O(N)`), а генератор выдаёт по одной записи за раз и держит постоянный пик (`O(1)`, около 2 КБ). Также видно, что `sys.getsizeof(list)` считает только массив ссылок (85 КБ при `N = 10 000`), а настоящую память со всеми словарями и строками показывает `tracemalloc` (~5.32 МБ).


## 7. Иерархия исключений

Все ошибки приложения наследуются от `CourseTrackerError` (описаны в начале `models.py`), поэтому в `cli.py` их удобно ловить одним блоком `except CourseTrackerError as exc` и показывать пользователю понятное сообщение без падения программы.

```text
Exception
└── CourseTrackerError
    ├── ValidationError       — неверные данные (пустой ID, пробелы, балл вне диапазона, дата)
    ├── EntityNotFoundError   — студент, работа или попытка не найдены
    ├── DuplicateEntityError  — попытка добавить уже существующий ID
    ├── InactiveStudentError  — сдача от деактивированного студента
    ├── StorageError          — ошибка чтения/записи или битый JSON
    ├── ImportExportError     — ошибка при импорте/экспорте CSV или JSON
    ├── SnapshotError         — нет снимков или пустая история undo
    └── CommandError          — неизвестная команда или неверные аргументы
```


## 8. Безопасное сохранение и транзакция

### 8.1. Безопасное сохранение (`storage.py`)

Функция `safe_write()` не пишет напрямую в `data/state.json`:

1. Сначала записывает весь текст во временный файл `state.json.tmp` в той же папке.
2. Делает `flush()` и `os.fsync()`.
3. Подменяет основной файл командой `os.replace(tmp_path, path)`.
4. Если произошла ошибка, временный файл удаляется, а старый `state.json` остаётся целым.

### 8.2. Транзакция (`services.py`)

Класс `CourseTransaction` работает через `with`:

- в `__enter__` делает глубокую копию курса (`self.backup = self.service.course.create_snapshot()`);
- в `__exit__`, если возникло исключение (`exc_type is not None`), восстанавливает курс из `self.backup` и пишет предупреждение в лог;
- если ошибок не было, кладёт `self.backup` в стек `undo_stack`.

## 9. Пример работы консоли

Первый запуск:

```text
CourseTracker 1.0
Введите help для просмотра команд.

course-tracker> student add s001 "Анна Смирнова" P3120
Студент s001 добавлен.
course-tracker> lab add lab_01 "Базовые типы" 100 2026-10-15 python,types "Работа с типами данных"
Лабораторная работа lab_01 добавлена.
course-tracker> lab add lab_02 "Коллекции и алгоритмы" 100 2026-10-25 python,collections "Списки и словари"
Лабораторная работа lab_02 добавлена.
course-tracker> submit s001 lab_01 87.5 "Первая попытка"
Сохранена попытка № 1.
course-tracker> submission accept s001 lab_01 1
Попытка принята.
course-tracker> report student s001
Анна Смирнова (P3120, активен)
Выполнено работ: 1/2 (принято: 1)
Число попыток: 1
Лучший результат: 87.50/100
Средний результат: 87.50
Прогресс по работам:
  - lab_01: 87.50
  - lab_02: не сдана
Несданные работы: lab_02
course-tracker> memory
Студенты: 1
Работы: 2
Попытки: 1
Снимки: undo=5, ручных=0
Коллекции (sys.getsizeof): students=184 Б, labs=184 Б, submissions=88 Б (всего: 456 Б)
Текущая память: 33.08 КБ (33877 Б)
Пиковая память: 38.25 КБ (39168 Б)
course-tracker> save
Данные сохранены.
course-tracker> exit
Работа завершена.
```

Второй запуск (загрузка `state.json`, импорт CSV с ошибочными строками, отчёты, рейтинг с ничьёй, `snapshot`/`undo`, память и неизвестная команда):

```text
course-tracker> import students data/students.csv
Импорт студентов: принято 3, отклонено 3.
  Строка 5: Поле student_id не должно быть пустым
  Строка 6: Поле student_id не должно содержать пробелов: 's 005'
  Строка 7: Студент s002 уже зарегистрирован
course-tracker> import submissions data/submissions.csv
Импорт попыток: принято 3, отклонено 3.
  Строка 5: Балл 150 вне допустимого диапазона [0; 100]
  Строка 6: Студент s999 не найден
  Строка 7: Нечисловой балл: 'abc'
course-tracker> report group
Отчёт: Все группы
Студентов: 4 (активных: 4)
Лабораторных работ: 2
Всего попыток: 6
Лучший результат: 96.00
Средний результат: 88.80
Прогресс выполнения: 62.5%
Распределение результатов:
  0-59%: 0
  60-74%: 0
  75-89%: 2
  90-100%: 3
Средний балл по группам:
  P3120: 91.88
  P3121: 84.25
course-tracker> top 2
Рейтинг студентов (топ 2):
  #1 s002 Иван Петров (P3120) — средний: 92.00, работ: 1/2, попыток: 1
  #1 s003 Мария Соколова (P3121) — средний: 92.00, работ: 1/2, попыток: 1
course-tracker> memory profile
Сравнение памяти (10000 записей):
  Список:    sizeof=83.18 КБ (85176 Б), пик=3.20 МБ (3357782 Б)
  Генератор: sizeof=336 Б, пик=1.77 КБ (1816 Б)
  Экономия генератора по пику: ~1849.0x (сумма совпала: True)
course-tracker> abrakadabra
Ошибка: Неизвестная команда: abrakadabra. Введите help.
```


## 10. Тестирование (`pytest`)


| № | Тест | Что проверяет | Результат |
| :-: | --- | --- | :-: |
| 1 | `test_student_is_created` | Создание корректного студента | PASSED |
| 2 | `test_student_rejects_empty_id_or_name` | Пустой ID, пробел в ID, пустое имя | PASSED |
| 3 | `test_lab_is_created_with_normalized_tags` | Создание работы и нормализация тегов | PASSED |
| 4 | `test_lab_rejects_bad_score_and_empty_tag` | `max_score <= 0` и пустой тег | PASSED |
| 5 | `test_submission_rejects_too_large_score` | Балл 101 выше максимума | PASSED |
| 6 | `test_submission_rejects_negative_and_bool` | Отрицательный балл и передача `True` | PASSED |
| 7 | `test_course_special_methods_and_duplicate` | `len`, `in`, `[]`, `for` и дубликат студента | PASSED |
| 8 | `test_submission_history_independent_iteration` | Два независимых итератора и повторный обход | PASSED |
| 9 | `test_duplicate_student_is_rejected` | Повторная регистрация в `CourseService` | PASSED |
| 10 | `test_multiple_attempts_and_best_score` | Автонумерация 3 попыток и лучший балл `92.5` | PASSED |
| 11 | `test_submit_rejects_score_above_lab_max` | Балл 55 при максимуме работы 50 | PASSED |
| 12 | `test_student_average_score` | Средний балл (лучшие 90 и 80 -> `85.0`) | PASSED |
| 13 | `test_missing_labs_list` | Несданные работы (включая отклонённую) | PASSED |
| 14 | `test_top_students_with_tie` | Два лидера с одинаковым баллом при `top(1)` | PASSED |
| 15 | `test_deactivated_student_keeps_history` | Деактивация сохраняет историю и запрещает `submit` | PASSED |
| 16 | `test_snapshot_and_undo` | Независимость снимка, `undo` и пустой стек | PASSED |
| 17 | `test_transaction_rollback_on_error` | Откат при исключении внутри транзакции | PASSED |

Вывод запуска `python -m pytest`:

```text
========================================================================================= test session starts =========================================================================================
platform win32 -- Python 3.13.3, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\ASUS\Documents\GitHub\fai_topit_fundamentals_of_programming\solutions\lab_05
collected 17 items                                                                                                                                                                                     

tests\test_models.py ........                                                                                                                                                                    [ 47%]
tests\test_services.py .........                                                                                                                                                                 [100%]

========================================================================================= 17 passed in 0.06s ==========================================================================================
```


## 11. Два найденных и исправленных дефекта

1. Ошибка в методе получения студента, при которой возвращался весь словарь студентов вместо объекта конкретного студента.

2. Ошибка при формировании пути для экспорта файла, когда пустая директория могла приводить к некорректной обработке пути.

## 12. Вывод о применении тем всех разделов курса

В ходе лабораторной работы было разработано консольное приложение Course Tracker для управления студентами, лабораторными работами и результатами их выполнения.

В процессе разработки были применены принципы объектно-ориентированного программирования, словари, списки и множества, работа с JSON и CSV, обработка исключений, логирование, контекстные менеджеры, декораторы и автоматическое тестирование.

Реализованы сохранение состояния между запусками, создание и восстановление снимков, отмена изменений, формирование отчётов и анализ использования памяти.