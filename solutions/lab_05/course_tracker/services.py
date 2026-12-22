import functools
import gc
import logging
import sys
import time
import tracemalloc
from datetime import date, datetime
from pathlib import Path

from course_tracker.models import (
    Course,
    CourseTrackerError,
    InactiveStudentError,
    LaboratoryWork,
    SnapshotError,
    Student,
    Submission,
    ValidationError,
    check_status,
)
from course_tracker.storage import (
    read_csv_rows,
    write_csv_report,
    write_json_report,
)


#Логирование и декоратор

def setup_logging(log_path="logs/course_tracker.log"):
    #Настраивает запись логов в файл, чтобы не засорять консоль
    logger = logging.getLogger("course_tracker")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if logger.handlers:
        return logger

    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"))
    logger.addHandler(handler)
    return logger


def log_operation(name=None):
    #Декоратор: записывает в лог старт, время выполнения и ошибки операции
    def decorator(func):
        label = name or func.__name__

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger("course_tracker")
            start = time.perf_counter()
            logger.info("Старт: %s", label)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                ms = (time.perf_counter() - start) * 1000
                logger.warning("Ошибка в %s (%s: %s) за %.2f мс", label, type(exc).__name__, exc, ms)
                raise
            ms = (time.perf_counter() - start) * 1000
            logger.info("Готово: %s (%.2f мс)", label, ms)
            return result

        return wrapper

    return decorator


#(sys.getsizeof и tracemalloc)

def get_memory_info(course, undo_count=0, snapshot_count=0):
    #Собирает число объектов, размеры коллекций и текущую/пиковую память
    if not tracemalloc.is_tracing():
        tracemalloc.start()

    current, peak = tracemalloc.get_traced_memory()
    students_size = sys.getsizeof(course._students)
    labs_size = sys.getsizeof(course._labs)
    submissions_size = sys.getsizeof(course._submissions)

    return {
        "students_count": len(course._students),
        "labs_count": len(course._labs),
        "submissions_count": len(course._submissions),
        "undo_count": undo_count,
        "snapshot_count": snapshot_count,
        "students_size": students_size,
        "labs_size": labs_size,
        "submissions_size": submissions_size,
        "collections_total": students_size + labs_size + submissions_size,
        "current_bytes": current,
        "peak_bytes": peak,
    }


def generate_report_rows(course, count):
    #Ленивый генератор строк отчёта для сравнения расхода памяти со списком
    students = list(course._students.values())
    labs = list(course._labs.values())

    for i in range(count):
        if students:
            st = students[i % len(students)]
            sid, name, group = st.student_id, st.full_name, st.group
        else:
            sid = f"s{i + 1}"
            name = f"Студент {i + 1}"
            group = f"P312{i % 5}"

        if labs:
            lab = labs[i % len(labs)]
            lid, max_score = lab.laboratory_id, lab.max_score
        else:
            lid = f"lab_{i % 5 + 1}"
            max_score = 100.0

        score = float((i * 17) % int(max_score + 1))
        yield {
            "row": i + 1,
            "student_id": sid,
            "full_name": name,
            "group": group,
            "laboratory_id": lid,
            "score": score,
            "max_score": max_score,
        }


def compare_list_vs_generator(course, count=10000):
    #Сравнивает память при построении отчёта списком и генератором
    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()

    gc.collect()
    base_list, a = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    rows_list = list(generate_report_rows(course, count))
    list_sizeof = sys.getsizeof(rows_list)
    list_sum = sum(row["score"] for row in rows_list)
    a, list_peak = tracemalloc.get_traced_memory()
    list_peak_delta = max(0, list_peak - base_list)
    del rows_list
    gc.collect()

    base_gen, a = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    rows_gen = generate_report_rows(course, count)
    gen_sizeof = sys.getsizeof(rows_gen)
    gen_sum = sum(row["score"] for row in rows_gen)
    a, gen_peak = tracemalloc.get_traced_memory()
    gen_peak_delta = max(0, gen_peak - base_gen)

    if not was_tracing:
        tracemalloc.stop()

    if gen_peak_delta > 0:
        ratio = list_peak_delta / gen_peak_delta
    else:
        ratio = 0.0
    return {
        "count": count,
        "list_sizeof": list_sizeof,
        "gen_sizeof": gen_sizeof,
        "list_peak": list_peak_delta,
        "gen_peak": gen_peak_delta,
        "ratio": ratio,
        "same_sum": list_sum == gen_sum,
    }


#Диапазоны оценивания и разбор bool

