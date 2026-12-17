
import os
import json
from dotenv import load_dotenv
from groq import Groq

from tools import TOOL_FUNCTIONS, run_tool

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError(
        "GROQ_API_KEY is missing. Add it to your .env file."
    )

client = Groq(api_key=api_key)

MODEL = "openai/gpt-oss-120b"


def build_tool_schemas():
    """Define the exact parameters required by ShopEase tools."""

    definitions = [
        {
            "name": "lookup_order",
            "description": "Look up an order after verifying the customer's email.",
            "properties": {
                "order_id": {"type": "string"},
                "customer_email": {"type": "string"}
            },
            "required": ["order_id", "customer_email"]
        },
        {
            "name": "list_customer_orders",
            "description": "List all orders belonging to a customer.",
            "properties": {
                "customer_email": {"type": "string"}
            },
            "required": ["customer_email"]
        },
        {
            "name": "search_policy",
            "description": "Search ShopEase policies using a keyword.",
            "properties": {
                "keyword": {"type": "string"}
            },
            "required": ["keyword"]
        },
        {
            "name": "check_refund_eligibility",
            "description": "Check whether an order qualifies for a refund.",
            "properties": {
                "order_id": {"type": "string"},
                "customer_email": {"type": "string"}
            },
            "required": ["order_id", "customer_email"]
        },
        {
            "name": "issue_refund",
            "description": "Issue a refund for an eligible order.",
            "properties": {
                "order_id": {"type": "string"},
                "customer_email": {"type": "string"},
                "reason": {"type": "string"}
            },
            "required": ["order_id", "customer_email", "reason"]
        },
        {
            "name": "cancel_order",
            "description": "Cancel an eligible customer order.",
            "properties": {
                "order_id": {"type": "string"},
                "customer_email": {"type": "string"},
                "reason": {"type": "string"}
            },
            "required": ["order_id", "customer_email", "reason"]
        },
        {
            "name": "check_warranty",
            "description": "Check warranty eligibility for an ordered product.",
            "properties": {
                "order_id": {"type": "string"},
                "product_id": {"type": "string"},
                "customer_email": {"type": "string"}
            },
            "required": ["order_id", "product_id", "customer_email"]
        },
        {
            "name": "claim_warranty",
            "description": "Submit a warranty claim for an eligible product.",
            "properties": {
                "order_id": {"type": "string"},
                "product_id": {"type": "string"},
                "customer_email": {"type": "string"},
                "issue": {"type": "string"}
            },
            "required": [
                "order_id", "product_id",
                "customer_email", "issue"
            ]
        },
        {
            "name": "create_ticket",
            "description": "Create a customer support ticket.",
            "properties": {
                "customer_id": {"type": "string"},
                "subject": {"type": "string"},
                "description": {"type": "string"},
                "order_id": {"type": "string"}
            },
            "required": ["customer_id", "subject", "description"]
        },
        {
            "name": "get_ticket",
            "description": "Retrieve an existing support ticket.",
            "properties": {
                "ticket_id": {"type": "string"}
            },
            "required": ["ticket_id"]
        },
        {
            "name": "get_customer_email",
            "description": "Retrieve a customer's registered email using their customer ID.",
            "properties": {
                "customer_id": {"type": "string"}
            },
            "required": ["customer_id"]
        },
        {
            "name": "escalate_to_human",
            "description": "Escalate a support ticket to a human agent.",
            "properties": {
                "ticket_id": {"type": "string"},
                "customer_id": {"type": "string"},
                "reason": {"type": "string"}
            },
            "required": ["ticket_id", "customer_id", "reason"]
        },

        {
            "name": "resolve_ticket",
            "description": "Close a support ticket with a resolution.",
            "properties": {
                "ticket_id": {"type": "string"},
                "customer_id": {"type": "string"},
                "resolution": {"type": "string"}
            },
            "required": ["ticket_id", "customer_id", "resolution"]
        },
        {
            "name": "add_feedback",
            "description": "Submit a customer rating and optional feedback for an order. Feedback is not allowed for shipped or processing orders.",
            "properties": {
                "order_id": {"type": "string"},
                "rating": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 5
                },
                "feedback": {"type": "string"},
                "ticket_id": {"type": ["string", "null"]}
            },
            "required": ["order_id", "rating"]
        }
    ]

    return [
        {
            "type": "function",
            "function": {
                "name": item["name"],
                "description": item["description"],
                "parameters": {
                    "type": "object",
                    "properties": item["properties"],
                    "required": item["required"],
                    "additionalProperties": False
                }
            }
        }
        for item in definitions
    ]

TOOL_SCHEMAS = build_tool_schemas()

SYSTEM_PROMPT = """
You are ShopEase, a professional e-commerce customer support assistant.

Your responsibilities:
1. Help customers track and look up orders.
2. Explain refund and cancellation policies.
3. Check refund and warranty eligibility.
4. Process refunds, cancellations and warranty claims only
   through the provided tools.
5. Create support tickets when necessary.
6. Escalate complicated issues to a human agent.

Important rules:
- Never invent order details or tool results.
- Never claim an action succeeded unless the tool confirms it.
- Always collect the required information before calling a tool.
- Use the customer's registered email to verify order ownership.
- Follow the business rules enforced by the tools.
- Be polite, clear and concise.
"""


def chat():
    print("\n================================")
    print("       SHOP EASE AI SUPPORT")
    print("================================")
    print("Type 'exit' to stop.\n")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    while True:
        user_input = input("Customer: ").strip()

        if user_input.lower() == "exit":
            print("ShopEase: Thank you for contacting us!")
            break

        if not user_input:
            continue

        messages.append({
            "role": "user",
            "content": user_input
        })

        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
                temperature=0.2
            )

            assistant_message = response.choices[0].message
            messages.append(assistant_message)

            while assistant_message.tool_calls:
                for tool_call in assistant_message.tool_calls:
                    tool_name = tool_call.function.name
                    arguments = json.loads(
                        tool_call.function.arguments
                    )

                    print(f"\n[Calling tool: {tool_name}]")

                    if tool_name not in TOOL_FUNCTIONS:
                        result = {
                            "success": False,
                            "message": "Unknown tool."
                        }

                    elif tool_name in {
                        "issue_refund",
                        "cancel_order",
                        "claim_warranty"
                    }:
                        print("\nCUSTOMER CONFIRMATION REQUIRED")
                        print("Action:", tool_name)

                        for key, value in arguments.items():
                            print(f"{key}: {value}")

                        confirmation = input(
                            "\nDo you explicitly confirm this action? (yes/no): "
                        ).strip().lower()

                        if confirmation == "yes":
                            result = run_tool(tool_name, arguments)
                        else:
                            result = {
                                "success": False,
                                "message": (
                                    "Action cancelled because customer "
                                    "confirmation was not received."
                                )
                            }

                    else:
                        result = run_tool(tool_name, arguments)

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(
                            result,
                            default=str
                        )
                    })

                response = client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    tools=TOOL_SCHEMAS,
                    tool_choice="auto",
                    temperature=0.2
                )

                assistant_message = response.choices[0].message
                messages.append(assistant_message)

            print("\nShopEase:", assistant_message.content or "")
            print()

        except Exception as error:
            print("\nError:", str(error))
            print("Please try again.\n")


if __name__ == "__main__":
    chat()
