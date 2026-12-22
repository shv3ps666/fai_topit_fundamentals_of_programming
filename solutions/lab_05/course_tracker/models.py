import copy
from dataclasses import dataclass, field
from datetime import date, datetime


#Иерархия исключений

class CourseTrackerError(Exception):
    #Базовая ошибка приложения
    pass


class ValidationError(CourseTrackerError):
    #Некорректные данные или нарушение правил предметной области
    pass


class EntityNotFoundError(CourseTrackerError):
    #Студент, лабораторная работа или попытка не найдены
    pass


class DuplicateEntityError(CourseTrackerError):
    #Такой идентификатор уже существует
    pass


class InactiveStudentError(CourseTrackerError):
    #Неактивный студент не может сдавать новые попытки
    pass


class StorageError(CourseTrackerError):
    #Ошибка загрузки или сохранения файла состояния
    pass


class ImportExportError(CourseTrackerError):
    #Ошибка чтения или записи CSV/JSON при импорте и экспорте
    pass


class SnapshotError(CourseTrackerError):
    #Нет снимков для восстановления или действий для отмены
    pass


class CommandError(CourseTrackerError):
    #Неизвестная команда или неверные аргументы
    pass


#Вспомогательные проверки

VALID_STATUSES = ("submitted", "accepted", "rejected")


def check_id(value, field_name):
    #Проверяет, что идентификатор не пустой и без пробелов
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Поле {field_name} не должно быть пустым")
    if any(ch.isspace() for ch in value):
        raise ValidationError(f"Поле {field_name} не должно содержать пробелов: {value!r}")
    return value


def check_text(value, field_name):
    #Проверяет непустую строку и убирает лишние пробелы по краям
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Поле {field_name} не должно быть пустым")
    return value.strip()


def parse_date(value, field_name):
    #Приводит строку YYYY-MM-DD или date к объекту date
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            raise ValidationError(f"Некорректная дата в {field_name}: {value!r} (нужен формат YYYY-MM-DD)")
    raise ValidationError(f"Поле {field_name} должно быть датой")


def parse_datetime(value, field_name):
    #Приводит строку ISO или datetime к объекту datetime
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.strip())
        except ValueError:
            raise ValidationError(f"Некорректная дата/время в {field_name}: {value!r}")
    raise ValidationError(f"Поле {field_name} должно быть объектом datetime")


def normalize_tags(tags):
    #Нормализует теги в множество set уникальных непустых строк в нижнем регистре
    if tags is None:
        return set()
    if isinstance(tags, str):
        if not tags.strip():
            return set()
        raw_tags = tags.split(",")
    else:
        try:
            raw_tags = list(tags)
        except TypeError:
            raise ValidationError("Теги должны быть строкой или коллекцией строк")

    result = set()
    for tag in raw_tags:
        if not isinstance(tag, str):
            raise ValidationError("Каждый тег должен быть строкой")
        clean = tag.strip().lower()
        if not clean:
            raise ValidationError("Теги не должны содержать пустых значений")
        result.add(clean)
    return result


def check_status(value):
    #Проверяет допустимый статус попытки
    if not isinstance(value, str):
        raise ValidationError("Статус должен быть строкой")
    status = value.strip().lower()
    if status not in VALID_STATUSES:
        allowed = ", ".join(VALID_STATUSES)
        raise ValidationError(f"Недопустимый статус {value!r}. Можно: {allowed}")
    return status


#Основные модели

@dataclass
class Student:
    #Студент учебного курса

    student_id: str
    full_name: str
    group: str
    registered_at: date = field(default_factory=date.today)
    is_active: bool = True

    def __post_init__(self):
        self.student_id = check_id(self.student_id, "student_id")
        self.full_name = check_text(self.full_name, "full_name")
        self.group = check_text(self.group, "group")
        self.registered_at = parse_date(self.registered_at, "registered_at")
        if not isinstance(self.is_active, bool):
            raise ValidationError("Поле is_active должно быть bool")

    def matches(self, query):
        #Поиск студента без учёта регистра
        q = query.strip().lower()
        return (q in self.student_id.lower() or q in self.full_name.lower() or q in self.group.lower())

    def to_dict(self):
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "group": self.group,
            "registered_at": self.registered_at.isoformat(),
            "is_active": self.is_active,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            student_id=data["student_id"],
            full_name=data["full_name"],
            group=data["group"],
            registered_at=data.get("registered_at", date.today()),
            is_active=bool(data.get("is_active", True)),
        )

    def __str__(self):
        if self.is_active:
            state = "активен"
        else:
            state = "неактивен"
        return f"{self.student_id} | {self.full_name} ({self.group}) [{state}]"


