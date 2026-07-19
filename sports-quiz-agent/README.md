# 🏆 AI-Powered Sports Quiz Generation Agent

An interactive Streamlit web app that generates fact-grounded, multiple-choice
sports quizzes using a Retrieval-Augmented Generation (RAG) pipeline:

- **ChromaDB** — a local vector database storing offline historical sports facts.
- **DuckDuckGo Search** — live web search for recent news, results, and events.
- **OpenAI (or Gemini)** — an LLM that writes quiz questions using *only* the
  retrieved context, to minimize hallucination.

## How it works

```
User picks a sport + difficulty
        │
        ▼
 ChromaDB search (historical facts)   +   DuckDuckGo search (live news)
        │                                          │
        └───────────────── merged context ─────────┘
                          │
                          ▼
               LLM generates structured quiz
                          │
                          ▼
        Streamlit renders interactive question cards
```

## Project Structure

```
sports-quiz-agent/
├── .env                  # Your API key (create this yourself, see below)
├── .env.example           # Template showing what .env should contain
├── requirements.txt
├── README.md
├── data/
│   └── sports_facts.json  # Offline historic facts, loaded into ChromaDB
├── chroma_db/              # Auto-created by ChromaDB on first run
├── src/
│   ├── __init__.py
│   ├── config.py           # Loads API keys from .env
│   ├── database.py          # ChromaDB insert & query logic
│   ├── search.py             # DuckDuckGo live search logic
│   └── generator.py           # RAG orchestration + LLM prompt + parsing
└── app.py                       # Streamlit UI entry point
```

## Setup

1. **Create and activate a virtual environment** (Python 3.9–3.11 recommended):

   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. **Add your API key.** Copy `.env.example` to `.env` and paste in your real key:

   ```
   OPENAI_API_KEY=sk-proj-your-real-key-here
   ```

   Never commit your real `.env` file — it's already listed in `.gitignore`.

4. **Run the app:**

   ```bash
   streamlit run app.py
   ```

   Streamlit will open the app in your browser (usually `http://localhost:8501`).

## Usage

1. Pick a **sport** and **difficulty** from the sidebar.
2. Click **Generate Fresh Quiz**.
3. Answer each question — you'll get instant feedback (✅ / ❌) plus an
   explanation grounded in the retrieved context.
4. Expand **"Inspect Ground Truth"** to see exactly which facts (historical +
   live web) were fed to the LLM, for transparency/auditing.

## Troubleshooting

- **`sqlite3` errors from ChromaDB** (common on some Linux setups or Streamlit
  Cloud): run `pip install pysqlite3-binary`. `src/database.py` already
  includes the swap-in fix at the top of the file.
- **LLM output won't parse into cards**: the app falls back to showing the raw
  text output instead of crashing. For more reliability, consider switching
  to OpenAI's JSON mode (`response_format={"type": "json_object"}`).
- **No internet / DuckDuckGo search fails**: the app degrades gracefully and
  generates the quiz from historical facts alone, with a note in the context.

## Notes on Design Choices

- Facts in `data/sports_facts.json` are tagged by `sport`, so ChromaDB queries
  filter with `where={"sport": sport}` to only retrieve relevant facts.
- The LLM is explicitly instructed to avoid facts outside the given context,
  to reduce hallucination risk.
- Quiz text is parsed with a tolerant regex parser (`parse_quiz_text` in
  `generator.py`) so minor formatting drift from the LLM doesn't crash the UI.
