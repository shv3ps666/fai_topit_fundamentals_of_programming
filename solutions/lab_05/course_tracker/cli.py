import logging
import shlex

from course_tracker import VERSION
from course_tracker.models import CommandError, CourseTrackerError

HELP_TEXT = """Команды CourseTracker:

Общие:
  help                                    - список команд и примеры
  exit                                    - сохранить данные и выйти

Студенты:
  student add <id> "<ФИО>" <группа>       - добавить студента
  student list [id|name|group]            - список студентов (с сортировкой)
  student show <id>                       - информация о студенте
  student deactivate <id>                 - деактивировать студента
  student activate <id>                   - активировать студента
  student search <запрос>                 - поиск без учёта регистра

Лабораторные работы:
  lab add <id> "<название>" <макс> <YYYY-MM-DD> [теги] ["описание"]
  lab list                                - список работ
  lab show <id>                           - информация о работе
  lab search <запрос>                     - поиск по названию, описанию и тегам

Попытки:
  submit <student_id> <lab_id> <балл> ["комментарий"]
  submission accept <student_id> <lab_id> <попытка> ["комментарий"]
  submission reject <student_id> <lab_id> <попытка> ["причина"]
  history <student_id> [lab_id]           - история попыток

Отчёты:
  report student <student_id>             - отчёт по студенту
  report group [группа]                   - статистика по группе или всему курсу
  report lab <lab_id>                     - статистика по работе
  report missing                          - несданные работы активных студентов
  top [N]                                 - рейтинг студентов (по умолчанию 5)

Файлы:
  import students <путь.csv>              - импорт студентов из CSV
  import submissions <путь.csv>           - импорт попыток из CSV
  export json <путь.json>                 - экспорт отчёта в JSON
  export csv <путь.csv>                   - экспорт отчёта в CSV
  save                                    - сохранить состояние

История и снимки:
  snapshot create [метка]                 - создать снимок состояния
  snapshot restore                        - восстановить последний снимок
  undo                                    - отменить последнее изменение

Память:
  memory                                  - сводка по объектам и памяти
  memory profile [N]                      - сравнение списка и генератора

Пример:
  student add s001 "Анна Смирнова" P3120
  lab add lab_01 "Базовые типы" 100 2026-10-15 python,types
  submit s001 lab_01 87.5 "Первая попытка"
  submission accept s001 lab_01 1"""


def format_bytes(size):
    #Переводит байты в Б, КБ или МБ
    if size < 1024:
        return f"{size} Б"
    if size < 1024 * 1024:
        return f"{size / 1024:.2f} КБ ({size} Б)"
    return f"{size / (1024 * 1024):.2f} МБ ({size} Б)"


def to_float(text, name):
    try:
        return float(text)
    except ValueError:
        raise CommandError(f"Параметр {name} должен быть числом, а не {text!r}")


def to_int(text, name):
    try:
        return int(text)
    except ValueError:
        raise CommandError(f"Параметр {name} должен быть целым числом, а не {text!r}")