@dataclass
class LaboratoryWork:
    #Лабораторная работа

    laboratory_id: str
    title: str
    description: str = ""
    max_score: float = 100.0
    deadline: date = field(default_factory=date.today)
    tags: set = field(default_factory=set)

    def __post_init__(self):
        self.laboratory_id = check_id(self.laboratory_id, "laboratory_id")
        self.title = check_text(self.title, "title")
        if not isinstance(self.description, str):
            raise ValidationError("Поле description должно быть строкой")
        self.description = self.description.strip()
        if isinstance(self.max_score, bool) or not isinstance(self.max_score, (int, float)):
            raise ValidationError("max_score должен быть числом")
        self.max_score = float(self.max_score)
        if self.max_score <= 0:
            raise ValidationError("max_score должен быть положительным числом")
        self.deadline = parse_date(self.deadline, "deadline")
        self.tags = normalize_tags(self.tags)

    def matches(self, query):
        #Поиск по названию, описанию, идентификатору и тегам
        q = query.strip().lower()
        return (q in self.laboratory_id.lower() or q in self.title.lower() or q in self.description.lower() or any(q in tag for tag in self.tags))

    def to_dict(self):
        return {
            "laboratory_id": self.laboratory_id,
            "title": self.title,
            "description": self.description,
            "max_score": self.max_score,
            "deadline": self.deadline.isoformat(),
            "tags": sorted(self.tags),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            laboratory_id=data["laboratory_id"],
            title=data["title"],
            description=data.get("description", ""),
            max_score=data["max_score"],
            deadline=data["deadline"],
            tags=data.get("tags", []),
        )

    def __str__(self):
        if self.tags:
            tags_text = ", ".join(sorted(self.tags))
        else:
            tags_text = "без тегов"
        return f"{self.laboratory_id} | {self.title} (макс. {self.max_score:g}, до {self.deadline}) [{tags_text}]"


@dataclass
class Submission:
    #Одна попытка сдачи лабораторной работы

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: datetime = field(default_factory=datetime.now)
    comment: str = ""
    status: str = "submitted"
    max_score: float = 100.0

    def __post_init__(self):
        self.student_id = check_id(self.student_id, "student_id")
        self.laboratory_id = check_id(self.laboratory_id, "laboratory_id")

        if isinstance(self.attempt, bool) or not isinstance(self.attempt, int) or self.attempt <= 0:
            raise ValidationError("Номер попытки должен быть целым числом > 0")

        if isinstance(self.max_score, bool) or not isinstance(self.max_score, (int, float)):
            raise ValidationError("max_score должен быть числом")
        self.max_score = float(self.max_score)
        if self.max_score <= 0:
            raise ValidationError("max_score должен быть положительным числом")

        if isinstance(self.score, bool) or not isinstance(self.score, (int, float)):
            raise ValidationError("Балл должен быть числом")
        self.score = float(self.score)
        if self.score < 0 or self.score > self.max_score:
            raise ValidationError(f"Балл {self.score:g} вне допустимого диапазона [0; {self.max_score:g}]")

        self.submitted_at = parse_datetime(self.submitted_at, "submitted_at")
        if not isinstance(self.comment, str):
            raise ValidationError("Комментарий должен быть строкой")
        self.comment = self.comment.strip()
        self.status = check_status(self.status)

    def to_dict(self):
        return {
            "student_id": self.student_id,
            "laboratory_id": self.laboratory_id,
            "attempt": self.attempt,
            "score": self.score,
            "submitted_at": self.submitted_at.isoformat(timespec="seconds"),
            "comment": self.comment,
            "status": self.status,
            "max_score": self.max_score,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            student_id=data["student_id"],
            laboratory_id=data["laboratory_id"],
            attempt=int(data["attempt"]),
            score=float(data["score"]),
            submitted_at=data["submitted_at"],
            comment=data.get("comment", ""),
            status=data.get("status", "submitted"),
            max_score=float(data.get("max_score", 100.0)),
        )

    def __str__(self):
        dt = self.submitted_at.strftime("%Y-%m-%d %H:%M:%S")
        if self.comment:
            note = f" — {self.comment}"
        else:
            note = ""
        return (
            f"Попытка №{self.attempt} | {self.student_id} -> {self.laboratory_id} | "
            f"{self.score:.2f}/{self.max_score:g} | {self.status} | {dt}{note}"
        )


#Итератор и история попыток

class SubmissionHistoryIterator:
    #Отдельный итератор для истории попыток

    def __init__(self, items):
        self.items = items
        self.index = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self.index >= len(self.items):
            raise StopIteration
        value = self.items[self.index]
        self.index += 1
        return value


class SubmissionHistory:
    #История попыток: можно обходить повторно и несколькими итераторами сразу

    def __init__(self, submissions=()):
        self._items = tuple(submissions)

    def __iter__(self):
        return SubmissionHistoryIterator(self._items)

    def __len__(self):
        return len(self._items)

    def __getitem__(self, index):
        if isinstance(index, slice):
            return SubmissionHistory(self._items[index])
        return self._items[index]

    def by_status(self, status):
        #Генератор попыток с нужным статусом
        target = check_status(status)
        for item in self._items:
            if item.status == target:
                yield item

    def best(self):
        #Лучшая попытка или None, если история пуста
        if not self._items:
            return None
        return max(self._items, key=lambda sub: (sub.score, sub.attempt))

    def __repr__(self):
        return f"SubmissionHistory(count={len(self._items)})"


