# ShopEase AI Support

A Streamlit customer-support app powered by Groq tool calling and a SQLite
database.

## Run locally

1. Install the project dependencies with uv:

   ```powershell
   uv sync
   ```

2. Add a valid Groq API key to `.env`:

   ```text
   GROQ_API_KEY=your-real-api-key
   ```

3. Start the app:

   ```powershell
   uv run streamlit run streamlit_app.py
   ```

The app uses the committed `shopease.db` database. If the database is missing,
it creates a local SQLite database and sample data.

## Deploy to Streamlit Cloud

1. Push this repository to GitHub.
2. Create a Streamlit Cloud app from the repository.
3. Select `streamlit_app.py` as the main file.
4. Add the following secret in Streamlit Cloud:

   ```toml
   GROQ_API_KEY = "your-real-api-key"
   ```

5. Deploy the app. The repository includes `shopease.db`, so the deployed app
   starts with the same customer, order, refund, and ticket data.

`GROQ_MODEL` is optional. It defaults to `openai/gpt-oss-20b`.