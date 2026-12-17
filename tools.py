
import uuid
from datetime import datetime, timedelta

from db import query, query_one, read, transaction


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def generate_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:10].upper()}"


def create_ticket(customer_id, subject, description, order_id=None):
    ticket_id = generate_id("TKT")
    now = datetime.now().isoformat()

    with transaction() as connection:
        connection.execute(
            """
            INSERT INTO tickets
            (ticket_id, customer_id, order_id, subject,
             description, status, priority, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'open', 'normal', ?, ?)
            """,
            (ticket_id, customer_id, order_id, subject,
             description, now, now)
        )

    return {"success": True, "ticket_id": ticket_id}


def get_ticket(ticket_id):
    return query_one(
        "SELECT * FROM tickets WHERE ticket_id = ?",
        (ticket_id,)
    )


def get_customer_email(customer_id):
    customer = query_one(
        "SELECT email FROM customers WHERE customer_id = ?",
        (customer_id,)
    )
    return customer["email"] if customer else None


def _verified_order(order_id, customer_email):
    order = query_one(
        """
        SELECT o.*, c.email
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_id = ?
        """,
        (order_id,)
    )

    if not order:
        return None, "Order not found."

    if order["email"].lower() != customer_email.lower():
        return None, "Customer email verification failed."

    return order, None


# --------------------------------------------------
# READ-ONLY TOOLS
# --------------------------------------------------

def lookup_order(order_id, customer_email):
    order, error = _verified_order(order_id, customer_email)

    if error:
        return {"success": False, "message": error}

    items = query(
        "SELECT * FROM order_items WHERE order_id = ?",
        (order_id,)
    )

    return {
        "success": True,
        "order": order,
        "items": items
    }


def list_customer_orders(customer_email):
    return query(
        """
        SELECT o.order_id, o.order_date, o.status,
               o.total_amount, o.tracking_number
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE LOWER(c.email) = LOWER(?)
        ORDER BY o.order_date DESC
        """,
        (customer_email,)
    )


def search_policy(keyword):
    policies = {
        "refund": "Refunds are available for eligible orders within 7 days of delivery.",
        "cancellation": "Orders can be cancelled before they are shipped.",
        "warranty": "Warranty claims are subject to the product warranty period.",
        "delivery": "Delivery usually takes 3 to 7 business days."
    }

    keyword = keyword.lower()

    return {
        key: value
        for key, value in policies.items()
        if keyword in key or keyword in value.lower()
    }


# --------------------------------------------------
# REFUND ELIGIBILITY
# --------------------------------------------------

def check_refund_eligibility(order_id, customer_email):
    order, error = _verified_order(order_id, customer_email)

    if error:
        return {"eligible": False, "reason": error}

    if order["status"] != "delivered":
        return {
            "eligible": False,
            "reason": "Only delivered orders can be refunded."
        }

    delivered_date = datetime.fromisoformat(order["order_date"])

    if datetime.now() - delivered_date > timedelta(days=7):
        return {
            "eligible": False,
            "reason": "The 7-day refund period has expired."
        }

    existing = query_one(
        "SELECT refund_id FROM refunds WHERE order_id = ?",
        (order_id,)
    )

    if existing:
        return {
            "eligible": False,
            "reason": "A refund has already been requested."
        }

    return {
        "eligible": True,
        "amount": order["total_amount"],
        "reason": "Order meets refund eligibility conditions."
    }


# --------------------------------------------------
# REFUND ACTION
# --------------------------------------------------

