
import os
import json

import streamlit as st
from dotenv import load_dotenv

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="ShopEase AI Support",
    page_icon="🛍️",
    layout="centered"
)

# --------------------------------------------------
# LOAD API KEY
# --------------------------------------------------

load_dotenv()

try:
    secret_key = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    secret_key = ""

if secret_key:
    os.environ["GROQ_API_KEY"] = secret_key

if not os.getenv("GROQ_API_KEY"):
    st.error(
        "Groq API key is missing. Configure GROQ_API_KEY "
        "in your local .env file or Streamlit Cloud Secrets."
    )
    st.stop()

# Import only after the API key is available.
import agent

from db import init_db, query, query_one

# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

@st.cache_resource
def initialize_database():
    init_db()

    result = query_one(
        "SELECT COUNT(*) AS total FROM customers"
    )

    if not result or result["total"] == 0:
        from generate_data import generate_data
        generate_data()

    return True


try:
    initialize_database()
except Exception as error:
    st.error(f"Database initialization failed: {error}")
    st.stop()

# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "system",
            "content": agent.SYSTEM_PROMPT
        }
    ]

if "pending_action" not in st.session_state:
    st.session_state.pending_action = None

# --------------------------------------------------
# PAGE HEADER
# --------------------------------------------------

st.title("🛍️ ShopEase AI Support")
st.caption(
    "Your intelligent e-commerce customer support assistant"
)

with st.sidebar:
    st.header("ShopEase Dashboard")

    st.success("Database connected")

    customer_count = query_one(
        "SELECT COUNT(*) AS total FROM customers"
    )["total"]

    order_count = query_one(
        "SELECT COUNT(*) AS total FROM orders"
    )["total"]

    ticket_count = query_one(
        "SELECT COUNT(*) AS total FROM tickets"
    )["total"]

    st.metric("Customers", customer_count)
    st.metric("Orders", order_count)
    st.metric("Support Tickets", ticket_count)

    st.divider()

    st.subheader("Sample customer accounts")

    st.code("customer1@example.com")
    st.code("customer2@example.com")

    st.caption(
        "These are sample database accounts. "
        "Use an order ID and its registered email "
        "when testing order-related requests."
    )

    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "system",
                "content": agent.SYSTEM_PROMPT
            }
        ]
        st.session_state.pending_action = None
        st.rerun()

# --------------------------------------------------
# TOOL EXECUTION
# --------------------------------------------------

CONFIRMATION_REQUIRED = {
    "issue_refund",
    "cancel_order",
    "claim_warranty"
}


def execute_tool(tool_name, arguments):
    if tool_name not in agent.TOOL_FUNCTIONS:
        return {
            "success": False,
            "message": "Unknown tool."
        }

    try:
        return agent.run_tool(tool_name, arguments)
    except Exception as error:
        return {
            "success": False,
            "message": str(error)
        }


def process_tool_calls(tool_calls, start_index=0):

    for index in range(start_index, len(tool_calls)):

        call = tool_calls[index]

        tool_name = call["function"]["name"]

        arguments = json.loads(
            call["function"]["arguments"]
        )

        if tool_name in CONFIRMATION_REQUIRED:

            st.session_state.pending_action = {
                "call": call,
                "tool_calls": tool_calls,
                "next_index": index + 1,
                "tool_name": tool_name,
                "arguments": arguments
            }

            return False

        result = execute_tool(tool_name, arguments)

        st.session_state.messages.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": json.dumps(result, default=str)
        })

    return True


# --------------------------------------------------
# GROQ ASSISTANT RESPONSE
# --------------------------------------------------

def request_assistant_response():

    while True:

        response = agent.client.chat.completions.create(
            model=agent.MODEL,
            messages=st.session_state.messages,
            tools=agent.TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.2
        )

        assistant_message = response.choices[0].message

        message_data = assistant_message.model_dump(
            exclude_none=True
        )

        st.session_state.messages.append(message_data)

        tool_calls = message_data.get("tool_calls", [])

        if not tool_calls:
            return

        completed = process_tool_calls(tool_calls)

        if not completed:
            return


def approve_pending_action(approved):

    pending = st.session_state.pending_action

    if not pending:
        return

    call = pending["call"]

    if approved:
        result = execute_tool(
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

    st.session_state.messages.append({
        "role": "tool",
        "tool_call_id": call["id"],
        "content": json.dumps(result, default=str)
    })

    tool_calls = pending["tool_calls"]
    next_index = pending["next_index"]

    st.session_state.pending_action = None

    completed = process_tool_calls(
        tool_calls,
        next_index
    )

    if completed:
        request_assistant_response()


# --------------------------------------------------
# DISPLAY CHAT HISTORY
# --------------------------------------------------

for message in st.session_state.messages:

    if message["role"] not in ("user", "assistant"):
        continue

    content = message.get("content")

    if not content:
        continue

    with st.chat_message(message["role"]):
        st.markdown(content)

# --------------------------------------------------
# CUSTOMER CONFIRMATION
# --------------------------------------------------

pending = st.session_state.pending_action

if pending:

    st.warning(
        "Customer confirmation required before this "
        "action can be performed."
    )

    st.subheader(
        pending["tool_name"].replace("_", " ").title()
    )

    st.json(pending["arguments"])

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Confirm action",
            type="primary",
            use_container_width=True
        ):
            try:
                with st.spinner("Processing confirmed action..."):
                    approve_pending_action(True)
            except Exception as error:
                st.error(f"Action failed: {error}")

            st.rerun()

    with col2:
        if st.button(
            "Cancel action",
            use_container_width=True
        ):
            try:
                approve_pending_action(False)
            except Exception as error:
                st.error(f"Could not cancel action: {error}")

            st.rerun()

# --------------------------------------------------
# CUSTOMER CHAT INPUT
# --------------------------------------------------

if not st.session_state.pending_action:

    user_input = st.chat_input(
        "How can ShopEase help you today?"
    )

    if user_input:

        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        try:
            with st.spinner("ShopEase is thinking..."):
                request_assistant_response()

        except Exception as error:
            st.session_state.messages.append({
                "role": "assistant",
                "content": f"Sorry, an error occurred: {error}"
            })

        st.rerun()
