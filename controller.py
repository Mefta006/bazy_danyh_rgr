from datetime import date

from model import DatabaseError, PAGE_SIZE, TABLES, Field


def integer(value, minimum, maximum):
    try:
        number = int(value)
    except ValueError:
        raise ValueError("Введіть ціле число.") from None
    if not minimum <= number <= maximum:
        raise ValueError(f"Число має бути в межах {minimum}–{maximum}.")
    return number


class FleetController:
    def __init__(self, model, view):
        self.model = model
        self.view = view

    def run(self):
        actions = {
            "1": self.manage_tables,
            "2": self.generate,
            "3": self.search_vehicles,
            "4": self.search_assignments,
            "5": self.search_department_totals,
        }
        while True:
            choice = self.view.choose("РГР · Автопарк підприємства", (
                "Таблиці: перегляд, додавання, редагування, видалення",
                "Згенерувати тестові дані",
                "Автомобілі за шаблоном моделі та роком випуску",
                "Допуски за датою оформлення",
                "Кількість автомобілів у підрозділах",
            ), back="Вихід")
            if choice == "0":
                return
            if choice not in actions:
                self.view.message("Такого пункту немає.")
                continue
            try:
                actions[choice]()
            except (ValueError, DatabaseError) as exc:
                self.view.message(f"Помилка: {exc}")

    def read_field(self, field):
        label = f"{field.label} (РРРР-ММ-ДД)" if field.kind == "date" else field.label
        value = self.view.ask(label)
        if field.kind == "id":
            return integer(value, 1, 2147483647)
        if field.kind == "year":
            return integer(value, 1886, 32767)
        if field.kind == "date":
            try:
                parsed = date.fromisoformat(value)
                if parsed.isoformat() == value:
                    return parsed
            except ValueError:
                pass
            raise ValueError("Введіть дійсну дату у форматі РРРР-ММ-ДД.")
        if not value or "\x00" in value:
            raise ValueError(f"Поле «{field.label}» має містити непорожній текст.")
        return value

    def read_fields(self, fields):
        return tuple(self.read_field(field) for field in fields)

    def manage_tables(self):
        while True:
            choice = self.view.choose("Таблиці автопарку", [table.label for table in TABLES])
            if choice == "0":
                return
            self.manage_table(TABLES[integer(choice, 1, len(TABLES)) - 1])

    def manage_table(self, table):
        actions = {"1": self.list_rows, "2": self.add, "3": self.update, "4": self.delete}
        while True:
            choice = self.view.choose(table.label, ("Переглянути", "Додати", "Редагувати", "Видалити"))
            if choice == "0":
                return
            if choice not in actions:
                self.view.message("Такого пункту немає.")
                continue
            try:
                actions[choice](table)
            except (ValueError, DatabaseError) as exc:
                self.view.message(f"Помилка: {exc}")

    def list_rows(self, table):
        page = integer(self.view.ask(f"Сторінка (по {PAGE_SIZE} записів, Enter = 1)") or "1",
                       1, 2147483647)
        rows, has_more = self.model.list_rows(table, page)
        self.view.show_rows(tuple(field.label for field in table.columns), rows)
        if has_more:
            self.view.message(f"Є наступна сторінка: {page + 1}.")

    def add(self, table):
        self.show_change(table, self.model.add(table, self.read_fields(table.fields)), "Додано.")

    def update(self, table):
        self.view.message("Ключ поточного запису:")
        keys = self.read_fields(table.keys)
        self.view.message("Введіть усі нові значення:")
        rows = self.model.update(table, keys, self.read_fields(table.fields))
        self.show_change(table, rows, "Оновлено.")

    def delete(self, table):
        keys = self.read_fields(table.keys)
        if self.view.ask("Підтвердити видалення (так/ні)").casefold() == "так":
            self.show_change(table, self.model.delete(table, keys), "Видалено.")
        else:
            self.view.message("Видалення скасовано.")

    def show_change(self, table, rows, message):
        if rows:
            self.view.message(message)
        self.view.show_rows(tuple(field.label for field in table.columns), rows)

    def generate(self):
        self.view.message("Буде додано N водіїв, N автомобілів, 4 підрозділи та допуски для 3 із 4 авто.")
        count = integer(self.view.ask("Кількість автомобілів N (1–1000000)"), 1, 1000000)
        counts, elapsed = self.model.generate(count)
        self.view.show_rows(("Підрозділи", "Водії", "Автомобілі", "Допуски"), [counts])
        self.view.message(f"Час генерації: {elapsed:.2f} мс.")

    def read_range(self, lower, upper):
        start, end = self.read_fields((lower, upper))
        if start > end:
            raise ValueError("Початок діапазону не може перевищувати кінець.")
        return start, end

    def search_vehicles(self):
        pattern = self.read_field(Field("model", "Шаблон моделі (% — довільний рядок, _ — один символ)"))
        years = self.read_range(Field("from", "Перший рік", "year"), Field("to", "Останній рік", "year"))
        self.show_search(1, (pattern, *years), ("Номер авто", "Модель", "Рік", "Підрозділ"))

    def search_assignments(self):
        dates = self.read_range(Field("from", "Початкова дата", "date"),
                                Field("to", "Кінцева дата", "date"))
        self.show_search(2, dates, ("Дата допуску", "Водій", "Номер авто", "Підрозділ"))

    def search_department_totals(self):
        pattern = self.read_field(Field("location", "Шаблон міста (% — усі міста)"))
        value = self.view.ask("Лише підрозділи з авто? True — з авто, False — без авто").casefold()
        if value not in {"true", "false"}:
            raise ValueError("Введіть True або False.")
        self.show_search(3, (pattern, value == "true"), ("Підрозділ", "Місто", "Автомобілі", "Є авто"))

    def show_search(self, number, params, headers):
        rows, elapsed = self.model.search(number, params)
        self.view.show_rows(headers, rows)
        self.view.message(f"Показано рядків: {len(rows)} (до 25). Час запиту: {elapsed:.2f} мс.")