#Контейнер учебного курса

class Course:
    #хранит студентов, лабораторные работы и попытки сдачи

    def __init__(self, name="Основы программирования"):
        self.name = check_text(name, "name")
        self._students: dict[str, Student] = {}
        self._labs: dict[str, LaboratoryWork] = {}
        self._submissions: list[Submission] = []

    def __len__(self):
        return len(self._students)

    def __iter__(self):
        return iter(tuple(self._students.values()))

    def __contains__(self, item):
        if isinstance(item, str):
            return item in self._students
        if isinstance(item, Student):
            return item.student_id in self._students
        return False

    def __getitem__(self, student_id):
        return self.get_student(student_id)

    def __repr__(self):
        return (
            f"Course(name={self.name!r}, students={len(self._students)}, "
            f"labs={len(self._labs)}, submissions={len(self._submissions)})"
        )

    def add_student(self, student: Student):
        if student.student_id in self._students:
            raise DuplicateEntityError(f"Студент {student.student_id} уже зарегистрирован")
        self._students[student.student_id] = student

    def get_student(self, student_id: str) -> Student:
        if student_id not in self._students:
            raise EntityNotFoundError(f"Студент {student_id} не найден")
        return self._students[student_id]

    def add_lab(self, lab: LaboratoryWork):
        if lab.laboratory_id in self._labs:
            raise DuplicateEntityError(f"Лабораторная работа {lab.laboratory_id} уже существует")
        self._labs[lab.laboratory_id] = lab

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        if laboratory_id not in self._labs:
            raise EntityNotFoundError(f"Лабораторная работа {laboratory_id} не найдена")
        return self._labs[laboratory_id]

    def next_attempt(self, student_id: str, laboratory_id: str) -> int:
        #Считает номер следующей попытки для пары студент + работа.
        last = 0
        for sub in self._submissions:
            if sub.student_id == student_id and sub.laboratory_id == laboratory_id:
                if sub.attempt > last:
                    last = sub.attempt
        return last + 1

    def add_submission(self, submission: Submission):
        if submission.student_id not in self._students:
            raise EntityNotFoundError(f"Студент {submission.student_id} не найден")
        lab = self.get_lab(submission.laboratory_id)
        if submission.score > lab.max_score:
            raise ValidationError(
                f"Балл {submission.score:g} больше максимума {lab.max_score:g} для {lab.laboratory_id}"
            )
        for existing in self._submissions:
            if (
                existing.student_id == submission.student_id
                and existing.laboratory_id == submission.laboratory_id
                and existing.attempt == submission.attempt
            ):
                raise DuplicateEntityError(f"Попытка №{submission.attempt} уже существует")
        self._submissions.append(submission)

    def get_submission(self, student_id: str, laboratory_id: str, attempt: int) -> Submission:
        for sub in self._submissions:
            if (
                sub.student_id == student_id
                and sub.laboratory_id == laboratory_id
                and sub.attempt == attempt
            ):
                return sub
        raise EntityNotFoundError(
            f"Попытка №{attempt} для {student_id} / {laboratory_id} не найдена"
        )

    def iter_students(self, only_active=False):
        #Генератор студентов курса
        for student in self._students.values():
            if not only_active or student.is_active:
                yield student

    def iter_labs(self):
        #Генератор лабораторных работ
        yield from self._labs.values()

    def iter_submissions(self, student_id=None, laboratory_id=None, status=None):
        #Генератор попыток с простым фильтром
        for sub in self._submissions:
            if student_id is not None and sub.student_id != student_id:
                continue
            if laboratory_id is not None and sub.laboratory_id != laboratory_id:
                continue
            if status is not None and sub.status != status:
                continue
            yield sub

    def student_history(self, student_id: str, laboratory_id=None) -> SubmissionHistory:
        self.get_student(student_id)
        if laboratory_id is not None:
            self.get_lab(laboratory_id)
        return SubmissionHistory(
            self.iter_submissions(student_id=student_id, laboratory_id=laboratory_id)
        )

    def create_snapshot(self):
        #Создаёт независимую копию курса через deepcopy
        return copy.deepcopy(self)

    def restore_from(self, snapshot):
        #Восстанавливает курс из копии снимка, чтобы сам снимок не портился
        cloned = copy.deepcopy(snapshot)
        self.name = cloned.name
        self._students = cloned._students
        self._labs = cloned._labs
        self._submissions = cloned._submissions

    def to_dict(self):
        return {
            "version": "1.0",
            "name": self.name,
            "students": [s.to_dict() for s in self._students.values()],
            "labs": [lab.to_dict() for lab in self._labs.values()],
            "submissions": [sub.to_dict() for sub in self._submissions],
        }

    @classmethod
    def from_dict(cls, data):
        course = cls(name=data.get("name", "Основы программирования"))
        for st in data.get("students", []):
            course.add_student(Student.from_dict(st))
        for lab in data.get("labs", []):
            course.add_lab(LaboratoryWork.from_dict(lab))
        for sub in data.get("submissions", []):
            course.add_submission(Submission.from_dict(sub))
        return course
