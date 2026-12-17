
import os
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

if "agent_workflow" not in st.session_state:
    st.session_state.agent_workflow = agent.create_workflow()

workflow = st.session_state.agent_workflow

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

    if st.button(
        "Clear conversation",
        width="stretch"
    ):
        st.session_state.agent_workflow.reset()
        st.rerun()

# --------------------------------------------------
# DISPLAY CHAT HISTORY
# --------------------------------------------------

for message in workflow.messages:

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

pending = workflow.pending_action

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
            width="stretch"
        ):
            try:
                with st.spinner("Processing confirmed action..."):
                    workflow.approve_pending_action(True)
            except Exception as error:
                st.error(f"Action failed: {error}")

            st.rerun()

    with col2:
        if st.button(
            "Cancel action",
            width="stretch"
        ):
            try:
                workflow.approve_pending_action(False)
            except Exception as error:
                st.error(f"Could not cancel action: {error}")

            st.rerun()

# --------------------------------------------------
# CUSTOMER CHAT INPUT
# --------------------------------------------------

if not workflow.pending_action:

    user_input = st.chat_input(
        "How can ShopEase help you today?"
    )

    if user_input:

        workflow.add_user_message(user_input)

        try:
            with st.spinner("ShopEase is thinking..."):
                workflow.run()

        except Exception as error:
            workflow.messages.append({
                "role": "assistant",
                "content": f"Sorry, an error occurred: {error}"
            })

        st.rerun()
