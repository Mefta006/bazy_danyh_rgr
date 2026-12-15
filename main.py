import sys

import psycopg

from config import connection_options
from controller import FleetController
from model import FleetModel
from view import FleetView


def main():
    view = FleetView()
    try:
        with psycopg.connect(**connection_options(), autocommit=True) as connection:
            FleetController(FleetModel(connection), view).run()
    except (EOFError, KeyboardInterrupt):
        view.message("\nРоботу завершено.")
    except psycopg.Error:
        view.message("Не вдалося підключитися до PostgreSQL. Перевірте параметри PGHOST, PGPORT, "
                     "PGDATABASE, PGUSER та файл паролів.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