SCORE_RANGES = (
    ("0-59%", 0, 60),
    ("60-74%", 60, 75),
    ("75-89%", 75, 90),
    ("90-100%", 90, 101),
)


def make_distribution(percentages):
    #Считает, сколько результатов попало в каждый диапазон
    result = {label: 0 for label, a, b in SCORE_RANGES}
    for pct in percentages:
        for label, low, high in SCORE_RANGES:
            if low <= pct < high:
                result[label] += 1
                break
    return result


def parse_bool(value):
    #Разбирает bool из строки CSV (если пусто — считаем True)
    text = value.strip().lower()
    if text == "" or text in ("1", "true", "yes", "да"):
        return True
    if text in ("0", "false", "no", "нет"):
        return False
    raise ValidationError(f"Некорректное значение активности: {value!r}")


#Транзакция и основной сервис

class CourseTransaction:
    #Контекстный менеджер: сохраняет копию курса до операции и откатывает при ошибке

    def __init__(self, service, label, save_undo=True):
        self.service = service
        self.label = label
        self.save_undo = save_undo
        self.backup = None

    def __enter__(self):
        self.backup = self.service.course.create_snapshot()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.service.course.restore_from(self.backup)
            logging.getLogger("course_tracker").warning(
                "Откат операции %s из-за ошибки %s: %s", self.label, exc_type.__name__, exc_val
            )
            return False
        if self.save_undo:
            self.service.push_undo(self.label, self.backup)
        return False


