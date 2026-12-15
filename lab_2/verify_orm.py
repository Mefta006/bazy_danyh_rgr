from datetime import date

import psycopg
from sqlalchemy import create_engine

from main import database_options
from model import DatabaseError, FleetModel, TABLES
from orm_model import OrmFleetModel


def expect_error(operation, starts_with):
    try:
        operation()
    except DatabaseError as exc:
        assert str(exc).startswith(starts_with), exc
        print(exc)
    else:
        raise AssertionError("Очікувана помилка не виникла.")


def compare_reads(orm, original):
    for table in TABLES:
        assert orm.list_rows(table, 1) == original.list_rows(table, 1)
        print(f"SELECT {table.name}: сторінка та ознака наступної сторінки збігаються.")
    cases = (
        (1, ("Ford%", 2020, 2026)),
        (2, (date(2026, 9, 1), date(2026, 9, 10))),
        (3, ("%", True)),
        (3, ("%", False)),
    )
    for number, params in cases:
        actual, elapsed = orm.search(number, params)
        expected, _ = original.search(number, params)
        assert actual == expected
        print(f"Пошук {number} {params}: {len(actual)} рядків, точний збіг з SQL; ORM {elapsed:.2f} мс.")


def verify_changes(orm, connection):
    departments, drivers, vehicles, assignments = TABLES
    department = orm.add(departments, ("ЛР2: контрольний підрозділ", "Київ"))[0][0]
    driver = orm.add(drivers, ("ЛР2-TEST", "Контрольний Водій", date(2025, 1, 1)))[0][0]
    vehicle = orm.add(vehicles, ("ЛР2-TEST", "Ford Transit", 2024, department))[0][0]
    keys = (driver, vehicle)
    assert orm.add(assignments, (*keys, date(2025, 2, 1))) == [(*keys, date(2025, 2, 1))]
    print("INSERT: додано записи всіх чотирьох таблиць, включно з допуском.")

    assert orm.update(departments, (department,), ("ЛР2: контрольний підрозділ", "Львів"))
    assert orm.update(drivers, (driver,), ("ЛР2-TEST", "Водій Після Редагування", date(2025, 1, 1)))
    assert orm.update(vehicles, (vehicle,), ("ЛР2-TEST", "Ford Transit", 2025, department))
    assert orm.update(assignments, keys, (*keys, date(2025, 3, 1))) == [(*keys, date(2025, 3, 1))]
    saved = connection.exec_driver_sql("""
        SELECT dp.location, d.full_name, v.production_year, a.assigned_on
        FROM public.driver_vehicle_assignments a
        JOIN public.vehicles v USING (vehicle_id)
        JOIN public.drivers d USING (driver_id)
        JOIN public.departments dp USING (department_id)
        WHERE a.driver_id = %s AND a.vehicle_id = %s
    """, keys).one()
    assert tuple(saved) == ("Львів", "Водій Після Редагування", 2025, date(2025, 3, 1))
    print(f"UPDATE: спільний SQL-запит підтвердив стан усіх таблиць: {tuple(saved)}.")

    expect_error(lambda: orm.delete(departments, (department,)), "Видалення заборонено")
    expect_error(lambda: orm.add(assignments, (*keys, date(2025, 3, 1))), "Запис із таким")
    for table, record_keys in (
        (assignments, keys), (vehicles, (vehicle,)), (drivers, (driver,)), (departments, (department,)),
    ):
        assert orm.delete(table, record_keys)
        assert orm.delete(table, record_keys) == []
    print("DELETE: після помилок видалено всі тестові записи в порядку залежностей.")
    assert orm.generate(4)[0] == (4, 4, 4, 3)
    print("Генерація SQL через ORM Model: 4 підрозділи, 4 водії, 4 авто, 3 допуски.")


def main():
    options = database_options()
    engine = create_engine("postgresql+psycopg://", connect_args=options)
    try:
        with psycopg.connect(**options, autocommit=True) as original:
            compare_reads(OrmFleetModel(engine), FleetModel(original))
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                verify_changes(OrmFleetModel(connection), connection)
            finally:
                transaction.rollback()
        print("Тестові зміни відкочено; початкові дані збережено.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
