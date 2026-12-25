import json
import sqlite3
from datetime import datetime
from pathlib import Path
import html

import streamlit as st
import streamlit.components.v1 as components
from google import genai


st.set_page_config(page_title="AI Study Companion", page_icon="📚", layout="wide")
st.markdown(
    """
    <style>
    .stApp { background-color: #090d19; background-image:
        radial-gradient(ellipse at 8% 8%, rgba(14,165,233,.18), transparent 34%),
        radial-gradient(ellipse at 92% 14%, rgba(217,70,239,.16), transparent 30%),
        radial-gradient(ellipse at 78% 88%, rgba(16,185,129,.11), transparent 32%),
        linear-gradient(145deg, #0b1020 0%, #111629 48%, #0a1020 100%); background-attachment: fixed; }
    .block-container { max-width: 1160px; padding-top: 1.5rem; padding-bottom: 3rem; }
    h1, h2, h3 { letter-spacing: -0.025em; }
    div[data-testid="stMetric"] { background: #172237; border: 1px solid #293b56; padding: 16px; border-radius: 16px; }
    div[data-testid="stTabs"] button { font-weight: 650; }
    div.stButton > button[kind="primary"] { border-radius: 12px; padding: 0.65rem 1.2rem; font-weight: 700; }
    div.stButton > button { border-radius: 11px; transition: transform .15s ease, border-color .15s ease; }
    div.stButton > button:hover { transform: translateY(-1px); border-color: #8b9fbd; }
    div[data-testid="stTextInput"] input, div[data-testid="stTextArea"] textarea, div[data-testid="stSelectbox"] div[role="combobox"] { border-radius: 12px; }
    div[data-testid="stFileUploader"] section { border: 1px dashed #60748f; border-radius: 16px; background: rgba(26, 39, 60, .6); }
    div[data-testid="stTabs"] [data-baseweb="tab-list"] { gap: 8px; border-bottom: 1px solid #293b56; }
    div[data-testid="stTabs"] [data-baseweb="tab"] { border-radius: 10px 10px 0 0; padding: 10px 14px; }
    .hero { position: relative; overflow: hidden; padding: 35px 36px 30px; margin: 0 0 22px; border: 1px solid rgba(186,200,255,.2); border-radius: 26px;
        background: linear-gradient(115deg, rgba(14,165,233,.19), rgba(99,102,241,.20) 48%, rgba(217,70,239,.15));
        box-shadow: 0 22px 65px rgba(5,10,25,.35), inset 0 1px rgba(255,255,255,.08); }
    .hero:after { content: '✦'; position: absolute; right: 6%; top: 4%; color: rgba(255,255,255,.16); font-size: 9rem; transform: rotate(12deg); }
    .hero-kicker { color: #a5f3fc; text-transform: uppercase; letter-spacing: .16em; font-size: .78rem; font-weight: 750; }
    .hero-title { color: #f8fafc; font-size: clamp(2rem, 5vw, 3.1rem); font-weight: 850; letter-spacing: -.05em; margin: 8px 0; text-shadow: 0 4px 28px rgba(129,140,248,.22); }
    .hero-copy { color: #dbeafe; font-size: 1.05rem; margin: 0; max-width: 700px; }
    .hero-pills { display: flex; flex-wrap: wrap; gap: 9px; margin-top: 20px; }
    .hero-pill { color: #e0e7ff; background: rgba(15,23,42,.38); border: 1px solid rgba(199,210,254,.2); border-radius: 999px; padding: 7px 12px; font-size: .83rem; }
    .section-label { color: #a5b4fc; font-size: .8rem; font-weight: 750; text-transform: uppercase; letter-spacing: .1em; }
    .study-card { min-height: 245px; display: flex; flex-direction: column; justify-content: center; align-items: center;
        text-align: center; padding: 28px; border-radius: 22px; color: #f8fafc;
        background: linear-gradient(135deg, #2563eb, #7c3aed 58%, #db2777);
        box-shadow: 0 18px 44px rgba(37, 99, 235, .22); }
    .study-card .eyebrow { font-size: .85rem; text-transform: uppercase; letter-spacing: .12em; opacity: .78; }
    .study-card .card-text { font-size: clamp(1.3rem, 3vw, 2rem); font-weight: 700; margin-top: 18px; }
    .study-card .hint { font-size: .95rem; margin-top: 20px; opacity: .82; }
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="hero"><div class="hero-kicker">Your personal learning space</div>'
    '<div class="hero-title">📚 AI Study Companion</div>'
    '<p class="hero-copy">Turn topics and class notes into clear explanations, interactive flashcards, and quizzes.</p>'
    '<div class="hero-pills"><span class="hero-pill">✨ AI powered learning</span>'
    '<span class="hero-pill">🃏 Click to flip cards</span><span class="hero-pill">📈 Progress that stays saved</span></div></div>',
    unsafe_allow_html=True,
)

try:
    api_key = st.secrets.get("GEMINI_API_KEY", "")
except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
    api_key = ""
if not api_key:
    st.error("Gemini key not found. Add GEMINI_API_KEY to .streamlit/secrets.toml, then restart the app.")
    st.stop()

topic = st.text_input("What topic are you studying? (optional if you upload notes)", placeholder="For example: photosynthesis")
level = st.selectbox("Choose your level", ["Beginner", "Intermediate", "Advanced"])
uploaded_notes = st.file_uploader("Optional: upload your notes (PDF or TXT)", type=["pdf", "txt"])


def get_uploaded_text(uploaded_file) -> str:
    if uploaded_file is None:
        return ""
    if uploaded_file.name.lower().endswith(".txt"):
        return uploaded_file.getvalue().decode("utf-8", errors="replace")[:40000]
    try:
        from pypdf import PdfReader

        reader = PdfReader(uploaded_file)
        return "\n".join(page.extract_text() or "" for page in reader.pages)[:40000]
    except ImportError:
        st.error("PDF reading needs pypdf. Install it with: python -m pip install pypdf")
    except Exception as exc:
        st.error(f"Could not read this PDF: {exc}")
    return ""

if "study_material" not in st.session_state:
    st.session_state.study_material = None
if "material_key" not in st.session_state:
    st.session_state.material_key = None

DB_PATH = Path(__file__).with_name("study_progress.db")


def init_progress_db() -> None:
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                level TEXT NOT NULL,
                correct INTEGER NOT NULL,
                total INTEGER NOT NULL,
                score INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def save_attempt(topic_text: str, student_level: str, correct: int, total: int) -> int:
    score = round(100 * correct / total)
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            "INSERT INTO quiz_attempts (topic, level, correct, total, score, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (topic_text, student_level, correct, total, score, datetime.now().astimezone().isoformat(timespec="seconds")),
        )
    return score


def read_attempts() -> list[tuple]:
    with sqlite3.connect(DB_PATH) as connection:
        return connection.execute(
            "SELECT topic, level, correct, total, score, created_at FROM quiz_attempts ORDER BY id DESC"
        ).fetchall()


def clear_attempts() -> None:
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("DELETE FROM quiz_attempts")


init_progress_db()


def generate_material(topic_text: str, student_level: str, source_text: str = "") -> dict:
    client = genai.Client(api_key=api_key)
    source_instruction = (
        f"Use the uploaded notes as the main source. Base the study material on them and do not add unsupported claims. Uploaded notes:\n{source_text}"
        if source_text
        else "Use accurate general knowledge about the topic."
    )
    prompt = f"""Create study material for a {student_level.lower()} student about: {topic_text}.
{source_instruction}
Return only valid JSON with this exact shape:
{{
  "notes": "Detailed Markdown study notes with a clear overview, definitions, step-by-step explanations of key concepts, examples, common mistakes or misconceptions, and a recap.",
  "flashcards": [{{"question": "...", "answer": "..."}}],
  "quiz": [{{"question": "...", "options": ["...", "...", "...", "..."], "answer": "exactly one option", "explanation": "..."}}]
}}
Make 5 flashcards and 5 multiple-choice questions. Ensure the answer exactly matches one option. Make the notes detailed and organized with useful headings and enough explanation to teach the topic. Keep facts accurate and explanations suitable for the chosen level. When uploaded notes are provided, explain their ideas clearly and include relevant details from them."""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    return json.loads(response.text)


file_notes = get_uploaded_text(uploaded_notes)
notes_text = file_notes
if topic.strip() or notes_text:
    topic_label = topic.strip() or "Uploaded notes"
    notes_signature = hash(notes_text)
    key = (topic_label.casefold(), level, notes_signature)
    if st.session_state.material_key != key:
        st.session_state.study_material = None
    if st.button("✨ Generate study material", type="primary"):
        with st.spinner("Gemini is preparing your study material..."):
            try:
                st.session_state.study_material = generate_material(topic_label, level, notes_text)
                st.session_state.material_key = key
            except Exception as exc:
                st.error(f"Could not generate material. Check your internet connection and Gemini API key, then try again. Details: {exc}")

    material = st.session_state.study_material if st.session_state.material_key == key else None
    if material:
        st.header(f"Study: {topic_label.title()}")
        notes_tab, cards_tab, quiz_tab, progress_tab, chat_tab = st.tabs(
            ["📝 Notes", "🃏 Flashcards", "✅ Quiz", "📈 Progress", "💬 Ask Gemini"]
        )
        with notes_tab:
            st.markdown(material["notes"])
        with cards_tab:
            cards = material["flashcards"]
            if "card_index" not in st.session_state:
                st.session_state.card_index = 0
            if "card_flipped" not in st.session_state:
                st.session_state.card_flipped = False
            index = st.session_state.card_index % len(cards)
            question_text = html.escape(str(cards[index]["question"]))
            answer_text = html.escape(str(cards[index]["answer"]))
            components.html(
                f"""<!doctype html><html><head><style>
                * {{ box-sizing: border-box; }} body {{ margin: 0; font-family: Arial, sans-serif; background: transparent; }}
                .scene {{ height: 265px; perspective: 1000px; cursor: pointer; }}
                .card {{ height: 100%; position: relative; transform-style: preserve-3d; transition: transform .55s ease; }}
                .scene.flipped .card {{ transform: rotateY(180deg); }}
                .face {{ position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; align-items: center;
                    text-align: center; padding: 30px; border-radius: 22px; color: #f8fafc; backface-visibility: hidden;
                    background: linear-gradient(135deg, #2563eb, #7c3aed 58%, #db2777); box-shadow: 0 18px 44px rgba(37,99,235,.22); }}
                .back {{ transform: rotateY(180deg); background: linear-gradient(135deg, #047857, #0f766e 55%, #2563eb); }}
                .eyebrow {{ font-size: 13px; text-transform: uppercase; letter-spacing: .12em; opacity: .8; }}
                .text {{ font-size: clamp(21px, 3vw, 30px); line-height: 1.3; font-weight: 700; margin-top: 18px; }}
                .hint {{ font-size: 14px; margin-top: 20px; opacity: .82; }}
                </style></head><body><div class="scene" onclick="this.classList.toggle('flipped')" title="Click to flip">
                <div class="card"><div class="face"><div class="eyebrow">Question · Card {index + 1} of {len(cards)}</div>
                <div class="text">{question_text}</div><div class="hint">Click anywhere on this card to reveal the answer</div></div>
                <div class="face back"><div class="eyebrow">Answer · Card {index + 1} of {len(cards)}</div>
                <div class="text">{answer_text}</div><div class="hint">Click anywhere on this card to see the question</div></div></div></div></body></html>""",
                height=280,
                scrolling=False,
            )
            left, middle, right = st.columns([1, 1, 1])
            with left:
                if st.button("← Previous", use_container_width=True, disabled=len(cards) < 2):
                    st.session_state.card_index = (index - 1) % len(cards)
                    st.session_state.card_flipped = False
                    st.rerun()
            with middle:
                st.caption("Click the card to flip it")
            with right:
                if st.button("Next →", use_container_width=True, disabled=len(cards) < 2):
                    st.session_state.card_index = (index + 1) % len(cards)
                    st.session_state.card_flipped = False
                    st.rerun()
        with quiz_tab:
            selected_answers = []
            for i, question in enumerate(material["quiz"]):
                selected = st.radio(question["question"], question["options"], key=f"{key}-{i}")
                selected_answers.append(selected)
            if st.button("Check my score"):
                correct = sum(a == q["answer"] for a, q in zip(selected_answers, material["quiz"]))
                score = save_attempt(topic_label.title(), level, correct, len(material["quiz"]))
                st.success(f"You got {correct} out of {len(material['quiz'])} correct ({score}%).")
                for i, question in enumerate(material["quiz"]):
                    if selected_answers[i] == question["answer"]:
                        st.write(f"✅ {i + 1}. {question['explanation']}")
                    else:
                        st.write(f"❌ {i + 1}. Answer: **{question['answer']}**. {question['explanation']}")
        with progress_tab:
            st.subheader("Quiz history")
            attempts = read_attempts()
            if attempts:
                if "confirm_clear_history" not in st.session_state:
                    st.session_state.confirm_clear_history = False
                if st.button("🗑️ Clear quiz history"):
                    st.session_state.confirm_clear_history = True
                if st.session_state.confirm_clear_history:
                    st.warning("This will permanently remove all saved quiz attempts from this computer.")
                    confirm_col, cancel_col = st.columns(2)
                    with confirm_col:
                        if st.button("Yes, clear all history", type="primary"):
                            clear_attempts()
                            st.session_state.confirm_clear_history = False
                            st.success("Quiz history cleared.")
                            st.rerun()
                    with cancel_col:
                        if st.button("Cancel"):
                            st.session_state.confirm_clear_history = False
                            st.rerun()
            if attempts:
                topic_names = sorted({row[0] for row in attempts})
                topic_averages = {}
                columns = st.columns(min(3, len(topic_names)))
                for index, studied_topic in enumerate(topic_names):
                    topic_rows = [row for row in attempts if row[0] == studied_topic]
                    average = round(sum(row[4] for row in topic_rows) / len(topic_rows))
                    topic_averages[studied_topic] = average
                    columns[index % len(columns)].metric(studied_topic, f"{average}% avg", f"{len(topic_rows)} attempt(s)")
                needs_review = sorted(
                    ((name, average) for name, average in topic_averages.items() if average < 70),
                    key=lambda item: item[1],
                )
                if needs_review:
                    review_topics = ", ".join(f"**{name}** ({score}% average)" for name, score in needs_review)
                    st.warning(f"Review suggestion: revisit {review_topics}. Try reading the notes and flashcards, then take another quiz.")
                else:
                    st.success("Nice progress! All your topic averages are 70% or higher. Keep practising to maintain them.")
                st.caption("Recent attempts")
                st.dataframe(
                    [
                        {"Topic": row[0], "Level": row[1], "Score": f"{row[4]}%", "Result": f"{row[2]}/{row[3]}", "Date": row[5].replace("T", " ")}
                        for row in attempts[:10]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.write("Complete a quiz to save your first score here. Your history is stored on this computer.")
        with chat_tab:
            st.write("Ask a follow-up question about this topic or your uploaded notes.")
            if "chat_history" not in st.session_state:
                st.session_state.chat_history = []
            for item in st.session_state.chat_history:
                with st.chat_message(item["role"]):
                    st.markdown(item["text"])
            user_question = st.chat_input("What would you like explained?")
            if user_question:
                st.session_state.chat_history.append({"role": "user", "text": user_question})
                with st.chat_message("user"):
                    st.markdown(user_question)
                with st.chat_message("assistant"):
                    try:
                        client = genai.Client(api_key=api_key)
                        history = "\n".join(f"{m['role']}: {m['text']}" for m in st.session_state.chat_history[-8:])
                        study_context = notes_text or material["notes"]
                        reply = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=f"You are a helpful tutor for a {level.lower()} student studying {topic_label}. Answer using the study source below. If the source does not contain enough information, say so clearly and then offer a careful general explanation.\n\nSTUDY SOURCE:\n{study_context[:30000]}\n\nCONVERSATION:\n{history}",
                        ).text
                        st.markdown(reply)
                        st.session_state.chat_history.append({"role": "assistant", "text": reply})
                    except Exception as exc:
                        st.error(f"Gemini could not answer. Check your connection and API key. Details: {exc}")
else:
    st.caption("Enter a topic or upload your notes, then generate your study material.")
