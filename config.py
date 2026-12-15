from os import environ
from pathlib import Path


def connection_options():
    options = {
        "host": environ.get("PGHOST", "127.0.0.1"),
        "port": environ.get("PGPORT", "5432"),
        "dbname": environ.get("PGDATABASE", "fleet_rgr"),
        "user": environ.get("PGUSER", "postgres"),
        "connect_timeout": 5,
    }
    if not environ.get("PGPASSFILE") and environ.get("APPDATA"):
        lab_passfile = Path(environ["APPDATA"]) / "postgresql" / "fleet-lab1.pgpass"
        if lab_passfile.is_file():
            options["passfile"] = str(lab_passfile)
    return options
