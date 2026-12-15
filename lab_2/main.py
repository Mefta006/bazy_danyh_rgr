import sys
from os import environ
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError

# У GitHub ЛР2 лежить усередині РГР; локально вони можуть бути сусідніми папками.
parent = Path(__file__).resolve().parent.parent
rgr = parent if (parent / "controller.py").is_file() else parent / "rgr"
sys.path.append(str(rgr))

from config import connection_options
from controller import FleetController
from orm_model import OrmFleetModel
from view import FleetView


def database_options():
    return {**connection_options(), "dbname": environ.get("PGDATABASE", "fleet_lab2")}


def main():
    view = FleetView()
    engine = create_engine("postgresql+psycopg://", connect_args=database_options())
    try:
        with engine.connect():
            pass
        FleetController(OrmFleetModel(engine), view).run()
    except (EOFError, KeyboardInterrupt):
        view.message("\nРоботу завершено.")
    except DBAPIError:
        view.message("Не вдалося підключитися до PostgreSQL. Перевірте параметри PGHOST, PGPORT, "
                     "PGDATABASE, PGUSER та файл паролів.")
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
