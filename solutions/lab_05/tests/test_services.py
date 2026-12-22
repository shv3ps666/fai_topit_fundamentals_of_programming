#Тесты сервисного слоя CourseService.

import pytest

from course_tracker.models import (
    DuplicateEntityError,
    InactiveStudentError,
    SnapshotError,
    ValidationError,
)
from course_tracker.services import CourseService


def test_duplicate_student_is_rejected():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")

    with pytest.raises(DuplicateEntityError):
        service.add_student("s001", "Другой Студент", "P3121")


def test_multiple_attempts_and_best_score():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15", "python,types")

    s1 = service.submit("s001", "lab_01", 65.0, "Первая попытка")
    s2 = service.submit("s001", "lab_01", 92.5, "Вторая попытка")
    s3 = service.submit("s001", "lab_01", 84.0, "Третья попытка")

    assert s1.attempt == 1
    assert s2.attempt == 2
    assert s3.attempt == 3
    assert service.get_best_score("s001", "lab_01") == pytest.approx(92.5)


def test_submit_rejects_score_above_lab_max():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Тест", 50, "2026-10-15")

    with pytest.raises(ValidationError):
        service.submit("s001", "lab_01", 55.0)


def test_student_average_score():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15")
    service.add_lab("lab_02", "Коллекции", 100, "2026-10-22")

    service.submit("s001", "lab_01", 70.0)
    service.submit("s001", "lab_01", 90.0)
    service.submit("s001", "lab_02", 80.0)

    # Лучшие: 90 и 80 -> среднее 85.0
    assert service.get_average_score("s001") == pytest.approx(85.0)


def test_missing_labs_list():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15")
    service.add_lab("lab_02", "Коллекции", 100, "2026-10-22")
    service.add_lab("lab_03", "Итераторы", 100, "2026-10-29")

    service.submit("s001", "lab_01", 88.0)
    service.accept_submission("s001", "lab_01", 1)

    service.submit("s001", "lab_02", 40.0)
    service.reject_submission("s001", "lab_02", 1, "Не пройдены тесты")

    missing = service.get_missing_labs("s001")
    assert [lab.laboratory_id for lab in missing] == ["lab_02", "lab_03"]


def test_top_students_with_tie():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_student("s002", "Иван Петров", "P3120")
    service.add_student("s003", "Мария Соколова", "P3121")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15")

    service.submit("s001", "lab_01", 95.0)
    service.submit("s002", "lab_01", 95.0)
    service.submit("s003", "lab_01", 80.0)

    top_one = service.top_students(1)
    assert len(top_one) == 2
    assert [item["rank"] for item in top_one] == [1, 1]


def test_deactivated_student_keeps_history():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15")
    service.submit("s001", "lab_01", 87.5)

    service.deactivate_student("s001")
    assert len(service.get_history("s001")) == 1

    with pytest.raises(InactiveStudentError):
        service.submit("s001", "lab_01", 95.0)


def test_snapshot_and_undo():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.create_snapshot("base")

    service.add_student("s002", "Иван Петров", "P3120")
    service.undo()
    assert "s002" not in service.course

    # Снимок остаётся независимым после повторного восстановления
    service.add_student("s003", "Мария Соколова", "P3121")
    service.restore_snapshot()
    service.add_student("s004", "Дмитрий Орлов", "P3121")
    service.restore_snapshot()
    assert len(service.course) == 1

    with pytest.raises(SnapshotError):
        CourseService().undo()


def test_transaction_rollback_on_error():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")

    with pytest.raises(RuntimeError):
        with service.transaction("test_err"):
            service.add_student("s002", "Иван Петров", "P3120")
            raise RuntimeError("Искусственная ошибка")

    assert "s002" not in service.course
    assert len(service.course) == 1
