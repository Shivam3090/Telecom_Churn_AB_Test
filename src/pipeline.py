"""Run the bronze -> silver -> gold pipeline in DuckDB, then the data-quality gates.

Run from the repo root after generate.py:  python src/pipeline.py
The pipeline stops with an error if any quality gate fails, so bad data
never reaches the analysis.
"""
import sys
from pathlib import Path

import duckdb

DB = Path("data/lake/telecom.duckdb")
SQL_DIR = Path("sql")

# Each gate is a query that counts problem rows. Every gate must return 0.
GATES = {
    "customers: one row per customer":
        "select count(*) - count(distinct customer_id) from silver.customers",
    "customers: every province mapped to a code":
        "select count(*) from silver.customers where province is null",
    "usage: no negative data readings":
        "select count(*) from silver.usage where data_gb < 0",
    "assignments: one arm per customer":
        "select count(*) from (select customer_id from silver.assignments "
        "group by 1 having count(distinct arm) > 1)",
    "gold: one row per customer":
        "select count(*) - count(distinct customer_id) from gold.experiment_customers",
    "gold: no cancellation before assignment":
        "select count(*) from gold.experiment_customers where cancel_date < assigned_at",
    "gold: no missing ARPU after fill":
        "select count(*) from gold.experiment_customers where monthly_arpu is null",
    "gold: every customer has usage history":
        "select count(*) from gold.experiment_customers where avg_data_gb is null",
    "reconciliation: raw assignments = gold + rejected":
        """select (select count(distinct customer_id) from bronze.assignments)
                - (select count(*) from gold.experiment_customers)
                - (select count(distinct customer_id) from silver.rejects
                   where source in ('assignments', 'experiment'))""",
}


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB))

    for path in sorted(SQL_DIR.glob("*.sql")):
        con.execute(path.read_text(encoding="utf-8"))
        print(f"ran {path.name}")

    print("\nData-quality gates")
    failed = 0
    for name, sql in GATES.items():
        bad = con.execute(sql).fetchone()[0]
        status = "PASS" if bad == 0 else f"FAIL ({bad} rows)"
        failed += bad != 0
        print(f"  {status:<14} {name}")

    print("\nRejected rows")
    for source, reason, n in con.execute(
        "select source, reason, count(*) from silver.rejects group by all order by 1"
    ).fetchall():
        print(f"  {n:>5}  {source}: {reason}")

    n = con.execute("select count(*) from gold.experiment_customers").fetchone()[0]
    arms = ", ".join(f"{arm} {c:,}" for arm, c in con.execute(
        "select arm, count(*) from gold.experiment_customers group by arm order by arm"
    ).fetchall())
    print(f"\ngold.experiment_customers: {n:,} customers ({arms})")

    if failed:
        sys.exit(f"{failed} quality gate(s) failed. Fix the data before analysing it.")


if __name__ == "__main__":
    main()
