#Запуск: python -m course_tracker
import sys
import tracemalloc

from course_tracker.cli import CourseTrackerCLI
from course_tracker.models import StorageError
from course_tracker.services import CourseService, setup_logging
from course_tracker.storage import CourseStorage


def main():
    tracemalloc.start()
    setup_logging("logs/course_tracker.log")

    storage = CourseStorage("data/state.json")
    service = CourseService(storage=storage)

    try:
        service.load_state()
    except StorageError as exc:
        print(f"Предупреждение: {exc}. Запуск с пустым курсом.", file=sys.stderr)

    cli = CourseTrackerCLI(service)
    cli.run()


if __name__ == "__main__":
    main()
