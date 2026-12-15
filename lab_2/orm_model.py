from contextlib import contextmanager
from time import perf_counter

import psycopg
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from model import DatabaseError, PAGE_SIZE, SQL_DIR
from orm_tables import Assignment, Department, Driver, Vehicle


ENTITIES = {
    "departments": Department,
    "drivers": Driver,
    "vehicles": Vehicle,
    "driver_vehicle_assignments": Assignment,
}


def values_dict(table, values):
    return {field.name: value for field, value in zip(table.fields, values, strict=True)}


def record(table, entity):
    return tuple(getattr(entity, field.name) for field in table.columns)


class OrmFleetModel:
    """Альтернативна реалізація контракту FleetModel із РГР."""

    def __init__(self, engine):
        self.engine = engine

    @contextmanager
    def _transaction(self, *, deleting=False):
        with Session(self.engine, join_transaction_mode="create_savepoint") as session:
            try:
                yield session
                session.commit()
            except DBAPIError as exc:
                session.rollback()
                original = exc.orig
                if isinstance(original, psycopg.errors.UniqueViolation):
                    message = "Запис із таким унікальним значенням або ключем уже є."
                elif isinstance(original, psycopg.errors.ForeignKeyViolation):
                    message = ("Видалення заборонено: на запис посилаються інші таблиці."
                               if deleting else "Пов’язаний запис не існує. Перевірте введені ID.")
                elif isinstance(original, (psycopg.errors.CheckViolation,
                                           psycopg.errors.NotNullViolation, psycopg.DataError)):
                    if getattr(original.diag, "constraint_name", None) == "assignment_not_before_hire":
                        message = "Дата допуску не може передувати даті найму водія."
                    else:
                        message = "Значення не відповідає типу або обмеженню таблиці."
                elif isinstance(original, psycopg.errors.UndefinedTable):
                    message = "Таблиці відсутні. Виконайте sql/01_schema.sql."
                elif isinstance(original, psycopg.OperationalError):
                    message = "Не вдалося виконати операцію. Перевірте з’єднання з PostgreSQL."
                else:
                    message = "PostgreSQL відхилив операцію. Зміни не підтверджено."
                raise DatabaseError(message) from exc

    def list_rows(self, table, page):
        entity = ENTITIES[table.name]
        statement = (
            select(entity)
            .order_by(*(getattr(entity, field.name) for field in table.keys))
            .limit(PAGE_SIZE + 1)
            .offset((page - 1) * PAGE_SIZE)
        )
        with self._transaction() as session:
            rows = session.scalars(statement).all()
            return [record(table, row) for row in rows[:PAGE_SIZE]], len(rows) > PAGE_SIZE

    def add(self, table, values):
        entity = ENTITIES[table.name](**values_dict(table, values))
        with self._transaction() as session:
            session.add(entity)
            session.flush()
            return [record(table, entity)]

    def update(self, table, keys, values):
        with self._transaction() as session:
            entity = session.get(ENTITIES[table.name], keys, with_for_update=True)
            if entity is None:
                return []
            for name, value in values_dict(table, values).items():
                setattr(entity, name, value)
            session.flush()
            return [record(table, entity)]

    def delete(self, table, keys):
        with self._transaction(deleting=True) as session:
            entity = session.get(ENTITIES[table.name], keys, with_for_update=True)
            if entity is None:
                return []
            values = record(table, entity)
            session.delete(entity)
            return [values]

    def generate(self, count):
        query = (SQL_DIR / "generate.sql").read_text(encoding="utf-8")
        start = perf_counter()
        with self._transaction() as session:
            counts = tuple(session.connection().exec_driver_sql(query, (count,)).one())
        return counts, (perf_counter() - start) * 1000

    def search(self, number, params):
        if number == 1:
            pattern, start_year, end_year = params
            statement = (
                select(Vehicle.registration_number, Vehicle.model, Vehicle.production_year, Department.name)
                .join(Vehicle.department)
                .where(Vehicle.model.like(pattern), Vehicle.production_year.between(start_year, end_year))
                .order_by(Vehicle.production_year.desc(), Vehicle.vehicle_id)
            )
        elif number == 2:
            start_date, end_date = params
            statement = (
                select(Assignment.assigned_on, Driver.full_name, Vehicle.registration_number, Department.name)
                .join(Assignment.driver).join(Assignment.vehicle).join(Vehicle.department)
                .where(Assignment.assigned_on.between(start_date, end_date))
                .order_by(Assignment.assigned_on, Assignment.driver_id, Assignment.vehicle_id)
            )
        else:
            pattern, has_vehicles = params
            quantity = func.count(Vehicle.vehicle_id)
            statement = (
                select(Department.name, Department.location, quantity, quantity > 0)
                .outerjoin(Department.vehicles)
                .where(Department.location.like(pattern))
                .group_by(Department.department_id, Department.name, Department.location)
                .having((quantity > 0) == has_vehicles)
                .order_by(quantity.desc(), Department.department_id)
            )
        start = perf_counter()
        with self._transaction() as session:
            rows = [tuple(row) for row in session.execute(statement.limit(PAGE_SIZE))]
        return rows, (perf_counter() - start) * 1000
