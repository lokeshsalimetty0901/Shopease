# Sampling Playground

A Streamlit chatbot for experimenting with Groq sampling settings.

## Run

1. Add a valid Groq API key to `.env`:

   ```text
   GROQ_API_KEY=your-real-api-key
   ```

2. Start the app:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run src\classroom\app.py
   ```

## Controls

- Temperature: reshapes the next-token probability distribution.
- Top-p: limits sampling to the smallest token set with cumulative probability `p`.
- Persona: adds a system prompt that changes the assistant's style.