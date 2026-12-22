import csv
import json
import logging
import os
from pathlib import Path

from course_tracker.models import (Course, CourseTrackerError, ImportExportError, StorageError)


def safe_write(file_path, text, encoding="utf-8"):
    #Безопасная запись: сначала во временный файл .tmp, потом os.replace()
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")

    try:
        with tmp_path.open("w", encoding=encoding, newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception as exc:
        if tmp_path.exists():
            tmp_path.unlink()
        if isinstance(exc, OSError):
            raise StorageError(f"Не удалось записать файл {path}: {exc}") from exc
        raise
    return path


class CourseStorage:
    #Хранит состояние курса в одном JSON-файле

    def __init__(self, file_path="data/state.json"):
        self.file_path = Path(file_path)

    def load(self) -> Course:
        logger = logging.getLogger("course_tracker")
        if not self.file_path.exists():
            logger.info("Файл %s не найден, создан пустой курс", self.file_path)
            return Course()

        try:
            text = self.file_path.read_text(encoding="utf-8")
            data = json.loads(text)
        except OSError as exc:
            raise StorageError(f"Ошибка чтения файла {self.file_path}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise StorageError(f"Повреждённый JSON в файле {self.file_path}: {exc}") from exc

        if not isinstance(data, dict):
            raise StorageError(f"Неверная структура файла {self.file_path}")

        try:
            course = Course.from_dict(data)
        except (KeyError, TypeError, ValueError, CourseTrackerError) as exc:
            raise StorageError(f"Ошибка в данных файла {self.file_path}: {exc}") from exc

        logger.info("Состояние загружено из %s", self.file_path)
        return course

    def save(self, course: Course) -> Path:
        text = json.dumps(course.to_dict(), ensure_ascii=False, indent=2)
        path = safe_write(self.file_path, text, encoding="utf-8")
        logging.getLogger("course_tracker").info("Состояние сохранено в %s", self.file_path)
        return path


def read_csv_rows(file_path):
    #Генератор строк CSV: возвращает пары (номер_строки, словарь_полей)
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise ImportExportError(f"CSV-файл не найден: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                raise ImportExportError(f"В файле {path} нет заголовка")
            for line_num, row in enumerate(reader, start=2):
                cleaned = {}
                for key, value in row.items():
                    if key is not None:
                        if isinstance(value, str):
                            cleaned[key.strip()] = value.strip()
                        else:
                            cleaned[key.strip()] = ""
                yield line_num, cleaned
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise ImportExportError(f"Ошибка чтения CSV {path}: {exc}") from exc


def write_json_report(file_path, data):
    #Сохраняет словарь отчёта в JSON
    text = json.dumps(data, ensure_ascii=False, indent=2)
    try:
        return safe_write(file_path, text, encoding="utf-8")
    except StorageError as exc:
        raise ImportExportError(str(exc)) from exc


def write_csv_report(file_path, rows, fieldnames):
    #Сохраняет строки отчёта в CSV
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")

    try:
        with tmp_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        os.replace(tmp_path, path)
    except OSError as exc:
        if tmp_path.exists():
            tmp_path.unlink()
        raise ImportExportError(f"Ошибка записи CSV {path}: {exc}") from exc
    return path
