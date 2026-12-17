
from db import query


def display_feedback_report():
    sql = """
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
            END AS category
        FROM feedback f
        JOIN orders o ON o.order_id = f.order_id
        JOIN customers c ON c.customer_id = o.customer_id
        ORDER BY f.feedback_id
    """

    rows = query(sql)

    if not rows:
        print("No feedback records found.")
        return

    print("\n" + "=" * 100)
    print("                 SHOPEASE - CUSTOMER FEEDBACK REPORT")
    print("=" * 100)

    headers = [
        "ID", "Customer", "Email", "Order ID",
        "Rating", "Feedback", "Category"
    ]

    widths = [4, 18, 28, 12, 7, 38, 10]

    def print_row(values):
        print(
            "| " + " | ".join(
                str(value)[:width].ljust(width)
                for value, width in zip(values, widths)
            ) + " |"
        )

    separator = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    print(separator)
    print_row(headers)
    print(separator)

    good = bad = neutral = 0

    for row in rows:
        category = row["category"]

        if category == "Good":
            good += 1
        elif category == "Bad":
            bad += 1
        else:
            neutral += 1

        print_row([
            row["feedback_id"],
            row["customer_name"],
            row["email"],
            row["order_id"],
            row["rating"],
            row["feedback"] or "",
            category
        ])

    print(separator)

    print("\nFEEDBACK SUMMARY")
    print("-" * 35)
    print(f"Total Feedback : {len(rows)}")
    print(f"Good Feedback  : {good}")
    print(f"Bad Feedback   : {bad}")
    print(f"Neutral        : {neutral}")
    print("-" * 35)

    print("\nFeedback report generated successfully!")


if __name__ == "__main__":
    display_feedback_report()