class CourseService:
    #операции над курсом, отчёты, импорт/экспорт, снимки и undo

    def __init__(self, course=None, storage=None, max_undo=50):
        if course is not None:
            self.course = course
        else:
            self.course = Course()
        self.storage = storage
        self.max_undo = max_undo
        self.undo_stack = []
        self.snapshots = []

    def transaction(self, label, save_undo=True):
        return CourseTransaction(self, label, save_undo=save_undo)

    def push_undo(self, label, snapshot):
        self.undo_stack.append((label, snapshot))
        if len(self.undo_stack) > self.max_undo:
            self.undo_stack.pop(0)

    # Сохранение и загрузка
    @log_operation("load")
    def load_state(self):
        if self.storage is None:
            raise ValidationError("Хранилище не подключено")
        self.course = self.storage.load()
        self.undo_stack.clear()

    @log_operation("save")
    def save_state(self):
        if self.storage is None:
            raise ValidationError("Хранилище не подключено")
        return self.storage.save(self.course)

    # Снимки и отмена изменений
    @log_operation("snapshot create")
    def create_snapshot(self, label=""):
        name = label.strip() or f"snapshot-{len(self.snapshots) + 1}"
        self.snapshots.append((name, self.course.create_snapshot()))
        return name

    @log_operation("snapshot restore")
    def restore_snapshot(self):
        if not self.snapshots:
            raise SnapshotError("Снимков нет. Сначала выполните snapshot create")
        name, snap = self.snapshots[-1]
        with self.transaction(f"restore:{name}"):
            self.course.restore_from(snap)
        return name

    @log_operation("undo")
    def undo(self):
        if not self.undo_stack:
            raise SnapshotError("Нечего отменять — история изменений пуста")
        label, snap = self.undo_stack.pop()
        self.course.restore_from(snap)
        return label

    # Студенты
    @log_operation("student add")
    def add_student(self, student_id, full_name, group, registered_at=None, is_active=True):
        with self.transaction("student add"):
            student = Student(
                student_id=student_id,
                full_name=full_name,
                group=group,
                registered_at=registered_at or date.today(),
                is_active=is_active,
            )
            self.course.add_student(student)
            return student

    def get_student(self, student_id):
        return self.course.get_student(student_id)

    def list_students(self, sort_by="id"):
        key = sort_by.strip().lower()
        students = list(self.course.iter_students())
        if key == "id":
            students.sort(key=lambda s: s.student_id.lower())
        elif key == "name":
            students.sort(key=lambda s: (s.full_name.lower(), s.student_id.lower()))
        elif key == "group":
            students.sort(key=lambda s: (s.group.lower(), s.full_name.lower()))
        else:
            raise ValidationError("Сортировка студентов: можно id, name или group")
        return students

    @log_operation("student deactivate")
    def deactivate_student(self, student_id):
        with self.transaction("student deactivate"):
            student = self.course.get_student(student_id)
            student.is_active = False
            return student

    @log_operation("student activate")
    def activate_student(self, student_id):
        with self.transaction("student activate"):
            student = self.course.get_student(student_id)
            student.is_active = True
            return student

    def search_students(self, query):
        result = [s for s in self.course.iter_students() if s.matches(query)]
        result.sort(key=lambda s: s.full_name.lower())
        return result

    # Лабораторные работы
    @log_operation("lab add")
    def add_lab(self, lab_id, title, max_score, deadline, tags=None, description=""):
        with self.transaction("lab add"):
            lab = LaboratoryWork(
                laboratory_id=lab_id,
                title=title,
                description=description,
                max_score=max_score,
                deadline=deadline,
                tags=tags,
            )
            self.course.add_lab(lab)
            return lab

    def get_lab(self, lab_id):
        return self.course.get_lab(lab_id)

    def list_labs(self):
        labs = list(self.course.iter_labs())
        labs.sort(key=lambda lb: lb.laboratory_id.lower())
        return labs

    def search_labs(self, query):
        result = [lb for lb in self.course.iter_labs() if lb.matches(query)]
        result.sort(key=lambda lb: lb.laboratory_id.lower())
        return result

    # Попытки сдачи
    @log_operation("submit")
    def submit(self, student_id, lab_id, score, comment="", submitted_at=None, status="submitted"):
        with self.transaction("submit"):
            student = self.course.get_student(student_id)
            if not student.is_active:
                raise InactiveStudentError(f"Студент {student_id} деактивирован")
            lab = self.course.get_lab(lab_id)
            sub = Submission(
                student_id=student_id,
                laboratory_id=lab_id,
                attempt=self.course.next_attempt(student_id, lab_id),
                score=score,
                submitted_at=submitted_at or datetime.now(),
                comment=comment,
                status=check_status(status),
                max_score=lab.max_score,
            )
            self.course.add_submission(sub)
            return sub

    @log_operation("submission accept")
    def accept_submission(self, student_id, lab_id, attempt, comment=""):
        with self.transaction("submission accept"):
            sub = self.course.get_submission(student_id, lab_id, attempt)
            sub.status = "accepted"
            if comment.strip():
                sub.comment = comment.strip()
            return sub

    @log_operation("submission reject")
    def reject_submission(self, student_id, lab_id, attempt, reason=""):
        with self.transaction("submission reject"):
            sub = self.course.get_submission(student_id, lab_id, attempt)
            sub.status = "rejected"
            if reason.strip():
                sub.comment = reason.strip()
            return sub

    def get_history(self, student_id, lab_id=None):
        return self.course.student_history(student_id, lab_id)

    # Статистика и отчёты
    def get_best_score(self, student_id, lab_id):
        #Лучший неотклонённый балл студента по одной работе (или None)
        self.course.get_student(student_id)
        self.course.get_lab(lab_id)
        scores = [
            sub.score
            for sub in self.course.iter_submissions(student_id=student_id, laboratory_id=lab_id)
            if sub.status != "rejected"
        ]
        if scores:
            return max(scores)
        else:
            return None

    def get_average_score(self, student_id):
        #Средний балл студента по лучшим неотклонённым попыткам сданных работ
        self.course.get_student(student_id)
        best_by_lab = {}
        for sub in self.course.iter_submissions(student_id=student_id):
            if sub.status == "rejected":
                continue
            prev = best_by_lab.get(sub.laboratory_id)
            if prev is None or sub.score > prev:
                best_by_lab[sub.laboratory_id] = sub.score
        if not best_by_lab:
            return 0.0
        return sum(best_by_lab.values()) / len(best_by_lab)

    def get_missing_labs(self, student_id):
        #Список работ, по которым нет ни одной неотклонённой попытки
        self.course.get_student(student_id)
        done = {
            sub.laboratory_id
            for sub in self.course.iter_submissions(student_id=student_id)
            if sub.status != "rejected"
        }
        missing = [lab for lab in self.course.iter_labs() if lab.laboratory_id not in done]
        missing.sort(key=lambda lb: (lb.deadline, lb.laboratory_id.lower()))
        return missing

    def build_student_report(self, student_id):
        student = self.course.get_student(student_id)
        labs = self.list_labs()
        attempts = list(self.course.iter_submissions(student_id=student_id))
        accepted_labs = {sub.laboratory_id for sub in attempts if sub.status == "accepted"}

        progress = {}
        best_scores = []
        best_score = None
        best_max = None

        for lab in labs:
            score = self.get_best_score(student_id, lab.laboratory_id)
            progress[lab.laboratory_id] = score
            if score is not None:
                best_scores.append(score)
                if best_score is None or score > best_score:
                    best_score = score
                    best_max = lab.max_score

        if best_scores:
            avg_score = sum(best_scores) / len(best_scores)
        else:
            avg_score = 0.0

        return {
            "student": student,
            "total_labs": len(labs),
            "completed_labs": len(best_scores),
            "accepted_labs": len(accepted_labs),
            "attempts_count": len(attempts),
            "best_score": best_score,
            "best_max": best_max,
            "average_score": avg_score,
            "progress": progress,
            "missing_labs": self.get_missing_labs(student_id),
        }

    def iter_student_reports(self):
        #Генератор отчётов по всем студентам
        for student in self.list_students("id"):
            yield self.build_student_report(student.student_id)

    def build_lab_report(self, lab_id):
        lab = self.course.get_lab(lab_id)
        attempts = list(self.course.iter_submissions(laboratory_id=lab_id))

        best_per_student = {}
        for sub in attempts:
            if sub.status == "rejected":
                continue
            prev = best_per_student.get(sub.student_id)
            if prev is None or sub.score > prev:
                best_per_student[sub.student_id] = sub.score

        scores = list(best_per_student.values())
        percents = [(sc / lab.max_score) * 100 for sc in scores]

        if scores:
            best_score = max(scores)
            avg_score = sum(scores) / len(scores)
        else:
            best_score = None
            avg_score = 0.0

        return {
            "lab": lab,
            "total_students": len(self.course),
            "attempted": len({s.student_id for s in attempts}),
            "completed": len(scores),
            "attempts_count": len(attempts),
            "submitted": sum(1 for s in attempts if s.status == "submitted"),
            "accepted": sum(1 for s in attempts if s.status == "accepted"),
            "rejected": sum(1 for s in attempts if s.status == "rejected"),
            "best_score": best_score,
            "average_score": avg_score,
            "distribution": make_distribution(percents),
        }

    def build_group_report(self, group_name=None):
        if group_name:
            target = group_name.strip().lower()
        else:
            target = None
        students = [
            s for s in self.course.iter_students()
            if target is None or s.group.lower() == target
        ]
        total_labs = len(self.course._labs)
        all_scores, all_percents = [], []
        total_attempts, done_pairs = 0, 0
        by_group = {}

        for st in students:
            rep = self.build_student_report(st.student_id)
            total_attempts += rep["attempts_count"]
            done_pairs += rep["completed_labs"]
            for lab_id, sc in rep["progress"].items():
                if sc is not None:
                    lab = self.course.get_lab(lab_id)
                    all_scores.append(sc)
                    all_percents.append((sc / lab.max_score) * 100)
            if rep["completed_labs"] > 0:
                by_group.setdefault(st.group, []).append(rep["average_score"])

        total_pairs = len(students) * total_labs
        if all_scores:
            best_score = max(all_scores)
            avg_score = sum(all_scores) / len(all_scores)
        else:
            best_score = None
            avg_score = 0.0
        if total_pairs:
            completion_percent = done_pairs / total_pairs * 100
        else:
            completion_percent = 0.0
        return {
            "group_name": group_name,
            "total_students": len(students),
            "active_students": sum(1 for s in students if s.is_active),
            "total_labs": total_labs,
            "total_attempts": total_attempts,
            "best_score": best_score,
            "average_score": avg_score,
            "completion_percent": completion_percent,
            "distribution": make_distribution(all_percents),
            "by_group": {grp: sum(vals) / len(vals) for grp, vals in sorted(by_group.items())},
        }

    def missing_report(self):
        #Генератор пар (студент, список несданных работ) для активных студентов
        for student in self.list_students("id"):
            if student.is_active:
                missing = self.get_missing_labs(student.student_id)
                if missing:
                    yield student, missing

    def top_students(self, limit=5):
        #Рейтинг студентов. При ничьей на границе включает всех с таким же баллом
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValidationError("Параметр limit должен быть целым числом >= 1")

        reports = [r for r in self.iter_student_reports() if r["completed_labs"] > 0]
        reports.sort(key=lambda r: (-round(r["average_score"], 6), -r["completed_labs"], r["student"].student_id))

        result = []
        rank = 1
        for i, rep in enumerate(reports):
            if i > 0 and abs(rep["average_score"] - reports[i - 1]["average_score"]) > 1e-9:
                rank = i + 1
            if len(result) >= limit and abs(rep["average_score"] - result[-1]["average_score"]) > 1e-9:
                break
            result.append({
                "rank": rank,
                "student": rep["student"],
                "average_score": rep["average_score"],
                "completed_labs": rep["completed_labs"],
                "total_labs": rep["total_labs"],
                "attempts_count": rep["attempts_count"],
            })
        return result

    # Импорт и экспорт
    @log_operation("import students")
    def import_students(self, file_path):
        accepted, errors = 0, []
        with self.transaction("import students") as tx:
            for line_num, row in read_csv_rows(file_path):
                try:
                    st = Student(
                        student_id=row.get("student_id", ""),
                        full_name=row.get("full_name", ""),
                        group=row.get("group", ""),
                        registered_at=row.get("registered_at") or date.today(),
                        is_active=parse_bool(row.get("is_active", "")),
                    )
                    self.course.add_student(st)
                    accepted += 1
                except CourseTrackerError as exc:
                    errors.append((line_num, str(exc)))
            if accepted == 0:
                tx.save_undo = False
        return accepted, errors

    @log_operation("import submissions")
    def import_submissions(self, file_path):
        accepted, errors = 0, []
        with self.transaction("import submissions") as tx:
            for line_num, row in read_csv_rows(file_path):
                try:
                    raw_score = row.get("score", "")
                    if not raw_score:
                        raise ValidationError("Не указан балл score")
                    try:
                        score = float(raw_score)
                    except ValueError:
                        raise ValidationError(f"Нечисловой балл: {raw_score!r}")

                    sid = row.get("student_id", "")
                    lid = row.get("laboratory_id", "")
                    student = self.course.get_student(sid)
                    if not student.is_active:
                        raise InactiveStudentError(f"Студент {sid} деактивирован")
                    lab = self.course.get_lab(lid)
                    sub = Submission(
                        student_id=sid,
                        laboratory_id=lid,
                        attempt=self.course.next_attempt(sid, lid),
                        score=score,
                        submitted_at=row.get("submitted_at") or datetime.now(),
                        comment=row.get("comment", ""),
                        status=row.get("status") or "submitted",
                        max_score=lab.max_score,
                    )
                    self.course.add_submission(sub)
                    accepted += 1
                except CourseTrackerError as exc:
                    errors.append((line_num, str(exc)))
            if accepted == 0:
                tx.save_undo = False
        return accepted, errors

    @log_operation("export json")
    def export_json(self, file_path):
        group_rep = self.build_group_report()
        data = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "course": self.course.name,
            "summary": {
                "total_students": group_rep["total_students"],
                "active_students": group_rep["active_students"],
                "total_labs": group_rep["total_labs"],
                "total_attempts": group_rep["total_attempts"],
                "best_score": group_rep["best_score"],
                "average_score": round(group_rep["average_score"], 2),
                "completion_percent": round(group_rep["completion_percent"], 2),
                "distribution": group_rep["distribution"],
            },
            "students": [
                {
                    "student_id": r["student"].student_id,
                    "full_name": r["student"].full_name,
                    "group": r["student"].group,
                    "is_active": r["student"].is_active,
                    "completed_labs": r["completed_labs"],
                    "total_labs": r["total_labs"],
                    "attempts_count": r["attempts_count"],
                    "best_score": r["best_score"],
                    "average_score": round(r["average_score"], 2),
                    "missing_labs": [lb.laboratory_id for lb in r["missing_labs"]],
                }
                for r in self.iter_student_reports()
            ],
            "top_students": [
                {
                    "rank": item["rank"],
                    "student_id": item["student"].student_id,
                    "full_name": item["student"].full_name,
                    "group": item["student"].group,
                    "average_score": round(item["average_score"], 2),
                    "completed_labs": item["completed_labs"],
                }
                for item in self.top_students(10)
            ],
        }
        return write_json_report(file_path, data)

    @log_operation("export csv")
    def export_csv(self, file_path):
        fields = [
            "student_id", "full_name", "group", "is_active",
            "completed_labs", "total_labs", "attempts_count",
            "best_score", "average_score", "missing_labs",
        ]

        def rows():
            for r in self.iter_student_reports():
                if r["best_score"] is None:
                    best_score_text = ""
                else:
                    best_score_text = f"{r['best_score']:.2f}"
                yield {
                    "student_id": r["student"].student_id,
                    "full_name": r["student"].full_name,
                    "group": r["student"].group,
                    "is_active": r["student"].is_active,
                    "completed_labs": r["completed_labs"],
                    "total_labs": r["total_labs"],
                    "attempts_count": r["attempts_count"],
                    "best_score": best_score_text,
                    "average_score": f"{r['average_score']:.2f}",
                    "missing_labs": ";".join(lb.laboratory_id for lb in r["missing_labs"]),
                }

        return write_csv_report(file_path, rows(), fields)

    # Память
    def memory_info(self):
        return get_memory_info(self.course, len(self.undo_stack), len(self.snapshots))

    def memory_profile(self, count=10000):
        return compare_list_vs_generator(self.course, count)
