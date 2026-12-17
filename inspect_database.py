
import json
from db import connect


def inspect_database():
    conn = connect()

    try:
        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        print("\n" + "=" * 70)
        print("             SHOPEASE DATABASE DOCUMENTATION")
        print("=" * 70)

        print(f"\nTotal application tables: {len(tables)}")

        for table_row in tables:
            table = table_row["name"]

            print("\n" + "=" * 70)
            print(f"TABLE: {table.upper()}")
            print("=" * 70)

            # Table structure
            columns = conn.execute(
                f'PRAGMA table_info("{table}")'
            ).fetchall()

            print("\n1. TABLE STRUCTURE")
            print("-" * 70)

            for column in columns:
                primary_key = "PRIMARY KEY" if column["pk"] else ""
                not_null = "NOT NULL" if column["notnull"] else ""

                print(
                    f"Column: {column['name']:<20} "
                    f"Type: {column['type']:<12} "
                    f"{primary_key} {not_null}"
                )

            # Foreign keys
            foreign_keys = conn.execute(
                f'PRAGMA foreign_key_list("{table}")'
            ).fetchall()

            print("\n2. FOREIGN KEYS")

            if foreign_keys:
                for fk in foreign_keys:
                    print(
                        f"{fk['from']} -> "
                        f"{fk['table']}.{fk['to']}"
                    )
            else:
                print("No foreign keys")

            # Record count
            count = conn.execute(
                f'SELECT COUNT(*) AS total FROM "{table}"'
            ).fetchone()["total"]

            print(f"\n3. TOTAL RECORDS: {count}")

            # Sample records
            records = conn.execute(
                f'SELECT * FROM "{table}" LIMIT 3'
            ).fetchall()

            print("\n4. SAMPLE RECORDS (First 3)")
            print("-" * 70)

            if records:
                for record in records:
                    print(json.dumps(
                        dict(record),
                        indent=2,
                        default=str
                    ))
            else:
                print("No records available.")

        print("\n" + "=" * 70)
        print("          DATABASE INSPECTION COMPLETED")
        print("=" * 70)

    finally:
        conn.close()


if __name__ == "__main__":
    inspect_database()
