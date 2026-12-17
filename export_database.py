
import csv
from pathlib import Path
from db import connect

OUTPUT_DIR = Path("database_exports")
OUTPUT_DIR.mkdir(exist_ok=True)

conn = connect()

try:
    tables = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """).fetchall()

    for item in tables:
        table = item["name"]

        rows = conn.execute(
            f'SELECT * FROM "{table}"'
        ).fetchall()

        if not rows:
            continue

        filename = OUTPUT_DIR / f"{table}.csv"

        with open(filename, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=rows[0].keys()
            )
            writer.writeheader()
            writer.writerows([dict(row) for row in rows])

        print(f"Exported {table}: {len(rows)} records")

    print("\nAll database exports completed!")

finally:
    conn.close()
