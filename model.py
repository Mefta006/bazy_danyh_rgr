from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import psycopg
from psycopg import errors, sql


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: str = "text"


@dataclass(frozen=True)
class Table:
    name: str
    label: str
    keys: tuple[Field, ...]
    fields: tuple[Field, ...]

    @property
    def columns(self):
        return self.keys + tuple(field for field in self.fields if field not in self.keys)


DEPARTMENT_ID = Field("department_id", "ID підрозділу", "id")
DRIVER_ID = Field("driver_id", "ID водія", "id")
VEHICLE_ID = Field("vehicle_id", "ID авто", "id")
TABLES = (
    Table("departments", "Підрозділи", (DEPARTMENT_ID,),
          (Field("name", "Назва"), Field("location", "Місто"))),
    Table("drivers", "Водії", (DRIVER_ID,),
          (Field("license_number", "№ посвідчення"), Field("full_name", "ПІБ"),
           Field("hired_on", "Дата найму", "date"))),
    Table("vehicles", "Автомобілі", (VEHICLE_ID,),
          (Field("registration_number", "Номер авто"), Field("model", "Модель"),
           Field("production_year", "Рік випуску", "year"), DEPARTMENT_ID)),
    Table("driver_vehicle_assignments", "Допуски", (DRIVER_ID, VEHICLE_ID),
          (DRIVER_ID, VEHICLE_ID, Field("assigned_on", "Дата допуску", "date"))),
)

PAGE_SIZE = 25
SQL_DIR = Path(__file__).resolve().parent / "sql"


class DatabaseError(Exception):
    """Повідомлення про помилку, придатне для показу в консолі."""


def column_list(fields):
    return sql.SQL(", ").join(sql.Identifier(field.name) for field in fields)


def key_condition(table):
    return sql.SQL(" AND ").join(
        sql.SQL("{} = %s").format(sql.Identifier(field.name)) for field in table.keys
    )


class FleetModel:
    def __init__(self, connection):
        self.connection = connection

    def _execute(self, query, params=(), *, deleting=False):
        start = perf_counter()
        try:
            with self.connection.transaction(), self.connection.cursor() as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()
        except errors.UniqueViolation as exc:
            raise DatabaseError("Запис із таким унікальним значенням або ключем уже є.") from exc
        except errors.ForeignKeyViolation as exc:
            message = ("Видалення заборонено: на запис посилаються інші таблиці."
                       if deleting else "Пов’язаний запис не існує. Перевірте введені ID.")
            raise DatabaseError(message) from exc
        except (errors.CheckViolation, errors.NotNullViolation, psycopg.DataError) as exc:
            raise DatabaseError("Значення не відповідає типу або обмеженню таблиці.") from exc
        except errors.UndefinedTable as exc:
            raise DatabaseError("Таблиці відсутні. Виконайте sql/01_schema.sql.") from exc
        except psycopg.OperationalError as exc:
            raise DatabaseError("Не вдалося виконати операцію. Перевірте з’єднання з PostgreSQL.") from exc
        except psycopg.Error as exc:
            raise DatabaseError("PostgreSQL відхилив операцію. Зміни не підтверджено.") from exc
        return rows, (perf_counter() - start) * 1000

    def list_rows(self, table, page):
        query = sql.SQL("SELECT {} FROM {} ORDER BY {} LIMIT %s OFFSET %s").format(
            column_list(table.columns), sql.Identifier("public", table.name),
            column_list(table.keys),
        )
        rows, _ = self._execute(query, (PAGE_SIZE + 1, (page - 1) * PAGE_SIZE))
        return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE

    def add(self, table, values):
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING {}").format(
            sql.Identifier("public", table.name), column_list(table.fields),
            sql.SQL(", ").join(sql.Placeholder() for _ in table.fields),
            column_list(table.columns),
        )
        rows, _ = self._execute(query, values)
        return rows

    def update(self, table, keys, values):
        changes = sql.SQL(", ").join(
            sql.SQL("{} = %s").format(sql.Identifier(field.name)) for field in table.fields
        )
        query = sql.SQL("UPDATE {} SET {} WHERE {} RETURNING {}").format(
            sql.Identifier("public", table.name), changes, key_condition(table),
            column_list(table.columns),
        )
        rows, _ = self._execute(query, values + keys)
        return rows

    def delete(self, table, keys):
        query = sql.SQL("DELETE FROM {} WHERE {} RETURNING {}").format(
            sql.Identifier("public", table.name), key_condition(table), column_list(table.columns),
        )
        rows, _ = self._execute(query, keys, deleting=True)
        return rows

    def generate(self, count):
        query = (SQL_DIR / "generate.sql").read_text(encoding="utf-8")
        rows, elapsed = self._execute(query, (count,))
        return rows[0], elapsed

    def search(self, number, params):
        # number задається контролером; значення фільтрів передаються окремо.
        query = (SQL_DIR / f"search_{number}.sql").read_text(encoding="utf-8")
        return self._execute(query, params)
