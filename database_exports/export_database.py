
import csv
from pathlib import Path

from db import connect
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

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

        if table == "feedback":
            rows = conn.execute("""
                SELECT
                    f.feedback_id,
                    c.name AS customer_name,
                    c.email,
                    f.order_id,
                    f.rating,
                    f.feedback,
                    CASE
                        WHEN f.rating > 3 THEN 'Good'
                        WHEN f.rating < 3 THEN 'Bad'
                        ELSE 'Neutral'
                    END AS category,
                    f.created_at
                FROM feedback f
                JOIN orders o ON o.order_id = f.order_id
                JOIN customers c ON c.customer_id = o.customer_id
                ORDER BY f.feedback_id
            """).fetchall()
        else:
            rows = conn.execute(
                f'SELECT * FROM "{table}"'
            ).fetchall()

        if not rows:
            continue

        headers = list(rows[0].keys())
        data = [dict(row) for row in rows]

        # Export CSV
        csv_path = OUTPUT_DIR / f"{table}.csv"

        with open(csv_path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(data)

        print(f"Exported {table}.csv: {len(data)} records")

        # Create a formatted Excel file for feedback
        if table == "feedback":
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Customer Feedback"

            sheet.append(headers)

            for row in data:
                sheet.append([row.get(header) for header in headers])

            # Header formatting
            header_fill = PatternFill(
                fill_type="solid",
                fgColor="1F4E78"
            )
            header_font = Font(
                bold=True,
                color="FFFFFF"
            )

            thin_border = Border(
                left=Side(style="thin", color="808080"),
                right=Side(style="thin", color="808080"),
                top=Side(style="thin", color="808080"),
                bottom=Side(style="thin", color="808080")
            )

            for cell in sheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center"
                )
                cell.border = thin_border

            # Format all data cells with borders
            for row in sheet.iter_rows(min_row=2):
                for cell in row:
                    cell.border = thin_border
                    cell.alignment = Alignment(
                        vertical="center",
                        wrap_text=True
                    )

            # Set readable column widths
            widths = {
                "A": 13,
                "B": 22,
                "C": 30,
                "D": 15,
                "E": 10,
                "F": 55,
                "G": 14,
                "H": 28
            }

            for column, width in widths.items():
                sheet.column_dimensions[column].width = width

            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            sheet.row_dimensions[1].height = 25

            excel_path = OUTPUT_DIR / "feedback.xlsx"
            workbook.save(excel_path)

            print(f"Created formatted Excel table: {excel_path}")

    print("\nAll database exports completed!")

finally:
    conn.close()
