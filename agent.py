
import os
import json
from typing import Callable

from dotenv import load_dotenv
from groq import Groq

from tools import run_tool

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError(
        "GROQ_API_KEY is missing. Add it to your .env file."
    )

client = Groq(api_key=api_key)

MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

CONFIRMATION_REQUIRED = {
    "issue_refund",
    "cancel_order",
    "claim_warranty"
}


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


def normalize_tool_name(name):
    """Remove channel markers that some Groq models leak into tool names."""

    if "<|channel|>" in name:
        name = name.split("<|channel|>", 1)[0]

    return name.strip()


class AgentWorkflow:
    def __init__(
        self,
        groq_client=None,
        model=MODEL,
        system_prompt=SYSTEM_PROMPT
    ):
        self.client = groq_client or client
        self.model = model
        self.messages = [
            {"role": "system", "content": system_prompt}
        ]
        self.pending_action = None

    def reset(self):
        self.messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            }
        ]
        self.pending_action = None

    def add_user_message(self, content):
        self.messages.append({
            "role": "user",
            "content": content
        })

    def _request_assistant_response(self):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=self.messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.2
        )

        assistant_message = response.choices[0].message
        message_data = assistant_message.model_dump(exclude_none=True)
        self.messages.append(message_data)

        return message_data

    def _append_tool_result(self, call, result):
        self.messages.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": json.dumps(result, default=str)
        })

    def _process_tool_calls(
        self,
        tool_calls,
        start_index,
        tool_executor
    ):
        for index in range(start_index, len(tool_calls)):
            call = tool_calls[index]
            raw_name = call["function"]["name"]
            tool_name = normalize_tool_name(raw_name)
            arguments = json.loads(
                call["function"]["arguments"]
            )

            if tool_name in CONFIRMATION_REQUIRED:
                self.pending_action = {
                    "call": call,
                    "tool_calls": tool_calls,
                    "next_index": index + 1,
                    "tool_name": tool_name,
                    "arguments": arguments
                }
                return False

            result = tool_executor(tool_name, arguments)
            self._append_tool_result(call, result)

        return True

    def run(self, tool_executor: Callable = run_tool):
        while True:
            message_data = self._request_assistant_response()
            tool_calls = message_data.get("tool_calls", [])

            if not tool_calls:
                return message_data

            completed = self._process_tool_calls(
                tool_calls,
                start_index=0,
                tool_executor=tool_executor
            )

            if not completed:
                return None

    def approve_pending_action(
        self,
        approved,
        tool_executor: Callable = run_tool
    ):
        pending = self.pending_action

        if not pending:
            return

        call = pending["call"]

        if approved:
            result = tool_executor(
                pending["tool_name"],
                pending["arguments"]
            )
        else:
            result = {
                "success": False,
                "message": (
                    "Action cancelled because customer "
                    "confirmation was not received."
                )
            }

        self._append_tool_result(call, result)

        tool_calls = pending["tool_calls"]
        next_index = pending["next_index"]
        self.pending_action = None

        completed = self._process_tool_calls(
            tool_calls,
            start_index=next_index,
            tool_executor=tool_executor
        )

        if completed:
            self.run(tool_executor=tool_executor)


def create_workflow():
    return AgentWorkflow()


def chat():
    print("\n================================")
    print("       SHOP EASE AI SUPPORT")
    print("================================")
    print("Type 'exit' to stop.\n")

    workflow = create_workflow()

    while True:
        user_input = input("Customer: ").strip()

        if user_input.lower() == "exit":
            print("ShopEase: Thank you for contacting us!")
            break

        if not user_input:
            continue

        workflow.add_user_message(user_input)

        try:
            workflow.run()

            while workflow.pending_action:
                pending = workflow.pending_action
                print("\nCUSTOMER CONFIRMATION REQUIRED")
                print("Action:", pending["tool_name"])

                for key, value in pending["arguments"].items():
                    print(f"{key}: {value}")

                confirmation = input(
                    "\nDo you explicitly confirm this action? (yes/no): "
                ).strip().lower()

                workflow.approve_pending_action(
                    confirmation == "yes"
                )

            assistant_message = workflow.messages[-1]
            print("\nShopEase:", assistant_message.get("content") or "")
            print()

        except Exception as error:
            print("\nError:", str(error))
            print("Please try again.\n")


if __name__ == "__main__":
    chat()
