#Тесты моделей CourseTracker.

from datetime import date

import pytest

from course_tracker.models import (
    Course,
    DuplicateEntityError,
    LaboratoryWork,
    Student,
    Submission,
    SubmissionHistory,
    ValidationError,
)


def test_student_is_created():
    student = Student("s001", "Анна Смирнова", "P3120")

    assert student.student_id == "s001"
    assert student.full_name == "Анна Смирнова"
    assert student.group == "P3120"
    assert student.is_active is True


def test_student_rejects_empty_id_or_name():
    with pytest.raises(ValidationError):
        Student("", "Анна Смирнова", "P3120")

    with pytest.raises(ValidationError):
        Student("s 001", "Анна Смирнова", "P3120")

    with pytest.raises(ValidationError):
        Student("s001", "   ", "P3120")


def test_lab_is_created_with_normalized_tags():
    lab = LaboratoryWork(
        laboratory_id="lab_01",
        title="Базовые типы",
        description="Типы данных в Python",
        max_score=100,
        deadline=date(2026, 10, 15),
        tags=["Python", " types ", "python"],
    )

    assert lab.laboratory_id == "lab_01"
    assert lab.max_score == pytest.approx(100.0)
    assert lab.tags == {"python", "types"}


def test_lab_rejects_bad_score_and_empty_tag():
    with pytest.raises(ValidationError):
        LaboratoryWork("lab_01", "Типы", max_score=0, deadline="2026-10-15")

    with pytest.raises(ValidationError):
        LaboratoryWork("lab_01", "Типы", max_score=100, deadline="2026-10-15", tags=["python", ""])


def test_submission_rejects_too_large_score():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=101,
        )


def test_submission_rejects_negative_and_bool():
    with pytest.raises(ValidationError):
        Submission("s001", "lab_01", attempt=1, score=-5)

    with pytest.raises(ValidationError):
        Submission("s001", "lab_01", attempt=True, score=80)

    with pytest.raises(ValidationError):
        Submission("s001", "lab_01", attempt=1, score=True)


def test_course_special_methods_and_duplicate():
    course = Course()
    s1 = Student("s001", "Анна Смирнова", "P3120")
    s2 = Student("s002", "Иван Петров", "P3120")
    course.add_student(s1)
    course.add_student(s2)

    assert len(course) == 2
    assert "s001" in course
    assert "s999" not in course
    assert course["s001"].full_name == "Анна Смирнова"
    assert [s.student_id for s in course] == ["s001", "s002"]

    with pytest.raises(DuplicateEntityError):
        course.add_student(Student("s001", "Дубликат", "P3121"))


def test_submission_history_independent_iteration():
    sub1 = Submission("s001", "lab_01", attempt=1, score=70.0)
    sub2 = Submission("s001", "lab_01", attempt=2, score=92.5)
    history = SubmissionHistory([sub1, sub2])

    it1 = iter(history)
    it2 = iter(history)
    assert next(it1) == sub1
    assert next(it2) == sub1
    assert next(it1) == sub2
    assert next(it2) == sub2
    assert [s.attempt for s in history] == [1, 2]
