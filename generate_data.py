
import random
import uuid
from datetime import datetime, timedelta

from db import DB_PATH, init_db, transaction


def generate_data():
    # Remove the previous database so we start with fresh sample data.
    for suffix in ("", "-wal", "-shm"):
        path = str(DB_PATH) + suffix
        try:
            import os
            if os.path.exists(path):
                os.remove(path)
        except PermissionError:
            raise RuntimeError(
                "Close any program using the database and run this script again."
            )

    init_db()

    first_names = [
        "Rahul", "Priya", "Arjun", "Sneha", "Kiran",
        "Ananya", "Vikram", "Divya", "Rohit", "Meera"
    ]

    last_names = [
        "Sharma", "Reddy", "Kumar", "Patel", "Verma",
        "Rao", "Singh", "Gupta", "Das", "Nair"
    ]

    products = [
        ("P001", "Smartphone", 15000, 12),
        ("P002", "Laptop", 55000, 24),
        ("P003", "Headphones", 2000, 6),
        ("P004", "Smart Watch", 3500, 12),
        ("P005", "Keyboard", 1200, 6),
        ("P006", "Mouse", 700, 6),
        ("P007", "Monitor", 12000, 24),
        ("P008", "Tablet", 18000, 12),
    ]

    statuses = ["processing", "shipped", "delivered", "cancelled"]
    now = datetime.now()

    with transaction() as connection:

        # Generate 200 customers
        for i in range(1, 201):
            name = (
                random.choice(first_names) + " " +
                random.choice(last_names)
            )
            email = f"customer{i}@example.com"

            connection.execute(
                """
                INSERT INTO customers
                (customer_id, name, email, phone)
                VALUES (?, ?, ?, ?)
                """,
                (
                    f"CUST{i:04d}",
                    name,
                    email,
                    f"9{random.randint(100000000, 999999999)}"
                )
            )
        
        # Generate 600 orders and their items
        for i in range(1, 601):
            customer_number = random.randint(1, 200)
            customer_id = f"CUST{customer_number:04d}"
            order_id = f"ORD{i:04d}"

            order_date = now - timedelta(days=random.randint(1, 180))
            status = random.choice(statuses)

            selected_products = random.sample(
                products, k=random.randint(1, 3)
            )

            # Generate quantities and calculate the correct total
            selected_items = [
                (product_id, product_name, price, warranty,
                 random.randint(1, 2))
                for product_id, product_name, price, warranty
                in selected_products
            ]

            total = sum(
                price * quantity
                for _, _, price, _, quantity in selected_items
            )

            # 1. Insert order FIRST
            connection.execute(
                """
                INSERT INTO orders
                (order_id, customer_id, order_date, status,
                 total_amount, shipping_address, tracking_number)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id, customer_id, order_date.isoformat(),
                    status, total,
                    f"{random.randint(1, 200)}, Main Road, India",
                    f"TRK{uuid.uuid4().hex[:10].upper()}"
                )
            )

            # 2. Insert order items AFTER the order
            for product_id, product_name, price, warranty, quantity in selected_items:
                connection.execute(
                    """
                    INSERT INTO order_items
                    (order_id, product_id, product_name, quantity,
                     price, warranty_months)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id, product_id, product_name,
                        quantity, price, warranty
                    )
                )

        # Generate 300 support tickets
        subjects = [
            "Order delivery delay",
            "Refund request",
            "Product damaged",
            "Payment issue",
            "Warranty support",
            "Order status enquiry",
            "Product replacement"
        ]

        for i in range(1, 301):
            customer_number = random.randint(1, 200)
            customer_id = f"CUST{customer_number:04d}"
            order_number = random.randint(1, 600)

            created_at = now - timedelta(
                days=random.randint(0, 90)
            )

            connection.execute(
                """
                INSERT INTO tickets
                (ticket_id, customer_id, order_id, subject,
                 description, status, priority, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"TKT{i:04d}",
                    customer_id,
                    f"ORD{order_number:04d}",
                    random.choice(subjects),
                    "Customer contacted support for assistance.",
                    random.choice(["open", "in_progress", "closed"]),
                    random.choice(["low", "normal", "high"]),
                    created_at.isoformat(),
                    created_at.isoformat()
                )
            )

    print("ShopEase sample data generated successfully!")
    print("Customers: 200")
    print("Orders: 600")
    print("Tickets: 300")


if __name__ == "__main__":
    generate_data()