def issue_refund(order_id, customer_email, reason):
    with transaction() as connection:
        order = connection.execute(
            """
            SELECT o.*, c.email
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if not order:
            return {"success": False, "message": "Order not found."}

        if order["email"].lower() != customer_email.lower():
            return {"success": False, "message": "Email verification failed."}

        if order["status"] != "delivered":
            return {"success": False, "message": "Order is not delivered."}

        delivered_date = datetime.fromisoformat(order["order_date"])

        if datetime.now() - delivered_date > timedelta(days=7):
            return {"success": False, "message": "Refund period expired."}

        existing = connection.execute(
            "SELECT refund_id FROM refunds WHERE order_id = ?",
            (order_id,)
        ).fetchone()

        if existing:
            return {"success": False, "message": "Refund already exists."}

        refund_id = generate_id("REF")

        connection.execute(
            """
            INSERT INTO refunds
            (refund_id, order_id, customer_id, amount,
             reason, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'approved', ?)
            """,
            (
                refund_id, order_id, order["customer_id"],
                order["total_amount"], reason,
                datetime.now().isoformat()
            )
        )

    return {
        "success": True,
        "refund_id": refund_id,
        "amount": order["total_amount"]
    }


# --------------------------------------------------
# ORDER CANCELLATION
# --------------------------------------------------

def cancel_order(order_id, customer_email, reason):
    with transaction() as connection:
        order = connection.execute(
            """
            SELECT o.*, c.email
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if not order:
            return {"success": False, "message": "Order not found."}

        if order["email"].lower() != customer_email.lower():
            return {"success": False, "message": "Email verification failed."}

        if order["status"] != "processing":
            return {
                "success": False,
                "message": "Only processing orders can be cancelled."
            }

        existing = connection.execute(
            "SELECT cancellation_id FROM cancellations WHERE order_id = ?",
            (order_id,)
        ).fetchone()

        if existing:
            return {
                "success": False,
                "message": "Order already has a cancellation record."
            }

        cancellation_id = generate_id("CAN")

        connection.execute(
            """
            INSERT INTO cancellations
            (cancellation_id, order_id, customer_id,
             reason, status, created_at)
            VALUES (?, ?, ?, ?, 'approved', ?)
            """,
            (
                cancellation_id, order_id, order["customer_id"],
                reason, datetime.now().isoformat()
            )
        )

        connection.execute(
            "UPDATE orders SET status = 'cancelled' WHERE order_id = ?",
            (order_id,)
        )

    return {
        "success": True,
        "cancellation_id": cancellation_id,
        "message": "Order cancelled successfully."
    }

def check_warranty(order_id, product_id, customer_email):
    order, error = _verified_order(order_id, customer_email)

    if error:
        return {"eligible": False, "reason": error}

    if order["status"] != "delivered":
        return {
            "eligible": False,
            "reason": "Warranty is available only for delivered orders."
        }

    item = query_one(
        """
        SELECT * FROM order_items
        WHERE order_id = ? AND product_id = ?
        """,
        (order_id, product_id)
    )

    if not item:
        return {"eligible": False, "reason": "Product not found in order."}

    if item["warranty_months"] <= 0:
        return {"eligible": False, "reason": "Warranty is unavailable."}

    purchase_date = datetime.fromisoformat(order["order_date"])
    warranty_end = purchase_date + timedelta(
        days=item["warranty_months"] * 30
    )

    if datetime.now() > warranty_end:
        return {"eligible": False, "reason": "Warranty has expired."}

    existing = query_one(
        """
        SELECT claim_id FROM warranty_claims
        WHERE order_id = ? AND product_id = ?
        """,
        (order_id, product_id)
    )

    if existing:
        return {"eligible": False, "reason": "Warranty claim already exists."}

    return {
        "eligible": True,
        "product": item["product_name"],
        "warranty_months": item["warranty_months"]
    }

def claim_warranty(order_id, product_id, customer_email, issue):
    with transaction() as connection:
        order = connection.execute(
            """
            SELECT o.*, c.email
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            WHERE o.order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if not order:
            return {"success": False, "message": "Order not found."}

        if order["email"].lower() != customer_email.lower():
            return {"success": False, "message": "Email verification failed."}

        if order["status"] != "delivered":
            return {
                "success": False,
                "message": "Warranty is available only for delivered orders."
            }

        item = connection.execute(
            """
            SELECT * FROM order_items
            WHERE order_id = ? AND product_id = ?
            """,
            (order_id, product_id)
        ).fetchone()

        if not item:
            return {"success": False, "message": "Product not found in order."}

        if item["warranty_months"] <= 0:
            return {"success": False, "message": "Warranty is unavailable."}

        purchase_date = datetime.fromisoformat(order["order_date"])
        warranty_end = purchase_date + timedelta(
            days=item["warranty_months"] * 30
        )

        if datetime.now() > warranty_end:
            return {"success": False, "message": "Warranty has expired."}

        existing = connection.execute(
            """
            SELECT claim_id FROM warranty_claims
            WHERE order_id = ? AND product_id = ?
            """,
            (order_id, product_id)
        ).fetchone()

        if existing:
            return {"success": False, "message": "Warranty claim already exists."}

        claim_id = generate_id("WAR")

        connection.execute(
            """
            INSERT INTO warranty_claims
            (claim_id, order_id, customer_id, product_id,
             issue, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'submitted', ?)
            """,
            (
                claim_id, order_id, order["customer_id"],
                product_id, issue, datetime.now().isoformat()
            )
        )

    return {"success": True, "claim_id": claim_id}

def escalate_to_human(ticket_id, customer_id, reason):
    ticket = get_ticket(ticket_id)

    if not ticket:
        return {"success": False, "message": "Ticket not found."}

    if ticket["customer_id"] != customer_id:
        return {"success": False, "message": "Customer verification failed."}

    escalation_id = generate_id("ESC")

    with transaction() as connection:
        connection.execute(
            """
            INSERT INTO escalations
            (escalation_id, ticket_id, customer_id,
             reason, status, created_at)
            VALUES (?, ?, ?, ?, 'pending', ?)
            """,
            (
                escalation_id, ticket_id, customer_id,
                reason, datetime.now().isoformat()
            )
        )

        connection.execute(
            """
            UPDATE tickets
            SET status = 'in_progress', updated_at = ?
            WHERE ticket_id = ?
            """,
            (datetime.now().isoformat(), ticket_id)
        )

    return {"success": True, "escalation_id": escalation_id}


# --------------------------------------------------
# TICKET RESOLUTION
# --------------------------------------------------

def resolve_ticket(ticket_id, customer_id, resolution):
    with transaction() as connection:
        ticket = connection.execute(
            "SELECT * FROM tickets WHERE ticket_id = ?",
            (ticket_id,)
        ).fetchone()

        if not ticket:
            return {"success": False, "message": "Ticket not found."}

        if ticket["customer_id"] != customer_id:
            return {"success": False, "message": "Customer verification failed."}

        if ticket["status"] == "closed":
            return {"success": False, "message": "Ticket is already closed."}

        connection.execute(
            """
            UPDATE tickets
            SET status = 'closed',
                description = description || ?,
                updated_at = ?
            WHERE ticket_id = ?
            """,
            (
                "\nResolution: " + resolution,
                datetime.now().isoformat(),
                ticket_id
            )
        )

    return {"success": True, "message": "Ticket resolved successfully."}


# --------------------------------------------------
# CUSTOMER FEEDBACK
# --------------------------------------------------

def add_feedback(order_id, rating, feedback="", ticket_id=None):
    """Save feedback unless the order is still shipped or processing."""

    if not isinstance(order_id, str) or not order_id.strip():
        return {"success": False, "error": "An order ID is required."}

    if type(rating) is not int or not 1 <= rating <= 5:
        return {
            "success": False,
            "error": "Rating must be a whole number from 1 to 5."
        }

    if feedback is not None and not isinstance(feedback, str):
        return {"success": False, "error": "Feedback must be text."}

    order_id = order_id.strip().upper()

    with transaction() as connection:

        order = connection.execute(
            """
            SELECT order_id, customer_id, status
            FROM orders
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchone()

        if order is None:
            return {
                "success": False,
                "error": f"Order {order_id} not found."
            }

        if order["status"] in ("shipped", "processing"):
            return {
                "success": False,
                "error": f"Feedback cannot be submitted for an order that is {order['status']}.",
                "status": order["status"]
            }

        if ticket_id:
            ticket = connection.execute(
                """
                SELECT ticket_id, customer_id, order_id, status
                FROM tickets
                WHERE ticket_id = ?
                """,
                (ticket_id,)
            ).fetchone()

            if ticket is None:
                return {
                    "success": False,
                    "error": f"Ticket {ticket_id} not found."
                }

            if ticket["customer_id"] != order["customer_id"]:
                return {
                    "success": False,
                    "error": "Ticket does not belong to this order's customer."
                }

            if ticket["order_id"] not in (None, order["order_id"]):
                return {
                    "success": False,
                    "error": "Ticket is linked to a different order."
                }

            if ticket["status"] == "closed":
                return {
                    "success": False,
                    "error": "Ticket is already closed."
                }

        connection.execute(
            """
            INSERT INTO feedback (order_id, rating, feedback, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                order["order_id"],
                rating,
                feedback.strip() or None if feedback else None,
                datetime.now().isoformat()
            )
        )

        if ticket_id:
            connection.execute(
                """
                UPDATE tickets
                SET order_id = ?,
                    status = 'closed',
                    description = COALESCE(description, '') || ?,
                    updated_at = ?
                WHERE ticket_id = ?
                """,
                (
                    order["order_id"],
                    f"\nFeedback submitted for order {order['order_id']}.",
                    datetime.now().isoformat(),
                    ticket_id
                )
            )

    return {
        "success": True,
        "order_id": order["order_id"],
        "status": order["status"],
        "rating": rating,
        "ticket_id": ticket_id,
        "message": "Feedback submitted successfully."
    }

# --------------------------------------------------
# TOOL REGISTRY
# --------------------------------------------------

TOOL_FUNCTIONS = {
    "lookup_order": lookup_order,
    "list_customer_orders": list_customer_orders,
    "search_policy": search_policy,
    "check_refund_eligibility": check_refund_eligibility,
    "issue_refund": issue_refund,
    "cancel_order": cancel_order,
    "check_warranty": check_warranty,
    "claim_warranty": claim_warranty,
    "create_ticket": create_ticket,
    "get_ticket": get_ticket,
    "get_customer_email": get_customer_email,
    "escalate_to_human": escalate_to_human,
    "resolve_ticket": resolve_ticket,
    "add_feedback": add_feedback,
}


def run_tool(name, arguments):
    if name not in TOOL_FUNCTIONS:
        return {"success": False, "message": f"Unknown tool: {name}"}

    try:
        return TOOL_FUNCTIONS[name](**arguments)
    except Exception as error:
        return {
            "success": False,
            "message": f"Tool execution failed: {error}"
        }
