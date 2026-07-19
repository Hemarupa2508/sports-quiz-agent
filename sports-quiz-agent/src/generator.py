"""
generator.py
------------
The "brain" of the agent. Combines:
  1. Historical facts retrieved from ChromaDB (local knowledge base).
  2. Live news snippets retrieved from DuckDuckGo (current events).
into a single grounded context, then asks an LLM to write a quiz
using ONLY that context (to minimize hallucination).

Also includes a parser that converts the LLM's structured text output
into a list of Python dictionaries the Streamlit UI can render as
interactive question cards.
"""

import re
from openai import OpenAI
from openai import APIError, RateLimitError
from src.config import OPENAI_API_KEY, OPENAI_MODEL
from src.database import query_historic_facts
from src.search import get_live_news_context


def _build_fallback_quiz_text(sport: str, difficulty: str, num_questions: int, context: str) -> str:
    """Generates a simple quiz locally when no OpenAI key is available."""
    lines = [line.strip() for line in context.splitlines() if line.strip()]
    facts = []
    for line in lines:
        if line.startswith("===") or line.startswith("Web Source") or line.startswith("Snippet:"):
            continue
        if line.startswith("No ") or line == "No recent search engine updates available due to system connectivity.":
            continue
        facts.append(line)

    if not facts:
        facts = [f"{sport} facts are not available in the local knowledge base yet."]

    blocks = []
    for index, fact in enumerate(facts[:num_questions], start=1):
        question = f"Question: Which statement best matches the {sport} context for item {index}?"
        options = [
            f"A) {fact}",
            f"B) A fictional story about {sport}",
            f"C) A recipe unrelated to {sport}",
            f"D) A weather report for {sport}",
        ]
        explanation = f"Explanation: The provided context clearly discusses {sport} and mentions: {fact}"
        blocks.append("\n".join([question, *options, "Correct Answer: A", explanation]))

    return "\n---\n".join(blocks)


def build_unified_context(sport: str) -> str:
    """Gathers and merges the ChromaDB + web search context for a sport."""
    db_query = f"{sport} history cup championships rules records"
    db_matches = query_historic_facts(sport=sport, query_text=db_query, n_results=3)
    db_context = "\n".join(db_matches) if db_matches else "No offline historic data recorded."

    web_context = get_live_news_context(sport)

    return (
        f"=== HISTORICAL FACTS ===\n{db_context}\n\n"
        f"=== LIVE INTERNET NEWS ===\n{web_context}"
    )


def compile_quiz_data(sport: str, difficulty: str, num_questions: int = 4):
    """
    1. Gathers context from ChromaDB (historical facts).
    2. Gathers context from DuckDuckGo (live news).
    3. Blends them into a grounded system prompt.
    4. Sends the prompt to the LLM and returns both the raw quiz text
       and the parsed, structured question list for the UI.
    """
    unified_context = build_unified_context(sport)

    if not OPENAI_API_KEY:
        quiz_text = _build_fallback_quiz_text(sport, difficulty, num_questions, unified_context)
        parsed_questions = parse_quiz_text(quiz_text)
        return quiz_text, unified_context, parsed_questions

    client = OpenAI(api_key=OPENAI_API_KEY)

    system_instruction = (
        "You are an expert sports quiz creator. Your job is to write multiple-choice "
        "quizzes relying strictly on the provided Context. Avoid hallucinations. Do not "
        "use facts not found in the Context below. If facts are scarce, make do with "
        "what you have, but keep every detail completely accurate to the text context.\n\n"
        f"CONTEXT DETAILS:\n{unified_context}"
    )

    user_prompt = (
        f"Generate exactly {num_questions} unique multiple-choice questions for the "
        f"sport: {sport}.\n"
        f"Difficulty target: {difficulty}.\n\n"
        "Format each question EXACTLY as follows so my program can parse it:\n"
        "Question: [Question text here]\n"
        "A) [Option A]\n"
        "B) [Option B]\n"
        "C) [Option C]\n"
        "D) [Option D]\n"
        "Correct Answer: [Single Letter, e.g., A]\n"
        "Explanation: [Detailed background reasoning quoting from the context details]\n"
        "---"
    )

    try:
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
        )
    except (RateLimitError, APIError) as exc:
        quiz_text = _build_fallback_quiz_text(sport, difficulty, num_questions, unified_context)
        parsed_questions = parse_quiz_text(quiz_text)
        return quiz_text, unified_context, parsed_questions

    quiz_text = response.choices[0].message.content
    parsed_questions = parse_quiz_text(quiz_text)

    return quiz_text, unified_context, parsed_questions


def parse_quiz_text(quiz_text: str):
    """
    Parses the LLM's structured text output into a list of dicts:
    [
        {
            "question": str,
            "options": {"A": str, "B": str, "C": str, "D": str},
            "correct": "A" | "B" | "C" | "D",
            "explanation": str,
        },
        ...
    ]
    Designed to be tolerant of minor formatting drift (e.g. "A." vs "A)").
    """
    blocks = [b.strip() for b in quiz_text.split("---") if b.strip()]
    questions = []

    q_pattern = re.compile(r"Question:\s*(.+)", re.IGNORECASE)
    opt_pattern = re.compile(r"^\s*([A-D])[\.\)]\s*(.+)", re.IGNORECASE | re.MULTILINE)
    ans_pattern = re.compile(r"Correct Answer:\s*([A-D])", re.IGNORECASE)
    exp_pattern = re.compile(r"Explanation:\s*(.+)", re.IGNORECASE | re.DOTALL)

    for block in blocks:
        q_match = q_pattern.search(block)
        ans_match = ans_pattern.search(block)
        exp_match = exp_pattern.search(block)
        options = {m.group(1).upper(): m.group(2).strip() for m in opt_pattern.finditer(block)}

        if not (q_match and ans_match and options):
            # Skip malformed blocks rather than crashing the whole quiz.
            continue

        questions.append({
            "question": q_match.group(1).strip(),
            "options": options,
            "correct": ans_match.group(1).upper(),
            "explanation": exp_match.group(1).strip() if exp_match else "No explanation provided.",
        })

    return questions