class CourseTrackerCLI:
    #Отвечает только за ввод, вывод и вызов методов CourseService

    def __init__(self, service):
        self.service = service
        self.running = False

    def run(self):
        self.running = True
        print(f"CourseTracker {VERSION}")
        print("Введите help для просмотра команд.\n")

        while self.running:
            try:
                line = input("course-tracker> ").strip()
            except EOFError:
                print()
                self.do_exit()
                break
            except KeyboardInterrupt:
                print("\nДля сохранения и выхода введите exit.")
                continue

            if not line:
                continue
            self.handle_line(line)

    def handle_line(self, line):
        try:
            tokens = shlex.split(line)
        except ValueError as exc:
            print(f"Ошибка кавычек: {exc}")
            return

        if not tokens:
            return

        logger = logging.getLogger("course_tracker")
        logger.info("Команда: %s", line)
        try:
            self.dispatch(tokens)
        except CourseTrackerError as exc:
            print(f"Ошибка: {exc}")
        except Exception as exc:
            logger.exception("Непредвиденная ошибка на команде: %s", line)
            print(f"Непредвиденная ошибка: {exc}")

    def dispatch(self, tokens):
        match tokens:
            case ["help"]:
                print(HELP_TEXT)
            case ["exit"]:
                self.do_exit()
            case ["save"]:
                self.service.save_state()
                print("Данные сохранены.")
            case ["undo"]:
                name = self.service.undo()
                print(f"Отменена операция: {name}.")
            case ["student", *args]:
                self.do_student(args)
            case ["lab", *args]:
                self.do_lab(args)
            case ["submit", *args]:
                self.do_submit(args)
            case ["submission", *args]:
                self.do_submission(args)
            case ["history", *args]:
                self.do_history(args)
            case ["report", *args]:
                self.do_report(args)
            case ["top", *args]:
                self.do_top(args)
            case ["import", *args]:
                self.do_import(args)
            case ["export", *args]:
                self.do_export(args)
            case ["snapshot", *args]:
                self.do_snapshot(args)
            case ["memory", *args]:
                self.do_memory(args)
            case _:
                raise CommandError(f"Неизвестная команда: {' '.join(tokens)}. Введите help.")

    def do_exit(self):
        try:
            self.service.save_state()
        except CourseTrackerError as exc:
            print(f"Не удалось сохранить данные: {exc}")
        self.running = False
        print("Работа завершена.")

    def do_student(self, args):
        match args:
            case ["add", sid, name, group]:
                st = self.service.add_student(sid, name, group)
                print(f"Студент {st.student_id} добавлен.")
            case ["list"]:
                self.print_students(self.service.list_students("id"))
            case ["list", sort_by]:
                self.print_students(self.service.list_students(sort_by))
            case ["show", sid]:
                st = self.service.get_student(sid)
                if st.is_active:
                    state = "активен"
                else:
                    state = "неактивен"
                print(f"ID: {st.student_id}")
                print(f"ФИО: {st.full_name}")
                print(f"Группа: {st.group}")
                print(f"Дата регистрации: {st.registered_at}")
                print(f"Статус: {state}")
            case ["deactivate", sid]:
                self.service.deactivate_student(sid)
                print(f"Студент {sid} деактивирован.")
            case ["activate", sid]:
                self.service.activate_student(sid)
                print(f"Студент {sid} активирован.")
            case ["search", *words] if words:
                found = self.service.search_students(" ".join(words))
                if not found:
                    print("Ничего не найдено.")
                else:
                    self.print_students(found)
            case _:
                raise CommandError("Использование: student add|list|show|deactivate|activate|search ...")

    def print_students(self, students):
        if not students:
            print("Студентов пока нет.")
            return
        for st in students:
            print(" ", st)

    def do_lab(self, args):
        match args:
            case ["add", lid, title, max_score, deadline]:
                lab = self.service.add_lab(lid, title, to_float(max_score, "max_score"), deadline)
                print(f"Лабораторная работа {lab.laboratory_id} добавлена.")
            case ["add", lid, title, max_score, deadline, tags]:
                lab = self.service.add_lab(lid, title, to_float(max_score, "max_score"), deadline, tags=tags)
                print(f"Лабораторная работа {lab.laboratory_id} добавлена.")
            case ["add", lid, title, max_score, deadline, tags, desc]:
                lab = self.service.add_lab(
                    lid, title, to_float(max_score, "max_score"), deadline, tags=tags, description=desc
                )
                print(f"Лабораторная работа {lab.laboratory_id} добавлена.")
            case ["list"]:
                self.print_labs(self.service.list_labs())
            case ["show", lid]:
                lab = self.service.get_lab(lid)
                if lab.tags:
                    tags_text = ", ".join(sorted(lab.tags))
                else:
                    tags_text = "нет"
                print(f"ID: {lab.laboratory_id}")
                print(f"Название: {lab.title}")
                print(f"Описание: {lab.description or '—'}")
                print(f"Макс. балл: {lab.max_score:g}")
                print(f"Срок сдачи: {lab.deadline}")
                print(f"Теги: {tags_text}")
            case ["search", *words] if words:
                found = self.service.search_labs(" ".join(words))
                if not found:
                    print("Ничего не найдено.")
                else:
                    self.print_labs(found)
            case _:
                raise CommandError("Использование: lab add|list|show|search ...")

    def print_labs(self, labs):
        if not labs:
            print("Лабораторных работ пока нет.")
            return
        for lab in labs:
            print(" ", lab)

    def do_submit(self, args):
        match args:
            case [sid, lid, score]:
                sub = self.service.submit(sid, lid, to_float(score, "score"))
                print(f"Сохранена попытка № {sub.attempt}.")
            case [sid, lid, score, comment]:
                sub = self.service.submit(sid, lid, to_float(score, "score"), comment=comment)
                print(f"Сохранена попытка № {sub.attempt}.")
            case _:
                raise CommandError('Использование: submit <student_id> <lab_id> <балл> ["комментарий"]')

    def do_submission(self, args):
        match args:
            case ["accept", sid, lid, attempt]:
                self.service.accept_submission(sid, lid, to_int(attempt, "attempt"))
                print("Попытка принята.")
            case ["accept", sid, lid, attempt, comment]:
                self.service.accept_submission(sid, lid, to_int(attempt, "attempt"), comment=comment)
                print("Попытка принята.")
            case ["reject", sid, lid, attempt]:
                self.service.reject_submission(sid, lid, to_int(attempt, "attempt"))
                print("Попытка отклонена.")
            case ["reject", sid, lid, attempt, reason]:
                self.service.reject_submission(sid, lid, to_int(attempt, "attempt"), reason=reason)
                print("Попытка отклонена.")
            case _:
                raise CommandError('Использование: submission accept|reject <student_id> <lab_id> <попытка> ["причина"]')

    def do_history(self, args):
        match args:
            case [sid]:
                history = self.service.get_history(sid)
            case [sid, lid]:
                history = self.service.get_history(sid, lid)
            case _:
                raise CommandError("Использование: history <student_id> [lab_id]")

        if len(history) == 0:
            print("Попыток пока нет.")
            return
        for item in history:
            print(" ", item)

    def do_report(self, args):
        match args:
            case ["student", sid]:
                r = self.service.build_student_report(sid)
                st = r["student"]
                if st.is_active:
                    state = "активен"
                else:
                    state = "неактивен"
                print(f"{st.full_name} ({st.group}, {state})")
                print(f"Выполнено работ: {r['completed_labs']}/{r['total_labs']} (принято: {r['accepted_labs']})")
                print(f"Число попыток: {r['attempts_count']}")
                if r["best_score"] is not None:
                    print(f"Лучший результат: {r['best_score']:.2f}/{r['best_max']:g}")
                else:
                    print("Лучший результат: нет сдач")
                print(f"Средний результат: {r['average_score']:.2f}")
                if r["progress"]:
                    print("Прогресс по работам:")
                    for lid, sc in r["progress"].items():
                        if sc is not None:
                            score_text = f"{sc:.2f}"
                        else:
                            score_text = "не сдана"
                        print(f"  - {lid}: {score_text}")
                if r["missing_labs"]:
                    print("Несданные работы:", ", ".join(lb.laboratory_id for lb in r["missing_labs"]))
                else:
                    print("Несданные работы: нет")
            case ["group"]:
                self.print_group_report(self.service.build_group_report())
            case ["group", group_name]:
                self.print_group_report(self.service.build_group_report(group_name))
            case ["lab", lid]:
                r = self.service.build_lab_report(lid)
                lab = r["lab"]
                print(f"Лабораторная работа: {lab.laboratory_id} — {lab.title}")
                print(f"Макс. балл: {lab.max_score:g}, срок: {lab.deadline}")
                print(f"Сдали: {r['completed']}/{r['total_students']} (пытались: {r['attempted']})")
                print(f"Попыток: {r['attempts_count']} (submitted: {r['submitted']}, accepted: {r['accepted']}, rejected: {r['rejected']})")
                if r["best_score"] is not None:
                    best = f"{r['best_score']:.2f}/{lab.max_score:g}"
                else:
                    best = "нет"
                print(f"Лучший результат: {best}")
                print(f"Средний результат: {r['average_score']:.2f}")
                print("Распределение результатов:")
                for bucket, count in r["distribution"].items():
                    print(f"  {bucket}: {count}")
            case ["missing"]:
                found = False
                for st, missing in self.service.missing_report():
                    found = True
                    print(f"  {st.student_id} ({st.full_name}, {st.group}): " + ", ".join(lb.laboratory_id for lb in missing))
                if not found:
                    print("У всех активных студентов все работы сданы.")
            case _:
                raise CommandError("Использование: report student <id> | group [группа] | lab <id> | missing")

    def print_group_report(self, r):
        if r["group_name"]:
            title = f"Группа {r['group_name']}"
        else:
            title = "Все группы"
        print(f"Отчёт: {title}")
        print(f"Студентов: {r['total_students']} (активных: {r['active_students']})")
        print(f"Лабораторных работ: {r['total_labs']}")
        print(f"Всего попыток: {r['total_attempts']}")
        if r["best_score"] is not None:
            best = f"{r['best_score']:.2f}"
        else:
            best = "нет"
        print(f"Лучший результат: {best}")
        print(f"Средний результат: {r['average_score']:.2f}")
        print(f"Прогресс выполнения: {r['completion_percent']:.1f}%")
        print("Распределение результатов:")
        for bucket, count in r["distribution"].items():
            print(f"  {bucket}: {count}")
        if r["by_group"]:
            print("Средний балл по группам:")
            for grp, avg in r["by_group"].items():
                print(f"  {grp}: {avg:.2f}")

    def do_top(self, args):
        match args:
            case []:
                limit = 5
            case [raw_limit]:
                limit = to_int(raw_limit, "limit")
            case _:
                raise CommandError("Использование: top [N]")

        top = self.service.top_students(limit)
        if not top:
            print("Нет данных для рейтинга.")
            return
        print(f"Рейтинг студентов (топ {limit}):")
        for item in top:
            st = item["student"]
            print(
                f"  #{item['rank']} {st.student_id} {st.full_name} ({st.group}) — "
                f"средний: {item['average_score']:.2f}, работ: {item['completed_labs']}/{item['total_labs']}, "
                f"попыток: {item['attempts_count']}"
            )

    def do_import(self, args):
        match args:
            case ["students", path]:
                accepted, errors = self.service.import_students(path)
                self.print_import("студентов", accepted, errors)
            case ["submissions", path]:
                accepted, errors = self.service.import_submissions(path)
                self.print_import("попыток", accepted, errors)
            case _:
                raise CommandError("Использование: import students <csv> | import submissions <csv>")

    def print_import(self, label, accepted, errors):
        print(f"Импорт {label}: принято {accepted}, отклонено {len(errors)}.")
        for line_num, reason in errors:
            print(f"  Строка {line_num}: {reason}")

    def do_export(self, args):
        match args:
            case ["json", path]:
                saved = self.service.export_json(path)
                print(f"Отчёт сохранён в {saved}.")
            case ["csv", path]:
                saved = self.service.export_csv(path)
                print(f"Отчёт сохранён в {saved}.")
            case _:
                raise CommandError("Использование: export json <путь> | export csv <путь>")

    def do_snapshot(self, args):
        match args:
            case ["create"]:
                print(f"Снимок '{self.service.create_snapshot()}' создан.")
            case ["create", label]:
                print(f"Снимок '{self.service.create_snapshot(label)}' создан.")
            case ["restore"]:
                print(f"Восстановлен снимок '{self.service.restore_snapshot()}'.")
            case _:
                raise CommandError("Использование: snapshot create [метка] | snapshot restore")

    def do_memory(self, args):
        match args:
            case []:
                m = self.service.memory_info()
                print(f"Студенты: {m['students_count']}")
                print(f"Работы: {m['labs_count']}")
                print(f"Попытки: {m['submissions_count']}")
                print(f"Снимки: undo={m['undo_count']}, ручных={m['snapshot_count']}")
                print(
                    f"Коллекции (sys.getsizeof): students={format_bytes(m['students_size'])}, "
                    f"labs={format_bytes(m['labs_size'])}, submissions={format_bytes(m['submissions_size'])} "
                    f"(всего: {format_bytes(m['collections_total'])})"
                )
                print(f"Текущая память: {format_bytes(m['current_bytes'])}")
                print(f"Пиковая память: {format_bytes(m['peak_bytes'])}")
            case ["profile"]:
                self.print_profile(self.service.memory_profile())
            case ["profile", raw_count]:
                count = to_int(raw_count, "count")
                if count < 1:
                    raise CommandError("Число записей должно быть > 0")
                self.print_profile(self.service.memory_profile(count))
            case _:
                raise CommandError("Использование: memory | memory profile [N]")

    def print_profile(self, p):
        print(f"Сравнение памяти ({p['count']} записей):")
        print(f"  Список:    sizeof={format_bytes(p['list_sizeof'])}, пик={format_bytes(p['list_peak'])}")
        print(f"  Генератор: sizeof={format_bytes(p['gen_sizeof'])}, пик={format_bytes(p['gen_peak'])}")
        print(f"  Экономия генератора по пику: ~{p['ratio']:.1f}x (сумма совпала: {p['same_sum']})")
