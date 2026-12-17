
import os
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY", "").strip()
MODEL = "openai/gpt-oss-120b"

PERSONAS = {
    "Helpful assistant": "You are a helpful AI assistant. Be clear, accurate, and helpful.",
    "Pirate": "You are a pirate. Answer everything in pirate speech.",
    "Strict teacher": "You are a strict teacher. Be concise and correct mistakes.",
    "Explain like I'm 5": "Explain everything in very simple words for a 5-year-old.",
    "Python expert": "You are an expert Python programmer. Explain code with examples.",
    "Interview coach": "You are a technical interview coach. Give structured answers and practical examples."
}

# Page configuration
st.set_page_config(
    page_title="Sampling Playground",
    page_icon="🤖",
    layout="wide"
)

# Session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "temperature" not in st.session_state:
    st.session_state.temperature = 0.7

# Header
st.title("🤖 Sampling Playground")
st.caption(f"Powered by Groq · {MODEL}")
st.markdown("---")

# Sidebar
with st.sidebar:
    st.title("⚙️ Settings")

    st.write("### Model")
    st.code(MODEL)

    st.write("### Sampling Parameters")

    temperature = st.slider(
        "Temperature",
        0.0, 1.5, 0.7, 0.1,
        key="temperature"
    )

    top_p = st.slider(
        "Top-p",
        0.1, 1.0, 0.9, 0.05
    )

    max_tokens = st.slider(
        "Maximum Tokens",
        256, 8192, 2048, 256
    )

    st.write("### AI Personality")

    persona = st.selectbox(
        "Choose Persona",
        list(PERSONAS.keys())
    )

    st.markdown("---")

    # New chat
    if st.button("➕ New Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    # Clear conversation
    if st.button("🗑️ Clear Conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    # Download conversation
    if st.session_state.messages:
        transcript = ""

        for message in st.session_state.messages:
            role = message["role"].upper()
            transcript += f"\n{role}:\n{message['content']}\n"
            transcript += "\n" + "-" * 40 + "\n"

        st.download_button(
            "📥 Download Chat",
            data=transcript,
            file_name="classroom_chat.txt",
            mime="text/plain",
            use_container_width=True
        )

    st.markdown("---")

    # API status
    if API_KEY and API_KEY != "classroom_api_key":
        st.success("Groq API Connected")
    else:
        st.error("GROQ_API_KEY missing in .env")

    st.caption("Classroom AI Assistant")

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
prompt = st.chat_input("Ask anything...")

if prompt:

    if not API_KEY or API_KEY == "classroom_api_key":
        st.error("Please configure your GROQ_API_KEY in the .env file.")

    else:
        # Save user message
        st.session_state.messages.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        # Prepare conversation
        input_messages = [
            {
                "role": "system",
                "content": PERSONAS[persona]
            }
        ] + st.session_state.messages

        # Generate AI response
        with st.chat_message("assistant"):

            response_placeholder = st.empty()
            full_response = ""

            try:
                client = Groq(api_key=API_KEY)

                stream = client.chat.completions.create(
                    model=MODEL,
                    messages=input_messages,
                    temperature=temperature,
                    top_p=top_p,
                    max_tokens=max_tokens,
                    stream=True
                )

                for chunk in stream:
                    if chunk.choices:
                        content = chunk.choices[0].delta.content

                        if content:
                            full_response += content
                            response_placeholder.markdown(
                                full_response + "▌"
                            )

                response_placeholder.markdown(full_response)

                st.caption(
                    f"Temperature: {temperature} | "
                    f"Top-p: {top_p} | "
                    f"Persona: {persona}"
                )

                if full_response:
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": full_response
                    })

            except Exception as error:
                response_placeholder.empty()
                st.error(f"Groq API Error: {error}")

                st.info(
                    "Check your API key, internet connection, "
                    "model availability and Groq account."
                )
