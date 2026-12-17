
from datetime import datetime
from db import query, transaction

# Sample reviews for demonstration purposes
demo_reviews = [
    (5, "Excellent product and very fast delivery."),
    (4, "Good quality and worth the money."),
    (2, "Product quality was disappointing."),
    (1, "Received a damaged product. Not satisfied."),
    (3, "Average experience. There is room for improvement."),
    (5, "Very happy with my purchase. Works perfectly."),
    (2, "The product did not meet my expectations."),
    (4, "Good product, but delivery could be faster."),
    (1, "Poor quality. I am disappointed with this purchase."),
    (3, "It is okay for the price."),
]

# Get customers who already have feedback
existing = query("""
    SELECT DISTINCT o.customer_id
    FROM feedback f
    JOIN orders o ON o.order_id = f.order_id
""")

existing_customers = {row["customer_id"] for row in existing}

# Find delivered orders belonging to different customers
orders = query("""
    SELECT o.order_id, o.customer_id
    FROM orders o
    WHERE LOWER(o.status) = 'delivered'
    ORDER BY o.order_id
""")

selected = []
seen_customers = set(existing_customers)

for order in orders:
    if order["customer_id"] not in seen_customers:
        selected.append(order)
        seen_customers.add(order["customer_id"])

    if len(selected) == len(demo_reviews):
        break

if not selected:
    print("No eligible customers found for new demo feedback.")
else:
    with transaction() as connection:
        for order, (rating, comment) in zip(selected, demo_reviews):
            connection.execute("""
                INSERT INTO feedback
                    (order_id, rating, feedback, created_at)
                VALUES (?, ?, ?, ?)
            """, (
                order["order_id"],
                rating,
                comment,
                datetime.now().isoformat()
            ))

    print(f"Successfully added {len(selected)} demo feedback records.")

# Display the feedback table with customer details
records = query("""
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
""")

print("\nCUSTOMER FEEDBACK TABLE")
print("-" * 100)

for row in records:
    print(
        f"ID: {row['feedback_id']} | "
        f"Customer: {row['customer_name']} | "
        f"Order: {row['order_id']} | "
        f"Rating: {row['rating']}/5 | "
        f"Category: {row['category']}"
    )
    print(f"Feedback: {row['feedback']}")
    print("-" * 100)
