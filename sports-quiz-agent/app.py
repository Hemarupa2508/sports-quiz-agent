"""
app.py
------
The front-end entry point. Run with:  streamlit run app.py

Coordinates the whole pipeline:
  - Warms up / populates the local ChromaDB knowledge base on startup.
  - Collects user input (sport + difficulty) via the sidebar.
  - Calls the RAG generator to produce a grounded quiz.
  - Renders each question as an interactive card with instant feedback.
"""

import streamlit as st
from src.generator import compile_quiz_data
from src.database import setup_and_populate_db

# ----------------------------------------------------------------------
# 1. Page configuration (must be first Streamlit command)
# ----------------------------------------------------------------------
st.set_page_config(page_title="Sports Quiz Agent", page_icon="🏆", layout="centered")

# ----------------------------------------------------------------------
# 2. Warm up and populate the vector DB with offline facts on startup.
#    @st.cache_resource ensures this only runs once per server session,
#    not on every single user interaction/rerun.
# ----------------------------------------------------------------------
@st.cache_resource
def prepare_knowledge_base():
    setup_and_populate_db()
    return True

prepare_knowledge_base()

st.title("🏆 AI-Powered Sports Quiz Generator")
st.write(
    "Challenge yourself with quizzes grounded in real facts — powered by RAG "
    "(ChromaDB local knowledge + live DuckDuckGo web search)."
)

# ----------------------------------------------------------------------
# 3. Sidebar inputs
# ----------------------------------------------------------------------
st.sidebar.header("Quiz Settings")
sport_choice = st.sidebar.selectbox(
    "Select Sport",
    ["Cricket", "Football", "Badminton", "Tennis", "Basketball"],
)
difficulty = st.sidebar.select_slider(
    "Select Difficulty", options=["Easy", "Medium", "Hard"]
)
num_questions = st.sidebar.slider("Number of Questions", min_value=3, max_value=6, value=4)

# ----------------------------------------------------------------------
# 4. Session state — keeps the quiz + user answers visible across reruns
# ----------------------------------------------------------------------
if "quiz_output" not in st.session_state:
    st.session_state.quiz_output = None
    st.session_state.quiz_context = None
    st.session_state.parsed_questions = None
    st.session_state.user_answers = {}

if st.sidebar.button("Generate Fresh Quiz", use_container_width=True):
    with st.spinner("Fetching historical facts & scouring the live web..."):
        try:
            quiz_text, context_used, parsed = compile_quiz_data(
                sport_choice, difficulty, num_questions
            )
            st.session_state.quiz_output = quiz_text
            st.session_state.quiz_context = context_used
            st.session_state.parsed_questions = parsed
            st.session_state.user_answers = {}
            if parsed:
                st.success("Quiz created successfully!")
            else:
                st.warning(
                    "Quiz generated, but formatting couldn't be fully parsed. "
                    "Showing raw output below instead."
                )
        except Exception as e:
            st.error(f"Failed to generate quiz: {e}")

# ----------------------------------------------------------------------
# 5. Display the generated quiz
# ----------------------------------------------------------------------
if st.session_state.parsed_questions:
    st.subheader(f"Current Quiz: {sport_choice} ({difficulty})")

    for i, q in enumerate(st.session_state.parsed_questions):
        st.markdown(f"**Q{i + 1}. {q['question']}**")

        choice_key = f"question_{i}"
        selected = st.radio(
            "Choose an answer:",
            options=list(q["options"].keys()),
            format_func=lambda k, opts=q["options"]: f"{k}) {opts[k]}",
            key=choice_key,
            index=None,
        )

        if selected is not None:
            st.session_state.user_answers[i] = selected
            if selected == q["correct"]:
                st.success(f"✅ Correct! Answer: {q['correct']}) {q['options'][q['correct']]}")
            else:
                st.error(
                    f"❌ Not quite. Correct answer: "
                    f"{q['correct']}) {q['options'][q['correct']]}"
                )
            with st.expander("Why? (Explanation)"):
                st.write(q["explanation"])

        st.divider()

    # Score summary
    answered = len(st.session_state.user_answers)
    correct_count = sum(
        1
        for i, ans in st.session_state.user_answers.items()
        if ans == st.session_state.parsed_questions[i]["correct"]
    )
    if answered > 0:
        st.info(f"Score: {correct_count} / {answered} answered correctly so far.")

    with st.expander("🔍 Inspect Ground Truth (RAG Context Used)"):
        st.code(st.session_state.quiz_context, language="markdown")

elif st.session_state.quiz_output:
    # Fallback: parsing failed, show raw LLM output instead of crashing.
    st.subheader(f"Current Quiz: {sport_choice} ({difficulty})")
    st.text_area(
        "Generated Quiz Output (raw)",
        value=st.session_state.quiz_output,
        height=350,
    )
    with st.expander("🔍 Inspect Ground Truth (RAG Context Used)"):
        st.code(st.session_state.quiz_context, language="markdown")

else:
    st.info("👈 Configure your quiz settings in the sidebar and click **Generate Fresh Quiz**.")
