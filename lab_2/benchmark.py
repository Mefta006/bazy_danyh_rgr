import json
from pathlib import Path
from statistics import median

import psycopg

from main import database_options


ROOT = Path(__file__).resolve().parent
REPEATS = 5


def measure(connection, queries):
    measurements = []
    for query in queries:
        explain = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query
        connection.execute(explain).fetchone()  # прогрів кешу, поза вимірюваннями
        plans = [connection.execute(explain).fetchone()[0][0] for _ in range(REPEATS)]
        measurements.append(plans)
    return measurements


def summarize(plans):
    timings = [plan["Execution Time"] for plan in plans]
    middle = median(timings)
    plan = min(plans, key=lambda sample: abs(sample["Execution Time"] - middle))["Plan"]
    return {
        "median_ms": middle,
        "samples_ms": timings,
        "shared_hits": plan["Shared Hit Blocks"],
        "shared_reads": plan["Shared Read Blocks"],
    }


def main():
    queries = (ROOT / "sql/02_index_queries.sql").read_text(encoding="utf-8").strip().split("\n\n")
    indexes = (ROOT / "sql/01_indexes.sql").read_text(encoding="utf-8")
    with psycopg.connect(**database_options(), autocommit=True) as connection:
        connection.execute("ANALYZE public.vehicles")
        connection.execute("ANALYZE public.departments")
        with connection.transaction(force_rollback=True):
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            connection.execute("DROP INDEX IF EXISTS public.lab2_vehicle_year_btree, "
                               "public.lab2_vehicle_batch_position_brin")
            before = measure(connection, queries)
            results = [connection.execute(query).fetchall() for query in queries]
            connection.execute(indexes)
            connection.execute("ANALYZE public.vehicles")  # статистика, зокрема для виразу
            after = measure(connection, queries)
            assert results == [connection.execute(query).fetchall() for query in queries]
            profile = connection.execute("""
                SELECT count(*), min(production_year), max(production_year),
                       corr(vehicle_id, substring(registration_number
                           FROM '^RGR-[[:xdigit:]-]{36}-([0-9]{1,7})$')::integer)
                FROM public.vehicles
            """).fetchone()

    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    (evidence / "index_plans.json").write_text(
        json.dumps({"before": before, "after": after}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    summary = {"vehicle_profile": profile, "queries": [
        {"query": number, "rows": len(rows), "sample_rows": rows[:5],
         "before": summarize(before[number - 1]), "after": summarize(after[number - 1])}
        for number, rows in enumerate(results, 1)
    ]}
    rendered = json.dumps(summary, ensure_ascii=False, default=str, indent=2)
    (evidence / "index_summary.json").write_text(rendered + "\n", encoding="utf-8", newline="\n")
    print(rendered)


if __name__ == "__main__":
    main()
