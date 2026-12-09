from datetime import date, datetime, timedelta
import html
import io
import collections
import random
import re
import sqlite3
import subprocess
import sys
import json
import uuid
import hashlib
import secrets
from pathlib import Path
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from agrobridge import render_agrobridge
from merycle_studio import render_merycle_studio
import streamlit as st
import extra_streamlit_components as stx

import streamlit as st

# LifeBridgeAI — local-first educational app.
# AI integrations are intentionally disabled; no API key is read or transmitted.

APP_DIR = Path(__file__).resolve().parent

SUPPORTED_LANGUAGES = {
    "English": "English",
    "Hindi": "\u0939\u093f\u0928\u094d\u0926\u0940",
    "Punjabi": "\u0a2a\u0a70\u0a1c\u0a3e\u0a2c\u0a40",
    "Persian": "\u0641\u0627\u0631\u0633\u06cc",
    "Russian": "\u0420\u0443\u0441\u0441\u043a\u0438\u0439",
    "Arabic": "\u0627\u0644\u0639\u0631\u0628\u064a\u0629",
    "French": "Fran\u00e7ais",
    "Spanish": "Espa\u00f1ol",
    "German": "Deutsch",
    "Chinese": "\u4e2d\u6587",
    "Japanese": "\u65e5\u672c\u8a9e",
    "Urdu": "\u0627\u0631\u062f\u0648",
}

# Secure Gemini configuration
load_dotenv(APP_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

if not GEMINI_API_KEY:
    try:
        GEMINI_API_KEY = str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        GEMINI_API_KEY = ""
GEMINI_MODEL = "gemini-3.5-flash-lite"

gemini_client = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY
    else None
)

DATA_DIR = APP_DIR / "lifebridge_data"
DATA_DIR = APP_DIR / "lifebridge_data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "lifebridge.db"

st.set_page_config(
    page_title="LifeBridge AI",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------- GEMINI AI ENGINE ----------------------------

def gemini_generate(prompt, temperature=0.3, image_bytes=None, mime_type='image/jpeg', max_output_tokens=6000):
    """Generate text securely through the server-side Gemini client."""
    if gemini_client is None:
        raise RuntimeError("Gemini API key not found. Check your .env file.")

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt if image_bytes is None else [prompt, types.Part.from_bytes(data=image_bytes, mime_type=mime_type)],
        config={
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        },
    )

    result = (response.text or "").strip()
    if not result:
        raise RuntimeError("Gemini returned an empty response. Please try again.")

    return result


def ai_make_note_pack(topic, chapter, style):
    """Create structured revision notes grounded in supplied study material."""
    prompt = f"""
You are LifeBridgeAI, a careful school learning assistant.

Create {style} revision notes for:
Topic: {topic}

Use ONLY the supplied material as the factual source.
Do not invent facts, definitions, formulas, examples or measurements.
If information is missing, clearly mention that the student should
check their textbook or ask their teacher.

Use clear headings, bullet points, important definitions,
formulas where supplied, and active-recall questions.

Study material:
{chapter[:40000]}
"""
    return gemini_generate(prompt), detect_subject(topic)


def ai_topic_questions(topic, limit=10):
    """Generate topic-based MCQs with answer keys."""
    prompt = f"""
You are a school examination question setter.

Create exactly {limit} multiple-choice questions about:
{topic}

Suitable for Class 10 students.
Use accurate, syllabus-appropriate information.
Each question must have four distinct options and one correct answer.
Avoid ambiguous questions and repeated questions.

Return ONLY valid JSON in this format:
[
  {{
    "question": "Question text",
    "options": ["A", "B", "C", "D"],
    "answer": "Correct option text",
    "explanation": "Short explanation"
  }}
]
"""
    return parse_gemini_questions(prompt, limit)


def ai_passage_questions(passage, limit=10):
    """Generate questions using only the supplied passage."""
    prompt = f"""
You are a careful school examination question setter.

Create exactly {limit} MCQs from the supplied study material.
Questions and answers must be supported by the passage.
Do not introduce outside facts.
Each question must have four distinct options and one correct answer.

Return ONLY valid JSON:
[
  {{
    "question": "Question text",
    "options": ["A", "B", "C", "D"],
    "answer": "Correct option text",
    "explanation": "Explanation supported by the passage"
  }}
]

Study material:
{passage[:40000]}
"""
    return parse_gemini_questions(prompt, limit)


def parse_gemini_questions(prompt, limit):
    """Validate AI-generated questions before showing them to students."""
    raw = gemini_generate(prompt, temperature=0.2)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
        data = json.loads(cleaned)

    if not isinstance(data, list):
        raise ValueError("Gemini returned an invalid question format.")

    questions = []
    for item in data:
        if not isinstance(item, dict):
            continue

        question = item.get("question")
        options = item.get("options")
        answer = item.get("answer")
        explanation = item.get("explanation", "")

        if not isinstance(question, str) or not question.strip():
            continue
        if not isinstance(options, list) or len(options) != 4:
            continue
        if not all(isinstance(option, str) and option.strip() for option in options):
            continue
        if len({option.strip().casefold() for option in options}) != 4:
            continue
        if not isinstance(answer, str) or answer.strip() not in options:
            continue

        questions.append({
            "question": question.strip(),
            "options": options,
            "answer": answer.strip(),
            "explanation": explanation if isinstance(explanation, str) else "",
        })

        if len(questions) >= limit:
            break

    if len(questions) < 3:
        raise ValueError("Gemini did not produce enough valid questions. Please try again.")

    return questions

def generate_quiz_questions(source, limit=10, from_topic=False):
    try:
        if from_topic:
            questions = ai_topic_questions(source, limit)
        else:
            questions = ai_passage_questions(source, limit)
        st.success("Questions generated with Gemini.")
        return questions
    except Exception as ai_error:
        st.warning(f"Gemini unavailable; using offline quiz generation instead: {ai_error}")
        if from_topic:
            return topic_questions(source, limit)
        return passage_questions(source, limit)


# ---------------------------- DATABASE ----------------------------

def db():
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@st.cache_resource(show_spinner=False)
def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            grade TEXT NOT NULL DEFAULT 'Class 10',
            school TEXT DEFAULT '',
            language TEXT NOT NULL DEFAULT 'English',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            title TEXT NOT NULL,
            subject TEXT DEFAULT 'General',
            due_date TEXT DEFAULT '',
            completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            title TEXT NOT NULL,
            subject TEXT DEFAULT 'General',
            body TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            attempted_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS study_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            subject TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            studied_on TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS agro_assessments (
            assessment_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT 'Plant Assessment',
            crop TEXT DEFAULT '',
            symptoms_json TEXT NOT NULL DEFAULT '[]',
            details TEXT DEFAULT '',
            report TEXT NOT NULL,
            image_data BLOB,
            image_mime TEXT DEFAULT 'image/jpeg',
            chat_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS merycle_conversations (
            conversation_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            title TEXT NOT NULL,
            messages_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS accounts (
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            student_id TEXT NOT NULL UNIQUE,
            password_salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
                ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS login_sessions (
            token_hash TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
                ON DELETE CASCADE
        );
        """)
        con.commit()


def query_all(sql, params=()):
    with db() as con:
        return con.execute(sql, params).fetchall()


def execute(sql, params=()):
    with db() as con:
        cur = con.execute(sql, params)
        con.commit()
        return cur.lastrowid


init_db()

cookie_manager = stx.CookieManager(key="lb_cookie_manager")

# Allow the browser cookie component to complete its initial read
# before deciding whether the visitor needs to log in.
if "_lb_cookie_bootstrap" not in st.session_state:
    st.session_state["_lb_cookie_bootstrap"] = True
    st.stop()


def issue_login_session(student_id):
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    created = datetime.now()
    expires = created + timedelta(days=30)

    execute(
        "INSERT INTO login_sessions(token_hash,student_id,created_at,expires_at) VALUES(?,?,?,?)",
        (token_hash, student_id, created.isoformat(), expires.isoformat()),
    )

    cookie_manager.set(
        "lb_session",
        token,
        expires_at=expires,
        same_site="lax",
    )
    st.session_state.student_id = student_id
    st.session_state["_lb_session_token"] = token


def restore_login_session():
    if st.session_state.get("student_id"):
        return

    token = cookie_manager.get("lb_session")
    if not token or not isinstance(token, str):
        return

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    rows = query_all(
        "SELECT student_id,expires_at FROM login_sessions WHERE token_hash=?",
        (token_hash,),
    )

    if rows:
        try:
            expires = datetime.fromisoformat(rows[0]["expires_at"])
            if expires > datetime.now():
                st.session_state.student_id = rows[0]["student_id"]
                st.session_state["_lb_session_token"] = token
                return
        except (TypeError, ValueError):
            pass

        execute("DELETE FROM login_sessions WHERE token_hash=?", (token_hash,))

    cookie_manager.delete("lb_session")


# ---------------------------- STYLE ----------------------------

st.markdown("""
<style>
/* PERFORMANCE_SAFETY_PATCH_V1 */
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;500;600;700&family=Noto+Sans+Arabic:wght@400;500;600;700&family=Noto+Sans+Devanagari:wght@400;500;600;700&family=Noto+Sans+Gurmukhi:wght@400;500;600;700&family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root{--sage:#718C78;--sage-dark:#506B57;--paper:#FAFBF9;--ink:#26332B;--muted:#748078;--line:#E5EAE5}
[data-testid="stAppDeployButton"]{display:none !important;}
.stApp{background:var(--paper);color:var(--ink);font-family:'Noto Sans Gurmukhi','Noto Sans Arabic','Noto Sans Devanagari','Noto Sans','DM Sans',sans-serif}
.block-container{max-width:1180px;padding-top:1.7rem;padding-bottom:3rem}
h1,h2,h3{font-family:'Noto Sans Gurmukhi','Noto Sans Arabic','Noto Sans Devanagari','Noto Sans',Manrope,sans-serif!important;color:var(--ink)!important;letter-spacing:-.5px}
[data-testid="stSidebar"]{background:#F7F9F7;border-right:1px solid var(--line)}\n[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border:1px solid var(--line);border-radius:15px;padding:10px;margin:8px 0}\n
[data-testid="stSidebar"] *{color:var(--ink)}
.stButton>button,.stFormSubmitButton>button{border-radius:10px;border:1px solid var(--sage);background:var(--sage);color:white;font-weight:650;min-height:2.55rem}
.stButton>button:hover,.stFormSubmitButton>button:hover{background:var(--sage-dark);border-color:var(--sage-dark);color:white}
/* Sidebar navigation: quiet GPT-inspired list with a soft active state. */
[data-testid="stSidebar"] [data-testid="stButton"]>button{
  width:100%;min-height:2.45rem;justify-content:flex-start;text-align:left;
  padding:.45rem .75rem;border:1px solid transparent;border-radius:10px;
  background:transparent;color:#4D5B51;font-weight:500;box-shadow:none;
}
[data-testid="stSidebar"] [data-testid="stButton"]>button:hover{
  background:#EDF2ED;border-color:#EDF2ED;color:#26332B;
}
[data-testid="stSidebar"] [data-testid="stButton"]>button[kind="primary"]{
  background:#E7EEE7;border-color:#E7EEE7;color:#26332B;font-weight:650;
}
[data-testid="stSidebar"] [data-testid="stButton"]>button[kind="primary"]:hover{
  background:#E1EAE1;border-color:#E1EAE1;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{
  margin-bottom:.35rem;
}
.stFormSubmitButton>button{border-radius:10px;border:1px solid var(--sage);background:var(--sage);color:white;font-weight:650;min-height:2.55rem}
.stFormSubmitButton>button:hover{background:var(--sage-dark);border-color:var(--sage-dark);color:white}
.stTextInput input,.stTextArea textarea,.stSelectbox div[data-baseweb="select"],.stNumberInput input{border-radius:10px!important;border-color:#DCE4DC!important}
.lb-card{background:white;border:1px solid var(--line);border-radius:15px;padding:18px 20px;margin:8px 0}
.lb-muted{color:var(--muted);font-size:.9rem}
.lb-kicker{font-size:.75rem;letter-spacing:1.5px;text-transform:uppercase;color:var(--sage-dark);font-weight:700}
.lb-hero{background:#EEF3EE;border:1px solid #E0E8E0;border-radius:20px;padding:26px 28px;margin:8px 0 22px}
.lb-hero h1{font-size:clamp(2rem,4vw,3.1rem);margin:.35rem 0}
.lb-stat{background:white;border:1px solid var(--line);border-radius:13px;padding:15px}
.lb-stat small{color:var(--muted)}
.lb-stat strong{display:block;font-size:1.65rem;color:var(--ink);margin-top:4px}
hr{border-color:var(--line)}
footer{visibility:hidden}
</style>
""", unsafe_allow_html=True)

# ---------------------------- SESSION / HELPERS ----------------------------

def esc(value):
    return html.escape(str(value or ""))


def now_text():
    return datetime.now().isoformat(timespec="seconds")


def current_student():
    sid = st.session_state.get("student_id")
    if not sid:
        return None
    rows = query_all("SELECT * FROM students WHERE student_id=?", (sid,))
    return rows[0] if rows else None


def create_student(name, grade, school, language):
    sid = "LB-" + uuid.uuid4().hex[:8].upper()
    execute(
        "INSERT INTO students(student_id,name,grade,school,language,created_at) VALUES(?,?,?,?,?,?)",
        (sid, name.strip(), grade, school.strip(), language, now_text()),
    )
    issue_login_session(sid)
    set_page("Dashboard")


def ensure_page():
    allowed = {
        "Dashboard", "Learning Studio", "AgroBridge",
        "Merycle Chatbot", "MeryCle Studio", "My Profile", "Lesson Organizer",
        "Note Maker", "Quiz Center", "Learning Games",
        "Calculator", "Translator", "Progress Detector", "Leaderboard"
    }
    requested = st.query_params.get("page", "Dashboard")
    if requested not in allowed:
        requested = "Dashboard"
    if "page" not in st.session_state:
        st.session_state.page = requested
    elif st.session_state.page not in allowed:
        st.session_state.page = "Dashboard"


def set_page(target):
    allowed = {
        "Dashboard", "Learning Studio", "AgroBridge",
        "Merycle Chatbot", "MeryCle Studio", "My Profile", "Lesson Organizer",
        "Note Maker", "Quiz Center", "Learning Games",
        "Calculator", "Translator", "Progress Detector", "Leaderboard"
    }
    if target not in allowed:
        target = "Dashboard"
    st.session_state.page = target
    st.query_params["page"] = target



def password_digest(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        310000,
    ).hex()


def create_account(name, grade, school, language, username, password):
    sid = "LB-" + uuid.uuid4().hex[:8].upper()
    salt = secrets.token_hex(16)
    password_hash = password_digest(password, salt)

    with db() as con:
        con.execute(
            """INSERT INTO students
            (student_id,name,grade,school,language,created_at)
            VALUES(?,?,?,?,?,?)""",
            (sid, name.strip(), grade, school.strip(),
             language, now_text()),
        )
        con.execute(
            """INSERT INTO accounts
            (username,student_id,password_salt,password_hash,created_at)
            VALUES(?,?,?,?,?)""",
            (username.strip(), sid, salt, password_hash, now_text()),
        )
        con.commit()

    issue_login_session(sid)
    set_page("Dashboard")


def login_account(username, password):
    rows = query_all(
        """SELECT student_id,password_salt,password_hash
        FROM accounts WHERE username=? COLLATE NOCASE""",
        (username.strip(),),
    )

    if not rows:
        return False

    account = rows[0]
    attempted_hash = password_digest(password, account["password_salt"])

    if not secrets.compare_digest(
        attempted_hash, account["password_hash"]
    ):
        return False

    issue_login_session(account["student_id"])
    set_page("Dashboard")
    return True


restore_login_session()
ensure_page()
student = current_student()

SIDEBAR_TRANSLATIONS = {
    "Hindi": {
        "Dashboard": "\u0921\u0948\u0936\u092c\u094b\u0930\u094d\u0921",
        "Learning Studio": "\u0932\u0930\u094d\u0928\u093f\u0902\u0917 \u0938\u094d\u091f\u0942\u0921\u093f\u092f\u094b",
        "Merycle Chatbot": "\u092e\u0947\u0930\u093f\u0915\u0932 \u091a\u0948\u091f\u092c\u0949\u091f",
        "MeryCle Studio": "\u092e\u0947\u0930\u093f\u0915\u0932 \u0938\u094d\u091f\u0942\u0921\u093f\u092f\u094b",
        "My Profile": "\u092e\u0947\u0930\u0940 \u092a\u094d\u0930\u094b\u092b\u093e\u0907\u0932",
        "Your learning space": "\u0906\u092a\u0915\u093e \u0938\u0940\u0916\u0928\u0947 \u0915\u093e \u0938\u094d\u0925\u093e\u0928",
        "Log out": "\u0932\u0949\u0917 \u0906\u0909\u091f",
        "Create a learner profile to save your work.": "\u0905\u092a\u0928\u093e \u0915\u093e\u092e \u0938\u0939\u0947\u091c\u0928\u0947 \u0915\u0947 \u0932\u093f\u090f \u0932\u0930\u094d\u0928\u0930 \u092a\u094d\u0930\u094b\u092b\u093e\u0907\u0932 \u092c\u0928\u093e\u090f\u0902\u0964",
    },
    "Punjabi": {'Dashboard': 'ਡੈਸ਼ਬੋਰਡ', 'Learning Studio': 'ਸਿੱਖਣ ਸਟੂਡੀਓ', 'Merycle Chatbot': 'ਮੇਰੀਕਲ ਚੈਟਬੋਟ', 'MeryCle Studio': 'ਮੇਰੀਕਲ ਸਟੂਡੀਓ', 'My Profile': 'ਮੇਰੀ ਪ੍ਰੋਫ਼ਾਈਲ', 'Your learning space': 'ਤੁਹਾਡੀ ਸਿੱਖਣ ਦੀ ਥਾਂ', 'Log out': 'ਲਾਗ ਆਉਟ', 'Create a learner profile to save your work.': 'ਆਪਣਾ ਕੰਮ ਸੰਭਾਲਣ ਲਈ ਸਿੱਖਿਆਰਥੀ ਪ੍ਰੋਫ਼ਾਈਲ ਬਣਾਓ'},
    "Russian": {
        "Dashboard": "\u041f\u0430\u043d\u0435\u043b\u044c",
        "Learning Studio": "\u041e\u0431\u0443\u0447\u0430\u044e\u0449\u0430\u044f \u0441\u0442\u0443\u0434\u0438\u044f",
        "Merycle Chatbot": "\u0427\u0430\u0442-\u0431\u043e\u0442 Merycle",
        "MeryCle Studio": "\u0421\u0442\u0443\u0434\u0438\u044f MeryCle",
        "My Profile": "\u041c\u043e\u0439 \u043f\u0440\u043e\u0444\u0438\u043b\u044c",
        "Your learning space": "\u0412\u0430\u0448\u0435 \u043f\u0440\u043e\u0441\u0442\u0440\u0430\u043d\u0441\u0442\u0432\u043e \u0434\u043b\u044f \u0443\u0447\u0451\u0431\u044b",
        "Log out": "\u0412\u044b\u0439\u0442\u0438",
        "Create a learner profile to save your work.": "\u0421\u043e\u0437\u0434\u0430\u0439\u0442\u0435 \u043f\u0440\u043e\u0444\u0438\u043b\u044c, \u0447\u0442\u043e\u0431\u044b \u0441\u043e\u0445\u0440\u0430\u043d\u044f\u0442\u044c \u0441\u0432\u043e\u044e \u0440\u0430\u0431\u043e\u0442\u0443.",
    },
    "French": {
        "Dashboard": "Tableau de bord",
        "Learning Studio": "Espace d'apprentissage",
        "Merycle Chatbot": "Chatbot Merycle",
        "MeryCle Studio": "Studio MeryCle",
        "My Profile": "Mon profil",
        "Your learning space": "Votre espace d'apprentissage",
        "Log out": "Se d?connecter",
        "Create a learner profile to save your work.": "Cr?ez un profil pour enregistrer votre travail.",
    },
    "Spanish": {
        "Dashboard": "Panel",
        "Learning Studio": "Estudio de aprendizaje",
        "Merycle Chatbot": "Chatbot Merycle",
        "MeryCle Studio": "Estudio MeryCle",
        "My Profile": "Mi perfil",
        "Your learning space": "Tu espacio de aprendizaje",
        "Log out": "Cerrar sesi?n",
        "Create a learner profile to save your work.": "Crea un perfil para guardar tu trabajo.",
    },
    "German": {
        "Dashboard": "?bersicht",
        "Learning Studio": "Lernstudio",
        "Merycle Chatbot": "Merycle-Chatbot",
        "MeryCle Studio": "MeryCle-Studio",
        "My Profile": "Mein Profil",
        "Your learning space": "Dein Lernbereich",
        "Log out": "Abmelden",
        "Create a learner profile to save your work.": "Erstelle ein Lernprofil, um deine Arbeit zu speichern.",
    },
    "Chinese": {
        "Dashboard": "\u4eea\u8868\u677f",
        "Learning Studio": "\u5b66\u4e60\u5de5\u4f5c\u5ba4",
        "Merycle Chatbot": "Merycle \u804a\u5929\u673a\u5668\u4eba",
        "MeryCle Studio": "MeryCle \u5de5\u4f5c\u5ba4",
        "My Profile": "\u6211\u7684\u4e2a\u4eba\u8d44\u6599",
        "Your learning space": "\u4f60\u7684\u5b66\u4e60\u7a7a\u95f4",
        "Log out": "\u9000\u51fa\u767b\u5f55",
        "Create a learner profile to save your work.": "\u521b\u5efa\u5b66\u4e60\u8005\u6863\u6848\u4ee5\u4fdd\u5b58\u4f60\u7684\u5b66\u4e60\u5185\u5bb9\u3002",
    },
    "Japanese": {
        "Dashboard": "\u30c0\u30c3\u30b7\u30e5\u30dc\u30fc\u30c9",
        "Learning Studio": "\u5b66\u7fd2\u30b9\u30bf\u30b8\u30aa",
        "Merycle Chatbot": "Merycle \u30c1\u30e3\u30c3\u30c8\u30dc\u30c3\u30c8",
        "MeryCle Studio": "MeryCle \u30b9\u30bf\u30b8\u30aa",
        "My Profile": "\u30de\u30a4\u30d7\u30ed\u30d5\u30a3\u30fc\u30eb",
        "Your learning space": "\u3042\u306a\u305f\u306e\u5b66\u7fd2\u30b9\u30da\u30fc\u30b9",
        "Log out": "\u30ed\u30b0\u30a2\u30a6\u30c8",
        "Create a learner profile to save your work.": "\u5b66\u7fd2\u5185\u5bb9\u3092\u4fdd\u5b58\u3059\u308b\u306b\u306f\u5b66\u7fd2\u8005\u30d7\u30ed\u30d5\u30a3\u30fc\u30eb\u3092\u4f5c\u6210\u3057\u3066\u304f\u3060\u3055\u3044\u3002",
    },
    "Arabic": {
        "Dashboard": "\u0644\u0648\u062d\u0629 \u0627\u0644\u062a\u062d\u0643\u0645",
        "Learning Studio": "\u0627\u0633\u062a\u0648\u062f\u064a\u0648 \u0627\u0644\u062a\u0639\u0644\u0645",
        "Merycle Chatbot": "\u062f\u0631\u062f\u0634\u0629 Merycle",
        "MeryCle Studio": "\u0627\u0633\u062a\u0648\u062f\u064a\u0648 MeryCle",
        "My Profile": "\u0645\u0644\u0641\u064a \u0627\u0644\u0634\u062e\u0635\u064a",
        "Your learning space": "\u0645\u0633\u0627\u062d\u062a\u0643 \u0644\u0644\u062a\u0639\u0644\u0645",
        "Log out": "\u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062e\u0631\u0648\u062c",
        "Create a learner profile to save your work.": "\u0623\u0646\u0634\u0626 \u0645\u0644\u0641\u064b\u0627 \u0634\u062e\u0635\u064a\u064b\u0627 \u0644\u062d\u0641\u0638 \u0639\u0645\u0644\u0643.",
    },
    "Persian": {
        "Dashboard": "\u067e\u06cc\u0634\u062e\u0648\u0627\u0646",
        "Learning Studio": "\u0627\u0633\u062a\u0648\u062f\u06cc\u0648 \u06cc\u0627\u062f\u06af\u06cc\u0631\u06cc",
        "Merycle Chatbot": "\u0686\u062a\u200c\u0628\u0627\u062a Merycle",
        "MeryCle Studio": "\u0627\u0633\u062a\u0648\u062f\u06cc\u0648 MeryCle",
        "My Profile": "\u067e\u0631\u0648\u0641\u0627\u06cc\u0644 \u0645\u0646",
        "Your learning space": "\u0641\u0636\u0627\u06cc \u06cc\u0627\u062f\u06af\u06cc\u0631\u06cc \u0634\u0645\u0627",
        "Log out": "\u062e\u0631\u0648\u062c",
        "Create a learner profile to save your work.": "\u0628\u0631\u0627\u06cc \u0630\u062e\u06cc\u0631\u0647 \u06a9\u0627\u0631\u0647\u0627\u06cc\u062a\u0627\u0646 \u067e\u0631\u0648\u0641\u0627\u06cc\u0644 \u0627\u06cc\u062c\u0627\u062f \u06a9\u0646\u06cc\u062f.",
    },
    "Urdu": {
        "Dashboard": "\u0688\u06cc\u0634 \u0628\u0648\u0631\u0688",
        "Learning Studio": "\u0633\u06cc\u06a9\u06be\u0646\u06d2 \u06a9\u0627 \u0633\u0679\u0648\u0688\u06cc\u0648",
        "Merycle Chatbot": "Merycle \u0686\u06cc\u0679 \u0628\u0627\u0679",
        "MeryCle Studio": "MeryCle \u0633\u0679\u0648\u0688\u06cc\u0648",
        "My Profile": "\u0645\u06cc\u0631\u06cc \u067e\u0631\u0648\u0641\u0627\u0626\u0644",
        "Your learning space": "\u0622\u067e \u06a9\u0627 \u0633\u06cc\u06a9\u06be\u0646\u06d2 \u06a9\u0627 \u0645\u0642\u0627\u0645",
        "Log out": "\u0644\u0627\u06af \u0622\u0624\u0679",
        "Create a learner profile to save your work.": "\u0627\u067e\u0646\u0627 \u06a9\u0627\u0645 \u0645\u062d\u0641\u0648\u0638 \u06a9\u0631\u0646\u06d2 \u06a9\u06d2 \u0644\u06cc\u06d2 \u0644\u0631\u0646\u0631 \u067e\u0631\u0648\u0641\u0627\u0626\u0644 \u0628\u0646\u0627\u0626\u06cc\u06ba\u06d4",
    },
}


DASHBOARD_TRANSLATIONS = {
    "Hindi": {
        "Explore your world": "\u0905\u092a\u0928\u0940 \u0926\u0941\u0928\u093f\u092f\u093e \u0915\u094b \u091c\u093e\u0928\u0947\u0902",
        "Two meaningful domains. One place to move forward.": "\u0926\u094b \u092e\u0939\u0924\u094d\u0935\u092a\u0942\u0930\u094d\u0923 \u0915\u094d\u0937\u0947\u0924\u094d\u0930\u0964 \u0906\u0917\u0947 \u092c\u0922\u093c\u0928\u0947 \u0915\u093e \u090f\u0915 \u092e\u0902\u091a\u0964",
        "Your learning overview": "\u0906\u092a\u0915\u0940 \u092a\u0922\u093c\u093e\u0908 \u0915\u093e \u0935\u093f\u0935\u0930\u0923",
        "A snapshot of your learning activity and progress.": "\u0906\u092a\u0915\u0940 \u092a\u0922\u093c\u093e\u0908 \u0914\u0930 \u092a\u094d\u0930\u0917\u0924\u093f \u0915\u0940 \u091d\u0932\u0915\u0964",
        "Today's focus": "\u0906\u091c \u0915\u093e \u0932\u0915\u094d\u0937\u094d\u092f",
        "Small steps, consistent progress.": "\u091b\u094b\u091f\u0947 \u0915\u0926\u092e, \u0928\u093f\u0930\u0902\u0924\u0930 \u092a\u094d\u0930\u0917\u0924\u093f\u0964",
        "Add a study task": "\u092a\u0922\u093c\u093e\u0908 \u0915\u093e \u0915\u093e\u092e \u091c\u094b\u0921\u093c\u0947\u0902",
        "Add task": "\u0915\u093e\u092e \u091c\u094b\u0921\u093c\u0947\u0902",
        "Task added.": "\u0915\u093e\u092e \u091c\u094b\u0921\u093c \u0926\u093f\u092f\u093e \u0917\u092f\u093e\u0964",
        "Enter a task title.": "\u0915\u093e\u092e \u0915\u093e \u0928\u093e\u092e \u0932\u093f\u0916\u0947\u0902\u0964",
        "No tasks yet. Add your first study task above.": "\u0905\u092d\u0940 \u0915\u094b\u0908 \u0915\u093e\u092e \u0928\u0939\u0940\u0902\u0964 \u090a\u092a\u0930 \u0905\u092a\u0928\u093e \u092a\u0939\u0932\u093e \u092a\u0922\u093c\u093e\u0908 \u0915\u093e \u0915\u093e\u092e \u091c\u094b\u0921\u093c\u0947\u0902\u0964",
        "Continue learning": "\u092a\u0922\u093c\u093e\u0908 \u091c\u093e\u0930\u0940 \u0930\u0916\u0947\u0902",
        "Organise a lesson": "\u092a\u093e\u0920 \u0935\u094d\u092f\u0935\u0938\u094d\u0925\u093f\u0924 \u0915\u0930\u0947\u0902",
        "Make revision notes": "\u0926\u094b\u0939\u0930\u093e\u0928\u0947 \u0915\u0947 \u0928\u094b\u091f\u094d\u0938 \u092c\u0928\u093e\u090f\u0902",
        "Start a quiz": "\u0915\u094d\u0935\u093f\u091c\u093c \u0936\u0941\u0930\u0942 \u0915\u0930\u0947\u0902",
        "Agriculture at a glance": "\u0915\u0943\u0937\u093f \u0915\u0940 \u090f\u0915 \u091d\u0932\u0915",
        "Explore the tools available in your AgroBridge workspace.": "\u0905\u092a\u0928\u0947 AgroBridge \u0915\u093e\u0930\u094d\u092f\u0915\u094d\u0937\u0947\u0924\u094d\u0930 \u092e\u0947\u0902 \u0909\u092a\u0932\u092c\u094d\u0927 \u0914\u091c\u093c\u093e\u0930\u094b\u0902 \u0915\u094b \u091c\u093e\u0928\u0947\u0902\u0964",
        "Open AgroBridge workspace": "AgroBridge \u0915\u093e\u0930\u094d\u092f\u0915\u094d\u0937\u0947\u0924\u094d\u0930 \u0916\u094b\u0932\u0947\u0902",

        "Enter Learning Studio": "\u0932\u0930\u094d\u0928\u093f\u0902\u0917 \u0938\u094d\u091f\u0942\u0921\u093f\u092f\u094b \u092e\u0947\u0902 \u091c\u093e\u090f\u0902",
        "Enter AgroBridge": "AgroBridge \u092e\u0947\u0902 \u091c\u093e\u090f\u0902",
        "Student name": "\u091b\u093e\u0924\u094d\u0930 \u0915\u093e \u0928\u093e\u092e",
        "Class / grade": "\u0915\u0915\u094d\u0937\u093e / \u0936\u094d\u0930\u0947\u0923\u0940",
        "School (optional)": "\u0938\u094d\u0915\u0942\u0932 (\u0935\u0948\u0915\u0932\u094d\u092a\u093f\u0915)",
        "Preferred language": "\u092a\u0938\u0902\u0926\u0940\u0926\u093e \u092d\u093e\u0937\u093e",
        "Create my profile": "\u092e\u0947\u0930\u0940 \u092a\u094d\u0930\u094b\u092b\u093e\u0907\u0932 \u092c\u0928\u093e\u090f\u0902",
        "Please enter your name.": "\u0915\u0943\u092a\u092f\u093e \u0905\u092a\u0928\u093e \u0928\u093e\u092e \u0926\u0930\u094d\u091c \u0915\u0930\u0947\u0902\u0964",
        "Subject": "\u0935\u093f\u0937\u092f",
        "e.g. Revise chemical reactions": "\u0909\u0926\u093e\u0939\u0930\u0923: \u0930\u093e\u0938\u093e\u092f\u0928\u093f\u0915 \u0905\u092d\u093f\u0915\u094d\u0930\u093f\u092f\u093e\u090f\u0901 \u0926\u094b\u0939\u0930\u093e\u090f\u0902",
        "Done: ": "\u092a\u0942\u0930\u093e: ",
        "Pending: ": "\u092c\u093e\u0915\u0940: ",
        "Done": "\u092a\u0942\u0930\u093e",
        "TASKS COMPLETED": "\u092a\u0942\u0930\u0947 \u0915\u093f\u090f \u0917\u090f \u0915\u093e\u0930\u094d\u092f",
        "SAVED NOTES": "\u0938\u0939\u0947\u091c\u0947 \u0917\u090f \u0928\u094b\u091f\u094d\u0938",
        "QUIZ ATTEMPTS": "\u0915\u094d\u0935\u093f\u091c\u093c \u092a\u094d\u0930\u092f\u093e\u0938",
        "QUIZ ACCURACY": "\u0915\u094d\u0935\u093f\u091c\u093c \u0938\u091f\u0940\u0915\u0924\u093e",
        "Leaf Disease Analysis": "\u092a\u0924\u094d\u0924\u094b\u0902 \u0915\u0947 \u0930\u094b\u0917 \u0915\u093e \u0935\u093f\u0936\u094d\u0932\u0947\u0937\u0923",
        "Crop Health Reports": "\u092b\u0938\u0932 \u0938\u094d\u0935\u093e\u0938\u094d\u0925\u094d\u092f \u0930\u093f\u092a\u094b\u0930\u094d\u091f",
        "Crop Monitoring": "\u092b\u0938\u0932 \u0915\u0940 \u0928\u093f\u0917\u0930\u093e\u0928\u0940",
        "Treatment Guidance": "\u0909\u092a\u091a\u093e\u0930 \u0938\u0902\u092c\u0902\u0927\u0940 \u092e\u093e\u0930\u094d\u0917\u0926\u0930\u094d\u0936\u0928",
        "Report history and monitoring history are not yet stored permanently.": "\u0930\u093f\u092a\u094b\u0930\u094d\u091f \u0914\u0930 \u0928\u093f\u0917\u0930\u093e\u0928\u0940 \u0915\u093e \u0907\u0924\u093f\u0939\u093e\u0938 \u0905\u092d\u0940 \u0938\u094d\u0925\u093e\u092f\u0940 \u0930\u0942\u092a \u0938\u0947 \u0938\u0939\u0947\u091c\u093e \u0928\u0939\u0940\u0902 \u091c\u093e\u0924\u093e\u0964",

    },
}

PAGE_TRANSLATIONS = {
    "Hindi": {
        "Everything you need to explore ideas, build understanding": "\u0935\u093f\u091a\u093e\u0930\u094b\u0902 \u0915\u094b \u091c\u093e\u0928\u0928\u0947 \u0914\u0930 \u0938\u092e\u091d \u0935\u093f\u0915\u0938\u093f\u0924 \u0915\u0930\u0928\u0947 \u0915\u0947 \u0932\u093f\u090f",
        "and make every study session count": "\u0914\u0930 \u0939\u0930 \u092a\u0922\u093c\u093e\u0908 \u0915\u0947 \u0938\u092e\u092f \u0915\u093e \u0938\u0939\u0940 \u0909\u092a\u092f\u094b\u0917 \u0915\u0930\u0947\u0902",
        "all in one place.": "\u0938\u092c \u0915\u0941\u091b \u090f\u0915 \u0939\u0940 \u091c\u0917\u0939 \u092a\u0930\u0964",
        "Choose a space and pick up where your curiosity takes you.": "\u0905\u092a\u0928\u0940 \u092a\u0938\u0902\u0926 \u0915\u093e \u0938\u094d\u0925\u093e\u0928 \u091a\u0941\u0928\u0947\u0902 \u0914\u0930 \u0905\u092a\u0928\u0940 \u091c\u093f\u091c\u094d\u091e\u093e\u0938\u093e \u0915\u0947 \u0938\u093e\u0925 \u0938\u0940\u0916\u0924\u0947 \u0930\u0939\u0947\u0902\u0964",
        "Note Maker": "\u0928\u094b\u091f\u094d\u0938 \u092c\u0928\u093e\u090f\u0901",
        "Calculator": "\u0915\u0948\u0932\u094d\u0915\u0941\u0932\u0947\u091f\u0930",
        "Translator": "\u0905\u0928\u0941\u0935\u093e\u0926\u0915",
        "Progress": "\u092a\u094d\u0930\u0917\u0924\u093f",
        "Leaderboard": "\u0932\u0940\u0921\u0930\u092c\u094b\u0930\u094d\u0921",
        "Open": "\u0916\u094b\u0932\u0947\u0902",
        "Your personal learning space": "\u0906\u092a\u0915\u093e \u0905\u092a\u0928\u093e \u0938\u0940\u0916\u0928\u0947 \u0915\u093e \u0938\u094d\u0925\u093e\u0928",
        "Learn with clarity.": "\u0938\u092e\u091d\u0926\u093e\u0930\u0940 \u0938\u0947 \u0938\u0940\u0916\u0947\u0902\u0964",
        "Grow with confidence.": "\u0906\u0924\u094d\u092e\u0935\u093f\u0936\u094d\u0935\u093e\u0938 \u0915\u0947 \u0938\u093e\u0925 \u0906\u0917\u0947 \u092c\u0922\u093c\u0947\u0902\u0964",
        "The learning workspace": "\u0938\u0940\u0916\u0928\u0947 \u0915\u093e \u0915\u093e\u0930\u094d\u092f\u0915\u094d\u0937\u0947\u0924\u094d\u0930",
        "Explore your tools": "\u0905\u092a\u0928\u0947 \u0914\u091c\u093c\u093e\u0930\u094b\u0902 \u0915\u094b \u091c\u093e\u0928\u0947\u0902",
        "Lessons": "\u092a\u093e\u0920",
        "Explore topics with guided lessons.": "\u092e\u093e\u0930\u094d\u0917\u0926\u0930\u094d\u0936\u093f\u0924 \u092a\u093e\u0920\u094b\u0902 \u0938\u0947 \u0935\u093f\u0937\u092f\u094b\u0902 \u0915\u094b \u0938\u092e\u091d\u0947\u0902\u0964",
        "Create and organize revision notes.": "\u0926\u094b\u0939\u0930\u093e\u0928\u0947 \u0915\u0947 \u0928\u094b\u091f\u094d\u0938 \u092c\u0928\u093e\u090f\u0902 \u0914\u0930 \u0935\u094d\u092f\u0935\u0938\u094d\u0925\u093f\u0924 \u0930\u0916\u0947\u0902\u0964",
        "Quiz Center": "\u0915\u094d\u0935\u093f\u091c\u093c \u0915\u0947\u0902\u0926\u094d\u0930",
        "Practise questions and test your understanding.": "\u092a\u094d\u0930\u0936\u094d\u0928\u094b\u0902 \u0915\u093e \u0905\u092d\u094d\u092f\u093e\u0938 \u0915\u0930\u0947\u0902 \u0914\u0930 \u0905\u092a\u0928\u0940 \u0938\u092e\u091d \u091c\u093e\u0901\u091a\u0947\u0902\u0964",
        "Work through everyday calculations.": "\u0930\u094b\u091c\u092e\u0930\u094d\u0930\u093e \u0915\u0940 \u0917\u0923\u0928\u093e\u090f\u0901 \u0939\u0932 \u0915\u0930\u0947\u0902\u0964",
        "Translate text between languages.": "\u0905\u0932\u0917-\u0905\u0932\u0917 \u092d\u093e\u0937\u093e\u0913\u0902 \u092e\u0947\u0902 \u0932\u093f\u0916\u093e \u0939\u0941\u0906 \u092a\u093e\u0920 \u0905\u0928\u0941\u0935\u093e\u0926 \u0915\u0930\u0947\u0902\u0964",
        "Learning Games": "\u0938\u0940\u0916\u0928\u0947 \u0915\u0947 \u0916\u0947\u0932",
        "Learn through interactive games.": "\u0907\u0902\u091f\u0930\u0948\u0915\u094d\u091f\u093f\u0935 \u0916\u0947\u0932\u094b\u0902 \u0915\u0947 \u091c\u093c\u0930\u093f\u090f \u0938\u0940\u0916\u0947\u0902\u0964",
        "Review your learning progress.": "\u0905\u092a\u0928\u0940 \u0938\u0940\u0916\u0928\u0947 \u0915\u0940 \u092a\u094d\u0930\u0917\u0924\u093f \u0926\u0947\u0916\u0947\u0902\u0964",
        "My Profile": "\u092e\u0947\u0930\u0940 \u092a\u094d\u0930\u094b\u092b\u093c\u093e\u0907\u0932",
        "Student name": "\u091b\u093e\u0924\u094d\u0930 \u0915\u093e \u0928\u093e\u092e",
        "Student ID": "\u091b\u093e\u0924\u094d\u0930 \u0906\u0908\u0921\u0940",
        "Class / grade": "\u0915\u0915\u094d\u0937\u093e",
        "School (optional)": "\u0938\u094d\u0915\u0942\u0932 (\u0935\u0948\u0915\u0932\u094d\u092a\u093f\u0915)",
        "Preferred language": "\u092a\u0938\u0902\u0926\u0940\u0926\u093e \u092d\u093e\u0937\u093e",
        "Create profile": "\u092a\u094d\u0930\u094b\u092b\u093c\u093e\u0907\u0932 \u092c\u0928\u093e\u090f\u0901",
        "Enter your name.": "\u0905\u092a\u0928\u093e \u0928\u093e\u092e \u0926\u0930\u094d\u091c \u0915\u0930\u0947\u0902\u0964",
        "Class": "\u0915\u0915\u094d\u0937\u093e",
        "School": "\u0938\u094d\u0915\u0942\u0932",
        "Not provided": "\u0928\u0939\u0940\u0902 \u0926\u093f\u092f\u093e \u0917\u092f\u093e",
        "Profile created": "\u092a\u094d\u0930\u094b\u092b\u093c\u093e\u0907\u0932 \u092c\u0928\u093e\u092f\u093e \u0917\u092f\u093e",
        "Your information is stored locally in lifebridge_data/lifebridge.db on this computer.": "\u0906\u092a\u0915\u0940 \u091c\u093e\u0928\u0915\u093e\u0930\u0940 \u0907\u0938 \u0915\u0902\u092a\u094d\u092f\u0942\u091f\u0930 \u092a\u0930 lifebridge_data/lifebridge.db \u092e\u0947\u0902 \u0938\u094d\u0925\u093e\u0928\u0940\u092f \u0930\u0942\u092a \u0938\u0947 \u0938\u0941\u0930\u0915\u094d\u0937\u093f\u0924 \u0939\u0948\u0964",
        "Update name": "\u0928\u093e\u092e \u092c\u0926\u0932\u0947\u0902",
        "Update class": "\u0915\u0915\u094d\u0937\u093e \u092c\u0926\u0932\u0947\u0902",
        "Update school": "\u0938\u094d\u0915\u0942\u0932 \u092c\u0926\u0932\u0947\u0902",
        "Update language": "\u092d\u093e\u0937\u093e \u092c\u0926\u0932\u0947\u0902",
        "Save profile": "\u092a\u094d\u0930\u094b\u092b\u093c\u093e\u0907\u0932 \u0938\u0939\u0947\u091c\u0947\u0902",
        "Profile updated.": "\u092a\u094d\u0930\u094b\u092b\u093c\u093e\u0907\u0932 \u0905\u092a\u0921\u0947\u091f \u0939\u094b \u0917\u092f\u093e\u0964",
        "Name cannot be empty.": "\u0928\u093e\u092e \u0916\u093e\u0932\u0940 \u0928\u0939\u0940\u0902 \u0939\u094b \u0938\u0915\u0924\u093e\u0964",
        "View learning rankings.": "\u0938\u0940\u0916\u0928\u0947 \u0915\u0940 \u0930\u0948\u0902\u0915\u093f\u0902\u0917 \u0926\u0947\u0916\u0947\u0902\u0964",
    }
}

PAGE_TRANSLATIONS["Russian"] = {'Everything you need to explore ideas, build understanding': 'Всё необходимое, чтобы исследовать идеи и расширять понимание', 'and make every study session count': 'и проводить каждое учебное занятие с пользой', 'all in one place.': 'всё в одном месте.', 'Choose a space and pick up where your curiosity takes you.': 'Выберите раздел и следуйте за своим любопытством.', 'Note Maker': 'Создание заметок', 'Calculator': 'Калькулятор', 'Translator': 'Переводчик', 'Progress': 'Прогресс', 'Leaderboard': 'Таблица лидеров', 'Open': 'Открыть', 'Your personal learning space': 'Ваше личное пространство для обучения', 'Learn with clarity.': 'Учитесь с пониманием.', 'Grow with confidence.': 'Развивайтесь уверенно.', 'The learning workspace': 'Учебное пространство', 'Explore your tools': 'Изучите инструменты', 'Lessons': 'Уроки', 'Explore topics with guided lessons.': 'Изучайте темы с помощью пошаговых уроков.', 'Create and organize revision notes.': 'Создавайте и упорядочивайте конспекты для повторения.', 'Quiz Center': 'Центр викторин', 'Practise questions and test your understanding.': 'Решайте задания и проверяйте свои знания.', 'Work through everyday calculations.': 'Выполняйте повседневные вычисления.', 'Translate text between languages.': 'Переводите текст между языками.', 'Learning Games': 'Обучающие игры', 'Learn through interactive games.': 'Учитесь с помощью интерактивных игр.', 'Review your learning progress.': 'Следите за своим учебным прогрессом.', 'My Profile': 'Мой профиль', 'Student name': 'Имя ученика', 'Student ID': 'ID ученика', 'Class / grade': 'Класс', 'School (optional)': 'Школа (необязательно)', 'Preferred language': 'Предпочитаемый язык', 'Create profile': 'Создать профиль', 'Enter your name.': 'Введите своё имя.', 'Class': 'Класс', 'School': 'Школа', 'Not provided': 'Не указано', 'Profile created': 'Профиль создан', 'Your information is stored locally in lifebridge_data/lifebridge.db on this computer.': 'Ваша информация хранится локально на этом компьютере в файле lifebridge_data/lifebridge.db.', 'Update name': 'Изменить имя', 'Update class': 'Изменить класс', 'Update school': 'Изменить школу', 'Update language': 'Изменить язык', 'Save profile': 'Сохранить профиль', 'Profile updated.': 'Профиль обновлён.', 'Name cannot be empty.': 'Имя не может быть пустым.', 'View learning rankings.': 'Посмотрите учебный рейтинг.'}




# Reuse existing Punjabi sidebar labels across shared page translations.
_punjabi_shared = SIDEBAR_TRANSLATIONS.get("Punjabi", {})
DASHBOARD_TRANSLATIONS.setdefault("Punjabi", {}).update(_punjabi_shared)
PAGE_TRANSLATIONS.setdefault("Punjabi", {}).update(_punjabi_shared)



# DASHBOARD_PUNJABI_EXTRA
DASHBOARD_TRANSLATIONS.setdefault('Punjabi', {}).update({'Explore your world': 'ਆਪਣੀ ਦੁਨੀਆ ਦੀ ਖੋਜ ਕਰੋ', 'Two meaningful domains. One place to move forward.': 'ਦੋ ਅਹਿਮ ਖੇਤਰ। ਅੱਗੇ ਵਧਣ ਲਈ ਇੱਕੋ ਥਾਂ।', 'Your learning overview': 'ਤੁਹਾਡੀ ਸਿੱਖਣ ਦੀ ਝਲਕ', 'A snapshot of your learning activity and progress.': 'ਤੁਹਾਡੀਆਂ ਸਿੱਖਣ ਦੀਆਂ ਗਤੀਵਿਧੀਆਂ ਅਤੇ ਤਰੱਕੀ ਦੀ ਇੱਕ ਝਲਕ।', "Today's focus": 'ਅੱਜ ਦਾ ਧਿਆਨ', 'Small steps, consistent progress.': 'ਛੋਟੇ ਕਦਮ, ਲਗਾਤਾਰ ਤਰੱਕੀ।', 'Add a study task': 'ਪੜ੍ਹਾਈ ਦਾ ਕੰਮ ਸ਼ਾਮਲ ਕਰੋ', 'Add task': 'ਕੰਮ ਸ਼ਾਮਲ ਕਰੋ', 'Task added.': 'ਕੰਮ ਸ਼ਾਮਲ ਹੋ ਗਿਆ।', 'Enter a task title.': 'ਕੰਮ ਦਾ ਸਿਰਲੇਖ ਦਰਜ ਕਰੋ।', 'No tasks yet. Add your first study task above.': 'ਹਾਲੇ ਕੋਈ ਕੰਮ ਨਹੀਂ। ਉੱਪਰ ਆਪਣਾ ਪਹਿਲਾ ਪੜ੍ਹਾਈ ਦਾ ਕੰਮ ਸ਼ਾਮਲ ਕਰੋ।', 'Continue learning': 'ਸਿੱਖਣਾ ਜਾਰੀ ਰੱਖੋ', 'Organise a lesson': 'ਪਾਠ ਨੂੰ ਵਿਵਸਥਿਤ ਕਰੋ', 'Make revision notes': 'ਦੁਹਰਾਈ ਲਈ ਨੋਟਸ ਬਣਾਓ', 'Start a quiz': 'ਕੁਇਜ਼ ਸ਼ੁਰੂ ਕਰੋ', 'Agriculture at a glance': 'ਖੇਤੀਬਾੜੀ ਦੀ ਇੱਕ ਝਲਕ', 'Explore the tools available in your AgroBridge workspace.': 'ਆਪਣੇ ਐਗਰੋਬ੍ਰਿਜ਼ ਕਾਰਜ-ਸਥਾਨ ਵਿੱਚ ਉਪਲਬਧ ਸਾਧਨਾਂ ਦੀ ਪੜਚੋਲ ਕਰੋ।', 'Open AgroBridge workspace': 'ਐਗਰੋਬ੍ਰਿਜ਼ ਕਾਰਜ-ਸਥਾਨ ਖੋਲ੍ਹੋ', 'Enter Learning Studio': 'ਲਰਨਿੰਗ ਸਟੂਡੀਓ ਵਿੱਚ ਜਾਓ', 'Enter AgroBridge': 'ਐਗਰੋਬ੍ਰਿਜ਼ ਵਿੱਚ ਜਾਓ', 'Student name': 'ਵਿਦਿਆਰਥੀ ਦਾ ਨਾਮ', 'Class / grade': 'ਜਮਾਤ / ਗ੍ਰੇਡ', 'School (optional)': 'ਸਕੂਲ (ਵਿਕਲਪਿਕ)', 'Preferred language': 'ਪਸੰਦੀਦਾ ਭਾਸ਼ਾ', 'Create my profile': 'ਮੇਰੀ ਪ੍ਰੋਫ਼ਾਈਲ ਬਣਾਓ', 'Please enter your name.': 'ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਨਾਮ ਦਰਜ ਕਰੋ।', 'Subject': 'ਵਿਸ਼ਾ', 'e.g. Revise chemical reactions': 'ਜਿਵੇਂ: ਰਸਾਇਣਕ ਕਿਰਿਆਵਾਂ ਦੁਹਰਾਓ', 'Done: ': 'ਪੂਰਾ: ', 'Pending: ': 'ਬਾਕੀ: ', 'Done': 'ਪੂਰਾ ਹੋਇਆ', 'TASKS COMPLETED': 'ਪੂਰੇ ਕੀਤੇ ਕੰਮ', 'SAVED NOTES': 'ਸੰਭਾਲੇ ਨੋਟਸ', 'QUIZ ATTEMPTS': 'ਕੁਇਜ਼ ਦੇ ਯਤਨ', 'QUIZ ACCURACY': 'ਕੁਇਜ਼ ਦੀ ਸ਼ੁੱਧਤਾ', 'Leaf Disease Analysis': 'ਪੱਤਿਆਂ ਦੀ ਬਿਮਾਰੀ ਦਾ ਵਿਸ਼ਲੇਸ਼ਣ', 'Crop Health Reports': 'ਫ਼ਸਲ ਦੀ ਸਿਹਤ ਰਿਪੋਰਟਾਂ', 'Crop Monitoring': 'ਫ਼ਸਲ ਦੀ ਨਿਗਰਾਨੀ', 'Treatment Guidance': 'ਇਲਾਜ ਸੰਬੰਧੀ ਮਾਰਗਦਰਸ਼ਨ', 'Report history and monitoring history are not yet stored permanently.': "ਰਿਪੋਰਟਾਂ ਅਤੇ ਨਿਗਰਾਨੀ ਦਾ ਇਤਿਹਾਸ ਹਾਲੇ ਸਥਾਈ ਤੌਰ 'ਤੇ ਸੰਭਾਲਿਆ ਨਹੀਂ ਜਾਂਦਾ।"})
PAGE_TRANSLATIONS.setdefault('Punjabi', {}).update({'Explore your world': 'ਆਪਣੀ ਦੁਨੀਆ ਦੀ ਖੋਜ ਕਰੋ', 'Two meaningful domains. One place to move forward.': 'ਦੋ ਅਹਿਮ ਖੇਤਰ। ਅੱਗੇ ਵਧਣ ਲਈ ਇੱਕੋ ਥਾਂ।', 'Your learning overview': 'ਤੁਹਾਡੀ ਸਿੱਖਣ ਦੀ ਝਲਕ', 'A snapshot of your learning activity and progress.': 'ਤੁਹਾਡੀਆਂ ਸਿੱਖਣ ਦੀਆਂ ਗਤੀਵਿਧੀਆਂ ਅਤੇ ਤਰੱਕੀ ਦੀ ਇੱਕ ਝਲਕ।', "Today's focus": 'ਅੱਜ ਦਾ ਧਿਆਨ', 'Small steps, consistent progress.': 'ਛੋਟੇ ਕਦਮ, ਲਗਾਤਾਰ ਤਰੱਕੀ।', 'Add a study task': 'ਪੜ੍ਹਾਈ ਦਾ ਕੰਮ ਸ਼ਾਮਲ ਕਰੋ', 'Add task': 'ਕੰਮ ਸ਼ਾਮਲ ਕਰੋ', 'Task added.': 'ਕੰਮ ਸ਼ਾਮਲ ਹੋ ਗਿਆ।', 'Enter a task title.': 'ਕੰਮ ਦਾ ਸਿਰਲੇਖ ਦਰਜ ਕਰੋ।', 'No tasks yet. Add your first study task above.': 'ਹਾਲੇ ਕੋਈ ਕੰਮ ਨਹੀਂ। ਉੱਪਰ ਆਪਣਾ ਪਹਿਲਾ ਪੜ੍ਹਾਈ ਦਾ ਕੰਮ ਸ਼ਾਮਲ ਕਰੋ।', 'Continue learning': 'ਸਿੱਖਣਾ ਜਾਰੀ ਰੱਖੋ', 'Organise a lesson': 'ਪਾਠ ਨੂੰ ਵਿਵਸਥਿਤ ਕਰੋ', 'Make revision notes': 'ਦੁਹਰਾਈ ਲਈ ਨੋਟਸ ਬਣਾਓ', 'Start a quiz': 'ਕੁਇਜ਼ ਸ਼ੁਰੂ ਕਰੋ', 'Agriculture at a glance': 'ਖੇਤੀਬਾੜੀ ਦੀ ਇੱਕ ਝਲਕ', 'Explore the tools available in your AgroBridge workspace.': 'ਆਪਣੇ ਐਗਰੋਬ੍ਰਿਜ਼ ਕਾਰਜ-ਸਥਾਨ ਵਿੱਚ ਉਪਲਬਧ ਸਾਧਨਾਂ ਦੀ ਪੜਚੋਲ ਕਰੋ।', 'Open AgroBridge workspace': 'ਐਗਰੋਬ੍ਰਿਜ਼ ਕਾਰਜ-ਸਥਾਨ ਖੋਲ੍ਹੋ', 'Enter Learning Studio': 'ਲਰਨਿੰਗ ਸਟੂਡੀਓ ਵਿੱਚ ਜਾਓ', 'Enter AgroBridge': 'ਐਗਰੋਬ੍ਰਿਜ਼ ਵਿੱਚ ਜਾਓ', 'Student name': 'ਵਿਦਿਆਰਥੀ ਦਾ ਨਾਮ', 'Class / grade': 'ਜਮਾਤ / ਗ੍ਰੇਡ', 'School (optional)': 'ਸਕੂਲ (ਵਿਕਲਪਿਕ)', 'Preferred language': 'ਪਸੰਦੀਦਾ ਭਾਸ਼ਾ', 'Create my profile': 'ਮੇਰੀ ਪ੍ਰੋਫ਼ਾਈਲ ਬਣਾਓ', 'Please enter your name.': 'ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਨਾਮ ਦਰਜ ਕਰੋ।', 'Subject': 'ਵਿਸ਼ਾ', 'e.g. Revise chemical reactions': 'ਜਿਵੇਂ: ਰਸਾਇਣਕ ਕਿਰਿਆਵਾਂ ਦੁਹਰਾਓ', 'Done: ': 'ਪੂਰਾ: ', 'Pending: ': 'ਬਾਕੀ: ', 'Done': 'ਪੂਰਾ ਹੋਇਆ', 'TASKS COMPLETED': 'ਪੂਰੇ ਕੀਤੇ ਕੰਮ', 'SAVED NOTES': 'ਸੰਭਾਲੇ ਨੋਟਸ', 'QUIZ ATTEMPTS': 'ਕੁਇਜ਼ ਦੇ ਯਤਨ', 'QUIZ ACCURACY': 'ਕੁਇਜ਼ ਦੀ ਸ਼ੁੱਧਤਾ', 'Leaf Disease Analysis': 'ਪੱਤਿਆਂ ਦੀ ਬਿਮਾਰੀ ਦਾ ਵਿਸ਼ਲੇਸ਼ਣ', 'Crop Health Reports': 'ਫ਼ਸਲ ਦੀ ਸਿਹਤ ਰਿਪੋਰਟਾਂ', 'Crop Monitoring': 'ਫ਼ਸਲ ਦੀ ਨਿਗਰਾਨੀ', 'Treatment Guidance': 'ਇਲਾਜ ਸੰਬੰਧੀ ਮਾਰਗਦਰਸ਼ਨ', 'Report history and monitoring history are not yet stored permanently.': "ਰਿਪੋਰਟਾਂ ਅਤੇ ਨਿਗਰਾਨੀ ਦਾ ਇਤਿਹਾਸ ਹਾਲੇ ਸਥਾਈ ਤੌਰ 'ਤੇ ਸੰਭਾਲਿਆ ਨਹੀਂ ਜਾਂਦਾ।"})


# PAGE_PUNJABI_EXTRA
PAGE_TRANSLATIONS.setdefault('Punjabi', {}).update({'Everything you need to explore ideas, build understanding': 'ਵਿਚਾਰਾਂ ਦੀ ਖੋਜ ਅਤੇ ਸਮਝ ਵਧਾਉਣ ਲਈ ਤੁਹਾਨੂੰ ਲੋੜੀਂਦੀ ਹਰ ਚੀਜ਼', 'and make every study session count': 'ਅਤੇ ਪੜ੍ਹਾਈ ਦੇ ਹਰ ਸਮੇਂ ਨੂੰ ਲਾਭਦਾਇਕ ਬਣਾਉਣ ਲਈ', 'all in one place.': "ਇੱਕੋ ਥਾਂ 'ਤੇ।", 'Choose a space and pick up where your curiosity takes you.': 'ਕੋਈ ਭਾਗ ਚੁਣੋ ਅਤੇ ਆਪਣੀ ਜਿਗਿਆਸਾ ਦੇ ਨਾਲ ਸਿੱਖਣਾ ਜਾਰੀ ਰੱਖੋ।', 'Note Maker': 'ਨੋਟਸ ਬਣਾਓ', 'Calculator': 'ਕੈਲਕੂਲੇਟਰ', 'Translator': 'ਅਨੁਵਾਦਕ', 'Progress': 'ਤਰੱਕੀ', 'Leaderboard': 'ਲੀਡਰਬੋਰਡ', 'Open': 'ਖੋਲ੍ਹੋ', 'Your personal learning space': 'ਤੁਹਾਡੀ ਨਿੱਜੀ ਸਿੱਖਣ ਵਾਲੀ ਥਾਂ', 'Learn with clarity.': 'ਸਪਸ਼ਟਤਾ ਨਾਲ ਸਿੱਖੋ।', 'Grow with confidence.': 'ਭਰੋਸੇ ਨਾਲ ਅੱਗੇ ਵਧੋ।', 'The learning workspace': 'ਸਿੱਖਣ ਦਾ ਵਰਕਸਪੇਸ', 'Explore your tools': 'ਆਪਣੇ ਝੂਲ ਵੇਖੋ', 'Lessons': 'ਪਾਠ', 'Explore topics with guided lessons.': 'ਮਾਰਗਦਰਸ਼ਿਤ ਪਾਠਾਂ ਰਾਹੀਂ ਵਿਸ਼ਿਆਂ ਦੀ ਖੋਜ ਕਰੋ।', 'Create and organize revision notes.': 'ਦੁਹਰਾਈ ਲਈ ਨੋਟਸ ਬਣਾਓ ਅਤੇ ਵਿਵਸਥਿਤ ਕਰੋ।', 'Quiz Center': 'ਕੁਇਜ਼ ਕੇਂਦਰ', 'Practise questions and test your understanding.': 'ਸਵਾਲਾਂ ਦਾ ਅਭਿਆਸ ਕਰੋ ਅਤੇ ਆਪਣੀ ਸਮਝ ਪਰਖੋ।', 'Work through everyday calculations.': 'ਰੋਜ਼ਾਨਾ ਦੀਆਂ ਗਣਨਾਵਾਂ ਕਰੋ।', 'Translate text between languages.': 'ਵੱਖ-ਵੱਖ ਭਾਸ਼ਾਵਾਂ ਵਿੱਚ ਲਿਖਤ ਦਾ ਅਨੁਵਾਦ ਕਰੋ।', 'Learning Games': 'ਸਿੱਖਣ ਵਾਲੀਆਂ ਖੇਡਾਂ', 'Learn through interactive games.': 'ਇੰਟਰਐਕਟਿਵ ਖੇਡਾਂ ਰਾਹੀਂ ਸਿੱਖੋ।', 'Review your learning progress.': 'ਆਪਣੀ ਸਿੱਖਣ ਦੀ ਤਰੱਕੀ ਵੇਖੋ।', 'My Profile': 'ਮੇਰੀ ਪ੍ਰੋਫ਼ਾਈਲ', 'Student name': 'ਵਿਦਿਆਰਥੀ ਦਾ ਨਾਮ', 'Student ID': 'ਵਿਦਿਆਰਥੀ ਆਈਡੀ', 'Class / grade': 'ਜਮਾਤ / ਦਰਜਾ', 'School (optional)': 'ਸਕੂਲ (ਵਿਕਲਪਿਕ)', 'Preferred language': 'ਪਸੰਦੀਦਾ ਭਾਸ਼ਾ', 'Create profile': 'ਪ੍ਰੋਫ਼ਾਈਲ ਬਣਾਓ', 'Enter your name.': 'ਆਪਣਾ ਨਾਮ ਦਰਜ ਕਰੋ।', 'Class': 'ਜਮਾਤ', 'School': 'ਸਕੂਲ', 'Not provided': 'ਨਹੀਂ ਦਿੱਤਾ ਗਿਆ', 'Profile created': 'ਪ੍ਰੋਫ਼ਾਈਲ ਬਣ ਗਈ', 'Your information is stored locally in lifebridge_data/lifebridge.db on this computer.': "ਤੁਹਾਡੀ ਜਾਣਕਾਰੀ ਇਸ ਕੰਪਿਊਟਰ 'ਤੇ lifebridge_data/lifebridge.db ਵਿੱਚ ਸਥਾਨਕ ਤੌਰ 'ਤੇ ਸੰਭਾਲੀ ਜਾਂਦੀ ਹੈ।", 'Update name': 'ਨਾਮ ਅੱਪਡੇਟ ਕਰੋ', 'Update class': 'ਜਮਾਤ ਅੱਪਡੇਟ ਕਰੋ', 'Update school': 'ਸਕੂਲ ਅੱਪਡੇਟ ਕਰੋ', 'Update language': 'ਭਾਸ਼ਾ ਅੱਪਡੇਟ ਕਰੋ', 'Save profile': 'ਪ੍ਰੋਫ਼ਾਈਲ ਸੰਭਾਲੋ', 'Profile updated.': 'ਪ੍ਰੋਫ਼ਾਈਲ ਅੱਪਡੇਟ ਹੋ ਗਈ।', 'Name cannot be empty.': 'ਨਾਮ ਖਾਲੀ ਨਹੀਂ ਹੋ ਸਕਦਾ।', 'View learning rankings.': 'ਸਿੱਖਣ ਦੀ ਦਰਜਾਬੰਦੀ ਵੇਖੋ।'})
DASHBOARD_TRANSLATIONS.setdefault('Punjabi', {}).update({'Everything you need to explore ideas, build understanding': 'ਵਿਚਾਰਾਂ ਦੀ ਖੋਜ ਅਤੇ ਸਮਝ ਵਧਾਉਣ ਲਈ ਤੁਹਾਨੂੰ ਲੋੜੀਂਦੀ ਹਰ ਚੀਜ਼', 'and make every study session count': 'ਅਤੇ ਪੜ੍ਹਾਈ ਦੇ ਹਰ ਸਮੇਂ ਨੂੰ ਲਾਭਦਾਇਕ ਬਣਾਉਣ ਲਈ', 'all in one place.': "ਇੱਕੋ ਥਾਂ 'ਤੇ।", 'Choose a space and pick up where your curiosity takes you.': 'ਕੋਈ ਭਾਗ ਚੁਣੋ ਅਤੇ ਆਪਣੀ ਜਿਗਿਆਸਾ ਦੇ ਨਾਲ ਸਿੱਖਣਾ ਜਾਰੀ ਰੱਖੋ।', 'Note Maker': 'ਨੋਟਸ ਬਣਾਓ', 'Calculator': 'ਕੈਲਕੂਲੇਟਰ', 'Translator': 'ਅਨੁਵਾਦਕ', 'Progress': 'ਤਰੱਕੀ', 'Leaderboard': 'ਲੀਡਰਬੋਰਡ', 'Open': 'ਖੋਲ੍ਹੋ', 'Your personal learning space': 'ਤੁਹਾਡੀ ਨਿੱਜੀ ਸਿੱਖਣ ਵਾਲੀ ਥਾਂ', 'Learn with clarity.': 'ਸਪਸ਼ਟਤਾ ਨਾਲ ਸਿੱਖੋ।', 'Grow with confidence.': 'ਭਰੋਸੇ ਨਾਲ ਅੱਗੇ ਵਧੋ।', 'The learning workspace': 'ਸਿੱਖਣ ਦਾ ਵਰਕਸਪੇਸ', 'Explore your tools': 'ਆਪਣੇ ਝੂਲ ਵੇਖੋ', 'Lessons': 'ਪਾਠ', 'Explore topics with guided lessons.': 'ਮਾਰਗਦਰਸ਼ਿਤ ਪਾਠਾਂ ਰਾਹੀਂ ਵਿਸ਼ਿਆਂ ਦੀ ਖੋਜ ਕਰੋ।', 'Create and organize revision notes.': 'ਦੁਹਰਾਈ ਲਈ ਨੋਟਸ ਬਣਾਓ ਅਤੇ ਵਿਵਸਥਿਤ ਕਰੋ।', 'Quiz Center': 'ਕੁਇਜ਼ ਕੇਂਦਰ', 'Practise questions and test your understanding.': 'ਸਵਾਲਾਂ ਦਾ ਅਭਿਆਸ ਕਰੋ ਅਤੇ ਆਪਣੀ ਸਮਝ ਪਰਖੋ।', 'Work through everyday calculations.': 'ਰੋਜ਼ਾਨਾ ਦੀਆਂ ਗਣਨਾਵਾਂ ਕਰੋ।', 'Translate text between languages.': 'ਵੱਖ-ਵੱਖ ਭਾਸ਼ਾਵਾਂ ਵਿੱਚ ਲਿਖਤ ਦਾ ਅਨੁਵਾਦ ਕਰੋ।', 'Learning Games': 'ਸਿੱਖਣ ਵਾਲੀਆਂ ਖੇਡਾਂ', 'Learn through interactive games.': 'ਇੰਟਰਐਕਟਿਵ ਖੇਡਾਂ ਰਾਹੀਂ ਸਿੱਖੋ।', 'Review your learning progress.': 'ਆਪਣੀ ਸਿੱਖਣ ਦੀ ਤਰੱਕੀ ਵੇਖੋ।', 'My Profile': 'ਮੇਰੀ ਪ੍ਰੋਫ਼ਾਈਲ', 'Student name': 'ਵਿਦਿਆਰਥੀ ਦਾ ਨਾਮ', 'Student ID': 'ਵਿਦਿਆਰਥੀ ਆਈਡੀ', 'Class / grade': 'ਜਮਾਤ / ਦਰਜਾ', 'School (optional)': 'ਸਕੂਲ (ਵਿਕਲਪਿਕ)', 'Preferred language': 'ਪਸੰਦੀਦਾ ਭਾਸ਼ਾ', 'Create profile': 'ਪ੍ਰੋਫ਼ਾਈਲ ਬਣਾਓ', 'Enter your name.': 'ਆਪਣਾ ਨਾਮ ਦਰਜ ਕਰੋ।', 'Class': 'ਜਮਾਤ', 'School': 'ਸਕੂਲ', 'Not provided': 'ਨਹੀਂ ਦਿੱਤਾ ਗਿਆ', 'Profile created': 'ਪ੍ਰੋਫ਼ਾਈਲ ਬਣ ਗਈ', 'Your information is stored locally in lifebridge_data/lifebridge.db on this computer.': "ਤੁਹਾਡੀ ਜਾਣਕਾਰੀ ਇਸ ਕੰਪਿਊਟਰ 'ਤੇ lifebridge_data/lifebridge.db ਵਿੱਚ ਸਥਾਨਕ ਤੌਰ 'ਤੇ ਸੰਭਾਲੀ ਜਾਂਦੀ ਹੈ।", 'Update name': 'ਨਾਮ ਅੱਪਡੇਟ ਕਰੋ', 'Update class': 'ਜਮਾਤ ਅੱਪਡੇਟ ਕਰੋ', 'Update school': 'ਸਕੂਲ ਅੱਪਡੇਟ ਕਰੋ', 'Update language': 'ਭਾਸ਼ਾ ਅੱਪਡੇਟ ਕਰੋ', 'Save profile': 'ਪ੍ਰੋਫ਼ਾਈਲ ਸੰਭਾਲੋ', 'Profile updated.': 'ਪ੍ਰੋਫ਼ਾਈਲ ਅੱਪਡੇਟ ਹੋ ਗਈ।', 'Name cannot be empty.': 'ਨਾਮ ਖਾਲੀ ਨਹੀਂ ਹੋ ਸਕਦਾ।', 'View learning rankings.': 'ਸਿੱਖਣ ਦੀ ਦਰਜਾਬੰਦੀ ਵੇਖੋ।'})

PAGE_TRANSLATIONS.setdefault('Russian', {}).update({'Your personal learning companion': 'Ваш личный помощник в обучении', 'Recent chats': 'Недавние чаты', 'No saved conversations yet.': 'Сохранённых бесед пока нет.', 'New chat': 'Новый чат', 'What can I help you understand?': 'Что вы хотите узнать?', 'Bring your questions, ideas and curiosity.': 'Приносите свои вопросы, идеи и любопытство.', 'Work through them together.': 'Давайте разберёмся вместе.', 'Message Merycle...': 'Напишите Merycle...', 'Thinking...': 'Думаю...', 'I am unable to connect to Gemini right now.': 'Сейчас не удаётся подключиться к Gemini.', 'Please check your internet connection and try again.': 'Проверьте подключение к интернету и попробуйте снова.', 'Your question is still visible in this conversation.': 'Ваш вопрос по-прежнему виден в этом чате.', 'Merycle could not reach the AI service.': 'Merycle не удалось подключиться к службе ИИ.'})

DASHBOARD_TRANSLATIONS.setdefault('Russian', {}).update({'LIFEBRIDGEAI &nbsp; / &nbsp; INTELLIGENCE FOR EVERYDAY PROGRESS': 'LIFEBRIDGEAI &nbsp; / &nbsp; ИНТЕЛЛЕКТ ДЛЯ ПОВСЕДНЕВНОГО РАЗВИТИЯ', 'Ideas into action.<br>Knowledge into impact.': 'От идей к действиям.<br>От знаний к результатам.', 'One connected platform for learning, discovery and smarter agricultural awareness.': 'Единая платформа для обучения, открытий и осознанного подхода к сельскому хозяйству.', 'Knowledge · Skills · Progress': 'Знания · Навыки · Развитие', 'Education': 'Образование', 'A focused space to understand concepts, practise skills and build lasting knowledge.': 'Пространство для изучения понятий, практики и прочных знаний.', 'Guided lessons &nbsp; · &nbsp; Revision notes<br>Quizzes &nbsp; · &nbsp; Learning games &nbsp; · &nbsp; Progress': 'Уроки &nbsp; · &nbsp; Конспекты<br>Тесты &nbsp; · &nbsp; Учебные игры &nbsp; · &nbsp; Прогресс', 'Nature · Technology · Awareness': 'Природа · Технологии · Осознанность', 'Agriculture': 'Сельское хозяйство', 'Bring intelligent technology closer to crop observations and practical care awareness.': 'Используйте интеллектуальные технологии для наблюдения за культурами и ухода за ними.', 'Leaf observations &nbsp; · &nbsp; Health reports<br>Crop monitoring &nbsp; · &nbsp; Care guidance': 'Анализ листьев &nbsp; · &nbsp; Отчёты о здоровье<br>Мониторинг культур &nbsp; · &nbsp; Рекомендации по уходу', 'Welcome to LifeBridgeAI': 'Добро пожаловать в LifeBridgeAI', 'Create a learner profile to save notes, tasks, quizzes and learning progress. You can explore AgroBridge without creating a profile.': 'Создайте профиль, чтобы сохранять заметки, задачи, результаты тестов и прогресс обучения. AgroBridge доступен и без профиля.', 'Record crop symptoms and receive an AI-assisted educational assessment.': 'Записывайте симптомы растений и получайте информационную оценку с помощью ИИ.', 'Review the latest assessment available in your current session.': 'Просматривайте последнюю оценку, доступную в текущем сеансе.', 'Record growth-stage and field observations during your session.': 'Записывайте этапы роста и наблюдения за полем во время сеанса.', 'Explore general crop-care practices and when to consult an expert.': 'Изучайте общие рекомендации по уходу за культурами и узнавайте, когда следует обратиться к специалисту.', 'Explore your world': 'Откройте для себя новые возможности', 'Two meaningful domains. One place to move forward.': 'Два важных направления. Единое пространство для развития.', 'Your learning overview': 'Обзор обучения', 'A snapshot of your learning activity and progress.': 'Краткий обзор вашей учебной деятельности и прогресса.', "Today's focus": 'Сегодняшние задачи', 'Small steps, consistent progress.': 'Небольшие шаги — стабильный прогресс.', 'Add a study task': 'Добавить учебную задачу', 'Add task': 'Добавить задачу', 'Task added.': 'Задача добавлена.', 'Enter a task title.': 'Введите название задачи.', 'No tasks yet. Add your first study task above.': 'Задач пока нет. Добавьте первую задачу выше.', 'Continue learning': 'Продолжить обучение', 'Organise a lesson': 'Подготовить урок', 'Make revision notes': 'Создать конспект', 'Start a quiz': 'Начать тест', 'Agriculture at a glance': 'Сельское хозяйство — краткий обзор', 'Explore the tools available in your AgroBridge workspace.': 'Изучите инструменты, доступные в AgroBridge.', 'Enter Learning Studio': 'Перейти в Learning Studio', 'Enter AgroBridge': 'Перейти в AgroBridge', 'Student name': 'Имя ученика', 'Class / grade': 'Класс', 'School (optional)': 'Школа (необязательно)', 'Preferred language': 'Предпочитаемый язык', 'Create my profile': 'Создать профиль', 'Please enter your name.': 'Пожалуйста, введите своё имя.', 'TASKS COMPLETED': 'ВЫПОЛНЕНО ЗАДАЧ', 'SAVED NOTES': 'СОХРАНЕНО ЗАМЕТОК', 'QUIZ ATTEMPTS': 'ПОПЫТКИ ТЕСТОВ', 'QUIZ ACCURACY': 'ТОЧНОСТЬ ТЕСТОВ', 'Subject': 'Предмет', 'e.g. Revise chemical reactions': 'Например, повторить химические реакции', 'Done: ': 'Выполнено: ', 'Pending: ': 'Ожидает: ', 'Done': 'Готово', 'Leaf Disease Analysis': 'Анализ заболеваний листьев', 'Crop Health Reports': 'Отчёты о здоровье культур', 'Crop Monitoring': 'Мониторинг культур', 'Treatment Guidance': 'Рекомендации по уходу', 'Report history and monitoring history are not yet stored permanently.': 'История отчётов и мониторинга пока не сохраняется постоянно.', 'Open AgroBridge workspace': 'Открыть AgroBridge'})


# LEARNING_STUDIO_TRANSLATIONS_V1
LEARNING_STUDIO_TRANSLATIONS = {'Hindi': {'Lesson Organizer': 'पाठ व्यवस्थापक', 'Smart Note Maker': 'स्मार्ट नोट मेकर', 'Smart Quiz Center': 'स्मार्ट क्विज़ सेंटर', 'Learning Arcade': 'लर्निंग आर्केड', 'Organise lesson text or extract readable text from a PDF into smaller study points.': 'पाठ को व्यवस्थित करें या PDF से पढ़ने योग्य पाठ निकालकर छोटे अध्ययन बिंदुओं में बाँटें।', 'Lesson title': 'पाठ का शीर्षक', 'Paste lesson text': 'पाठ का टेक्स्ट चिपकाएँ', 'Add PDF': 'PDF जोड़ें', 'Organize pasted lesson': 'चिपकाए गए पाठ को व्यवस्थित करें', 'Extract and organize PDF': 'PDF से निकालकर व्यवस्थित करें', 'Topic / chapter name': 'विषय / अध्याय का नाम', 'Note format': 'नोट का प्रारूप', 'Exam-focused': 'परीक्षा-केंद्रित', 'Quick Revision': 'त्वरित पुनरावृत्ति', 'Detailed': 'विस्तृत', 'Create notes from text': 'टेक्स्ट से नोट्स बनाएँ', 'Create notes from picture': 'तस्वीर से नोट्स बनाएँ', 'Extract PDF and create notes': 'PDF से निकालकर नोट्स बनाएँ', 'Your interactive notes': 'आपके इंटरैक्टिव नोट्स', 'Edit notes': 'नोट्स संपादित करें', 'Preview': 'पूर्वावलोकन', 'Save to my library': 'मेरी लाइब्रेरी में सहेजें', 'My saved notes': 'मेरे सहेजे गए नोट्स', 'Delete note': 'नोट हटाएँ', 'Quiz title / topic': 'क्विज़ का शीर्षक / विषय', 'Number of questions': 'प्रश्नों की संख्या', 'Choose your quiz source': 'क्विज़ का स्रोत चुनें', 'Create quiz from title': 'शीर्षक से क्विज़ बनाएँ', 'Generate quiz from paragraph': 'अनुच्छेद से क्विज़ बनाएँ', 'Read picture and generate quiz': 'तस्वीर पढ़ें और क्विज़ बनाएँ', 'Extract PDF and generate quiz': 'PDF से निकालकर क्विज़ बनाएँ', 'Submit answers': 'उत्तर जमा करें', 'Your result': 'आपका परिणाम', 'Start another quiz': 'एक और क्विज़ शुरू करें', 'Choose an answer': 'एक उत्तर चुनें', 'Pick your next challenge': 'अपनी अगली चुनौती चुनें', 'PLAY NOW  →': 'अभी खेलें  →', '← Arcade': '← आर्केड', 'Prepare your hero': 'अपने हीरो को तैयार करें', 'Choose your class': 'अपनी कक्षा चुनें', 'Choose your study path': 'अपना अध्ययन मार्ग चुनें', 'Enter the dungeon': 'डंजन में प्रवेश करें', 'Dungeon complete': 'डंजन पूरा हुआ', 'Adventure ended': 'अभियान समाप्त', 'Start a new adventure': 'नया अभियान शुरू करें', 'Cast attack': 'हमला करें', 'Leave dungeon': 'डंजन छोड़ें', 'Science Diagram Memory Challenge': 'विज्ञान डायग्राम मेमोरी चुनौती', 'Start Memory Sprint': 'मेमोरी स्प्रिंट शुरू करें', 'Memorize the diagrams': 'डायग्राम याद करें', 'Ready - start questions': 'तैयार - प्रश्न शुरू करें', 'Correct! +100 points': 'सही! +100 अंक', 'Next question →': 'अगला प्रश्न →', 'Challenge complete!': 'चुनौती पूरी हुई!', 'Play again': 'फिर से खेलें', 'Your answer': 'आपका उत्तर', 'Check answer': 'उत्तर जाँचें', 'New maths question': 'नया गणित प्रश्न', 'Your word': 'आपका शब्द', 'Check word': 'शब्द जाँचें', 'New word': 'नया शब्द', 'Mission briefing': 'मिशन जानकारी', 'BEFORE YOU PLAY': 'खेलने से पहले', 'Launch 2D Cipher Heist': '2D साइफर हीस्ट शुरू करें', 'Import latest completed score': 'पिछला पूरा स्कोर आयात करें'}, 'Punjabi': {'Lesson Organizer': 'लैसन ओरगनाइज़र', 'Smart Note Maker': 'समारट नोट मेकर', 'Smart Quiz Center': 'समारट क्विज़ सैंटर', 'Learning Arcade': 'लरनिंग आरकेड', 'Lesson title': 'लैसन दा स़ीरलेख', 'Paste lesson text': 'लैसन दा टैकसट पासट करो', 'Add PDF': 'PDF जोड़ो', 'Organize pasted lesson': 'पासट कीता लैसन विवसथित करो', 'Extract and organize PDF': 'PDF तों कढ़ के विवसथित करो', 'Topic / chapter name': 'विस़ा / अधिआइ दा नां', 'Note format': 'नोट दा फ़ॉरमैट', 'Exam-focused': 'परीखिआ-केंदरित', 'Quick Revision': 'तेज़ दुहराई', 'Detailed': 'विसतार नाल', 'Create notes from text': 'टैकसट तों नोटस बणाओ', 'Create notes from picture': 'तसवीर तों नोटस बणाओ', 'Extract PDF and create notes': 'PDF तों नोटस बणाओ', 'Your interactive notes': 'तुहाडे इंटरऐकटिव नोटस', 'Edit notes': 'नोटस एडिट करो', 'Preview': 'पहिला वेखो', 'Save to my library': 'मेरी लाइब्रेरी विच सेव करो', 'My saved notes': 'मेरे सेव कीते नोटस', 'Delete note': 'नोट मिटाओ', 'Quiz title / topic': 'क्विज़ दा स़ीरलेख / विस़ा', 'Number of questions': 'सवालां दी गिणती', 'Choose your quiz source': 'क्विज़ दा स्रोत चुणो', 'Create quiz from title': 'स़ीरलेख तों क्विज़ बणाओ', 'Generate quiz from paragraph': 'ਪੈਰਾਗ੍ਰਾਫ ਤੋਂ ਕ੍ਵਿਜ਼ ਬਣਾਓ', 'Read picture and generate quiz': 'तसवीर पढ़ो ते क्विज़ बणाओ', 'Extract PDF and generate quiz': 'PDF तों क्विज़ बणाओ', 'Submit answers': 'जवाब जमा करो', 'Your result': 'तुहाडा नतीजा', 'Start another quiz': 'एक होर क्विज़ स़ुरू करो', 'Choose an answer': 'एक जवाब चुणो', 'Pick your next challenge': 'अपणी अगली चुणौती चुणो', 'PLAY NOW  →': 'हुणे खेडो  →', '← Arcade': '← आरकेड', 'Prepare your hero': 'अपणे हीरो नूं तिआर करो', 'Choose your class': 'अपणी कक़स़ा चुणो', 'Choose your study path': 'अपणा पढ़ाई दा राह चुणो', 'Enter the dungeon': 'डंजन विच वड़ो', 'Dungeon complete': 'डंजन पूरा हो गिआ', 'Adventure ended': 'सफ़र खतम हो गिआ', 'Start a new adventure': 'नवां सफ़र स़ुरू करो', 'Cast attack': 'हमला करो', 'Leave dungeon': 'डंजन छड़ो', 'Science Diagram Memory Challenge': 'विजान डायग्राम मेमोरी चुणौती', 'Start Memory Sprint': 'मेमोरी स्प्रिंट स़ुरू करो', 'Memorize the diagrams': 'डायग्राम याद करो', 'Ready - start questions': 'तिआर - सवाल स़ुरू करो', 'Correct! +100 points': 'सही! +100 अंक', 'Next question →': 'अगला सवाल →', 'Challenge complete!': 'चुणौती पूरी हो गई!', 'Play again': 'मुड़ खेडो', 'Your answer': 'तुहाडा जवाब', 'Check answer': 'जवाब जांचो', 'New maths question': 'नवां गणित सवाल', 'Your word': 'तुहाडा स़बद', 'Check word': 'स़बद जांचो', 'New word': 'नवां स़बद', 'BEFORE YOU PLAY': 'खेडण तों पहिलां', 'Launch 2D Cipher Heist': '2D साइफर हीस्ट स़ुरू करो', 'Import latest completed score': 'पिछला पूरा स्कोर आयात करो'}, 'Russian': {'Lesson Organizer': 'Органайзер уроков', 'Smart Note Maker': 'Умный конспект', 'Smart Quiz Center': 'Умный центр викторин', 'Learning Arcade': 'Игровая аркада', 'Organise lesson text or extract readable text from a PDF into smaller study points.': 'Структурируйте текст урока или извлекайте текст из PDF в короткие учебные пункты.', 'Lesson title': 'Название урока', 'Paste lesson text': 'Вставить текст урока', 'Add PDF': 'Добавить PDF', 'Organize pasted lesson': 'Структурировать текст', 'Extract and organize PDF': 'Извлечь и структурировать PDF', 'Topic / chapter name': 'Тема / название главы', 'Note format': 'Формат конспекта', 'Exam-focused': 'Для экзамена', 'Quick Revision': 'Быстрое повторение', 'Detailed': 'Подробный', 'Create notes from text': 'Создать конспект из текста', 'Create notes from picture': 'Создать конспект из фото', 'Extract PDF and create notes': 'Извлечь PDF и создать конспект', 'Your interactive notes': 'Ваш интерактивный конспект', 'Edit notes': 'Изменить конспект', 'Preview': 'Предпросмотр', 'Save to my library': 'Сохранить в мою библиотеку', 'My saved notes': 'Мои сохранённые конспекты', 'Delete note': 'Удалить конспект', 'Quiz title / topic': 'Название / тема викторины', 'Number of questions': 'Количество вопросов', 'Choose your quiz source': 'Выберите источник викторины', 'Create quiz from title': 'Создать викторину по теме', 'Generate quiz from paragraph': 'Создать викторину по тексту', 'Read picture and generate quiz': 'Распознать фото и создать викторину', 'Extract PDF and generate quiz': 'Извлечь PDF и создать викторину', 'Submit answers': 'Отправить ответы', 'Your result': 'Ваш результат', 'Start another quiz': 'Начать другую викторину', 'Choose an answer': 'Выберите ответ', 'Pick your next challenge': 'Выберите следующее испытание', 'PLAY NOW  →': 'ИГРАТЬ  →', '← Arcade': '← Аркада', 'Prepare your hero': 'Подготовьте героя', 'Choose your class': 'Выберите класс', 'Choose your study path': 'Выберите учебный путь', 'Enter the dungeon': 'Войти в подземелье', 'Dungeon complete': 'Подземелье пройдено', 'Adventure ended': 'Приключение завершено', 'Start a new adventure': 'Начать новое приключение', 'Cast attack': 'Атаковать', 'Leave dungeon': 'Выйти из подземелья', 'Science Diagram Memory Challenge': 'Задание на память: научные схемы', 'Start Memory Sprint': 'Начать тренировку памяти', 'Memorize the diagrams': 'Запомните схемы', 'Ready - start questions': 'Готово - начать вопросы', 'Correct! +100 points': 'Верно! +100 очков', 'Next question →': 'Следующий вопрос →', 'Challenge complete!': 'Испытание завершено!', 'Play again': 'Играть снова', 'Your answer': 'Ваш ответ', 'Check answer': 'Проверить ответ', 'New maths question': 'Новый математический вопрос', 'Your word': 'Ваше слово', 'Check word': 'Проверить слово', 'New word': 'Новое слово', 'BEFORE YOU PLAY': 'ПЕРЕД ИГРОЙ', 'Launch 2D Cipher Heist': 'Запустить 2D Cipher Heist', 'Import latest completed score': 'Импортировать последний результат'}}

# LEARNING_STUDIO_LOCALIZATION_V2
LEARNING_STUDIO_TRANSLATIONS.update({'Hindi': {'Three ways to create notes': 'नोट्स बनाने के तीन तरीके', 'Paste text · Upload a picture · Upload a PDF': 'टेक्स्ट पेस्ट करें · फोटो अपलोड करें · PDF अपलोड करें', 'e.g. Chemical Reactions': 'जैसे, रासायनिक अभिक्रियाएँ', 'Subject': 'विषय', '① Paste text': '① टेक्स्ट पेस्ट करें', '② Upload picture': '② फोटो अपलोड करें', '③ Upload PDF': '③ PDF अपलोड करें', '① Topic title': '① विषय का शीर्षक', '② Paste paragraph': '② अनुच्छेद पेस्ट करें', '③ Upload picture': '③ फोटो अपलोड करें', '④ Upload PDF': '④ PDF अपलोड करें', 'Custom question count': 'मनचाहे प्रश्नों की संख्या', 'Choose your answer': 'अपना उत्तर चुनें', 'Pick your next challenge': 'अपनी अगली चुनौती चुनें', 'Choose a world. Play a challenge. Grow your knowledge.': 'एक दुनिया चुनें। चुनौती खेलें। अपना ज्ञान बढ़ाएं।', 'Correct. Your calculation speed is improving!': 'सही! आपकी गणना की गति बेहतर हो रही है!', 'Not quite. Try again, or generate a new question.': 'पूरी तरह सही नहीं। फिर से कोशिश करें या नया प्रश्न बनाएं।', 'Correct! Science vocabulary unlocked.': 'सही! विज्ञान की शब्दावली अनलॉक हो गई!', 'Not quite. Use the clue and try again.': 'अभी सही नहीं। संकेत का उपयोग करके फिर कोशिश करें।', 'Total points': 'कुल अंक', 'Correct answers': 'सही उत्तर', 'Accuracy': 'सटीकता', 'Challenge complete!': 'चुनौती पूरी हुई!', 'Your final accuracy': 'आपकी अंतिम सटीकता', 'Your completed run has been added to your existing progress records.': 'आपका पूरा खेल आपके प्रगति रिकॉर्ड में जोड़ दिया गया है।'}, 'Punjabi': {'Three ways to create notes': 'नोट्स बणाउण दे तिंन तरीके', 'Paste text · Upload a picture · Upload a PDF': 'टैकसट पेसट करो · तसवीर अपलोड करो · PDF अपलोड करो', 'e.g. Chemical Reactions': 'मिसाल लई, रासायणिक प्रतिक्रियावां', 'Subject': 'विशा', '① Paste text': '① टैकसट पेसट करो', '② Upload picture': '② तसवीर अपलोड करो', '③ Upload PDF': '③ PDF अपलोड करो', '① Topic title': '① विशे दा सिरलेख', '② Paste paragraph': '② पैराग्राफ पेस्ट करो', '③ Upload picture': '③ तसवीर अपलोड करो', '④ Upload PDF': '④ PDF अपलोड करो', 'Custom question count': 'अपणी मरजी दे सवालां दी गिणती', 'Choose your answer': 'अपणा जवाब चुणो', 'Pick your next challenge': 'अपणी अगली चुणौती चुणो', 'Choose a world. Play a challenge. Grow your knowledge.': 'इक दुनीआ चुणो। चुणौती खेडो। आपणा ज्ञान वधाओ।', 'Correct. Your calculation speed is improving!': 'सही! तुहाडी गणना दी रफ़तार वध रही है!', 'Not quite. Try again, or generate a new question.': 'हाले पूरा सही नहीं। फिर कोशिश करो या नवां सवाल बणाओ।', 'Correct! Science vocabulary unlocked.': 'सही! विजान दी शबदावली अनलॉक हो गई!', 'Not quite. Use the clue and try again.': 'हाले सही नहीं। संकेत वरतो ते फिर कोशिश करो।', 'Total points': 'कुल अंक', 'Correct answers': 'सही जवाब', 'Accuracy': 'सटीकता', 'Challenge complete!': 'चुणौती पूरी हो गई!', 'Your final accuracy': 'तुहाडी अंतिम सटीकता', 'Your completed run has been added to your existing progress records.': 'तुहाडा पूरा खेड तुहाडे प्रगती रिकॉरड विच जोड़ दिता गिआ है।'}, 'Russian': {'Three ways to create notes': 'Три способа создания конспектов', 'Paste text · Upload a picture · Upload a PDF': 'Вставить текст · Загрузить фото · Загрузить PDF', 'e.g. Chemical Reactions': 'например, Химические реакции', 'Subject': 'Предмет', '① Paste text': '① Вставить текст', '② Upload picture': '② Загрузить фото', '③ Upload PDF': '③ Загрузить PDF', '① Topic title': '① Название темы', '② Paste paragraph': '② Вставить абзац', '③ Upload picture': '③ Загрузить фото', '④ Upload PDF': '④ Загрузить PDF', 'Custom question count': 'Количество вопросов', 'Choose your answer': 'Выберите ответ', 'Pick your next challenge': 'Выберите следующее задание', 'Choose a world. Play a challenge. Grow your knowledge.': 'Выберите мир. Пройдите испытание. Расширяйте знания.', 'Correct. Your calculation speed is improving!': 'Верно! Ваша скорость вычислений улучшается!', 'Not quite. Try again, or generate a new question.': 'Не совсем. Попробуйте ещё раз или создайте новый вопрос.', 'Correct! Science vocabulary unlocked.': 'Верно! Новые научные термины открыты.', 'Not quite. Use the clue and try again.': 'Не совсем. Воспользуйтесь подсказкой и попробуйте снова.', 'Total points': 'Всего очков', 'Correct answers': 'Правильные ответы', 'Accuracy': 'Точность', 'Challenge complete!': 'Задание выполнено!', 'Your final accuracy': 'Ваша итоговая точность', 'Your completed run has been added to your existing progress records.': 'Ваш результат добавлен в историю прогресса.'}})

def tr(text):
    try:
        language = student["language"] if student is not None else "English"
    except (KeyError, IndexError, TypeError):
        language = "English"

    return (
        LEARNING_STUDIO_TRANSLATIONS.get(language, {}).get(text)
        or PAGE_TRANSLATIONS.get(language, {}).get(text)
        or DASHBOARD_TRANSLATIONS.get(language, {}).get(text)
        or SIDEBAR_TRANSLATIONS.get(language, {}).get(text, text)
    )

# Require authentication before showing student data or app pages.
if not student:
    if not st.session_state.get("_lb_splash_shown"):
        import base64
        logo_data = base64.b64encode(
            (APP_DIR / "lifebridgeai_logo.png").read_bytes()
        ).decode("ascii")
        st.session_state["_lb_splash_shown"] = True
        st.markdown(f"""
        <style>
        .lb-splash {{
            position: fixed;
            inset: 0;
            z-index: 999999;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            background: radial-gradient(ellipse at center, #E7EEE7 0%, #FAFBF9 72%);
            animation: lbSplashOut 2.3s ease forwards;
            pointer-events: none;
        }}
        .lb-splash img {{
            width: min(230px, 55vw);
            height: auto;
            object-fit: contain;
            animation: lbLogoIn 1s ease both;
        }}
        .lb-splash p {{
            color: #506B57;
            font-size: 13px;
            letter-spacing: 4px;
            margin-top: 22px;
            font-weight: 600;
            animation: lbLogoIn 1.2s ease both;
        }}
        @keyframes lbLogoIn {{
            from {{ opacity: 0; transform: translateY(14px) scale(.94); }}
            to {{ opacity: 1; transform: translateY(0) scale(1); }}
        }}
        @keyframes lbSplashOut {{
            0%, 72% {{ opacity: 1; visibility: visible; }}
            100% {{ opacity: 0; visibility: hidden; }}
        }}
        div.lb-hero h1 {{
            color: #26332B !important;
            -webkit-text-fill-color: #26332B !important;
        }}
        </style>
        <div class="lb-splash">
            <img src="data:image/png;base64,{logo_data}" alt="LifeBridgeAI">
            <p>LIFEBRIDGEAI</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("""
<style>
.lb-hero {
    padding: 48px 42px 42px;
    margin: 10px 0 28px;
    border: 1px solid #DCE7DC;
    border-radius: 30px;
    background: radial-gradient(ellipse at 90% 0%, rgba(113,140,120,.16), transparent 45%), linear-gradient(135deg,#F4F8F3,#E7EEE7);
    box-shadow: 0 18px 45px rgba(38,51,43,.09);
    animation: lbEnter .8s ease both;
}
.lb-kicker {
    color: #506B57;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2.5px;
    margin-bottom: 18px;
}
.lb-hero h1 {
    color: #26332B !important;
    -webkit-text-fill-color: #26332B !important;
    font-size: clamp(34px,5vw,54px);
    font-weight: 750;
    letter-spacing: -2px;
    line-height: 1.08;
}
.lb-muted {
    color: #64736A;
    font-size: 16px;
    line-height: 1.7;
    max-width: 570px;
}
.stTextInput input { border-radius: 12px; }
.stFormSubmitButton button {
    border-radius: 12px;
    min-height: 46px;
    font-weight: 650;
}
@keyframes lbEnter {
    from { opacity: 0; transform: translateY(16px); }
    to { opacity: 1; transform: translateY(0); }
}
@media(max-width:640px) {
    .lb-hero { padding: 34px 24px; border-radius: 23px; }
    .lb-hero h1 { letter-spacing: -1px; }
    .lb-muted { font-size: 14px; }
}
</style>
""", unsafe_allow_html=True)
    st.markdown("""
    <div class="lb-hero">
      <div class="lb-kicker">LIFEBRIDGEAI  |  INTELLIGENCE FOR EVERYDAY LIFE</div>
      <h1>One bridge. Two worlds of progress.</h1>
      <div class="lb-muted">
        Sign in to continue learning, or create an account to get started.
      </div>
    </div>
    """, unsafe_allow_html=True)

    login_tab, register_tab = st.tabs(["Log in", "Create account"])

    with login_tab:
        with st.form("account_login_form"):
            login_username = st.text_input("Username")
            login_password = st.text_input(
                "Password", type="password"
            )
            login_submit = st.form_submit_button(
                "Log in", use_container_width=True
            )

        if login_submit:
            if not login_username.strip() or not login_password:
                st.error("Enter your username and password.")
            elif login_account(login_username, login_password):
                st.rerun()
            else:
                st.error("Incorrect username or password.")

    with register_tab:
        with st.form("account_register_form"):
            new_name = st.text_input("Student name")
            new_username = st.text_input("Choose a username")
            new_password = st.text_input(
                "Create password", type="password"
            )
            confirm_password = st.text_input(
                "Confirm password", type="password"
            )
            new_grade = st.selectbox(
                "Class / grade",
                ["Class 8", "Class 9", "Class 10",
                 "Class 11", "Class 12", "Other"],
                index=2,
            )
            new_school = st.text_input("School (optional)")
            new_language = st.selectbox(
                "Preferred language",
                list(SUPPORTED_LANGUAGES),
                format_func=lambda code: SUPPORTED_LANGUAGES[code],
            )
            register_submit = st.form_submit_button(
                "Create my account", use_container_width=True
            )

        if register_submit:
            username = new_username.strip()

            if not new_name.strip():
                st.error("Enter your name.")
            elif not re.fullmatch(r"[A-Za-z0-9_.-]{3,24}", username):
                st.error(
                    "Username must be 3–24 characters using letters, "
                    "numbers, dots, underscores or hyphens."
                )
            elif len(new_password) < 8:
                st.error("Password must contain at least 8 characters.")
            elif new_password != confirm_password:
                st.error("The passwords do not match.")
            else:
                try:
                    create_account(
                        new_name, new_grade, new_school, new_language,
                        username, new_password
                    )
                    st.success("Account created successfully.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error(
                        "That username is already taken. Choose another."
                    )

    st.stop()


# ---------------------------- SIDEBAR ----------------------------

def sidebar_link(label, page, icon_name):
    current = st.session_state.get("page", "Dashboard")
    selected = current == page
    if st.button(
        tr(label),
        key=f"sidebar_nav_{page.lower().replace(' ', '_')}",
        type="primary" if selected else "secondary",
        icon=f":material/{icon_name}:",
        use_container_width=True,
    ):
        set_page(page)
        st.rerun()


with st.sidebar:
    st.image(str(APP_DIR / "lifebridgeai_logo.png"), width=190)
    st.caption(tr("Your learning space"))
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    sidebar_link("Dashboard", "Dashboard", "space_dashboard")

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    sidebar_link("Learning Studio", "Learning Studio", "school")

    st.markdown("<div style='height:14px'></div><div style='font-size:.68rem;font-weight:700;letter-spacing:1.1px;color:#879188;padding:0 10px 7px'>AGROBRIDGE</div>", unsafe_allow_html=True)
    sidebar_link("AgroBridge", "AgroBridge", "eco")

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    sidebar_link("Merycle Chatbot", "Merycle Chatbot", "chat")
    sidebar_link("MeryCle Studio", "MeryCle Studio", "auto_awesome")
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    st.divider()
    sidebar_link("My Profile", "My Profile", "account_circle")
    if student:
        st.markdown(f"<div style='padding:10px 9px 2px;font-weight:650'>{esc(student['name'])}</div>", unsafe_allow_html=True)
        st.caption(f"{student['student_id']} · {esc(student['grade'])}")
    else:
        st.caption(tr("Create a learner profile to save your work."))
    st.caption("Local-first · AI integration paused")

    if st.button(tr("Log out"), key="account_logout",
                 use_container_width=True):
        token = st.session_state.get("_lb_session_token")
        if token:
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            execute("DELETE FROM login_sessions WHERE token_hash=?", (token_hash,))
        cookie_manager.delete("lb_session")
        st.session_state.pop("_lb_session_token", None)
        st.session_state.pop("student_id", None)
        st.rerun()



def require_student():
    if student:
        return True
    st.warning("Create your learner profile first. Your notes, tasks and scores will then be saved on this device.")
    return False


def stat_card(label, value, suffix=""):
    st.markdown(
        f'<div class="lb-stat"><small>{esc(label)}</small><strong>{esc(value)}{esc(suffix)}</strong></div>',
        unsafe_allow_html=True,
    )


def detect_subject(topic):
    t = topic.lower()
    groups = {
        "Chemistry": ["chemical", "chemistry", "atom", "bond", "reaction", "acid", "base", "element", "periodic"],
        "Physics": ["physics", "motion", "force", "energy", "gravity", "electric", "current", "wave", "light"],
        "Mathematics": ["math", "algebra", "equation", "quadratic", "geometry", "trigonometry", "probability"],
        "Biology": ["biology", "cell", "photosynthesis", "respiration", "plant", "animal", "genetics", "ecosystem"],
        "Computer Science": ["python", "programming", "computer", "algorithm", "database", "coding", "network"],
        "History": ["history", "revolution", "empire", "war", "independence", "colonial", "ancient", "mughal"],
    }
    for subject, words in groups.items():
        if any(word in t for word in words):
            return subject
    return "General"


def make_note_pack(topic, chapter, style):
    """Create evidence-based revision notes from supplied text only."""
    subject = detect_subject(topic)
    raw = (chapter or "").replace("\r", "\n")
    raw = re.sub(r"[ \t]+", " ", raw)
    raw = re.sub(r"\n{3,}", "\n\n", raw).strip()
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", raw) if p.strip()]
    sentences = [x.strip() for x in re.split(r"(?<=[.!?।])\s+", re.sub(r"\s+", " ", raw)) if len(x.strip()) > 18]
    limit = 40 if style == "Detailed" else 20 if style == "Exam-focused" else 10
    lines = [f"# {topic} — Revision Notes", "", f"**Subject:** {subject}", f"**Style:** {style}", "",
             "> Built from the material you supplied. This tool organises information; it does not verify facts or add outside facts.", ""]
    if not raw:
        lines += ["## Study outline", "", f"- Define {topic} using your textbook.", "- List the main concepts and explain each one.",
                  "- Add textbook examples, diagrams, formulas and units.", "- Write one real-world application."]
    else:
        # A short extractive overview: use the opening sentences, not invented content.
        lines += ["## Quick overview", ""]
        lines += ["- " + x for x in sentences[:2]] if sentences else ["- Review the key points below."]
        # Preserve clear headings and bullet-style source lines where possible.
        headings, equations, definition_lines = [], [], []
        for line in raw.splitlines():
            item = line.strip().strip("•*- ")
            if not item:
                continue
            if len(item) < 90 and (item.endswith(":") or (item.isupper() and len(item.split()) <= 9)):
                headings.append(item.rstrip(":"))
            if len(item) < 180 and any(sym in item for sym in ["=", "→", "⇌", "↔", "≠", "≤", "≥"]):
                equations.append(item)
            if re.search(r"\b(is defined as|refers to|means|is the process of|are called)\b", item, re.I):
                definition_lines.append(item)
        if headings:
            lines += ["", "## Headings detected", ""] + [f"- {h}" for h in dict.fromkeys(headings)][:15]
        if definition_lines:
            lines += ["", "## Definitions and explanations", ""] + [f"- {x}" for x in dict.fromkeys(definition_lines)][:12]
        lines += ["", "## Key points", ""]
        if sentences:
            lines += [f"- {x}" for x in sentences[:limit]]
        else:
            lines += [f"- {x}" for x in paragraphs[:limit]]
        if equations:
            lines += ["", "## Formulas, symbols and processes", ""] + [f"- `{x}`" for x in dict.fromkeys(equations)][:20]
        # Extract likely subject terms without pretending they are a definitive glossary.
        words = re.findall(r"\b[A-Za-z][A-Za-z-]{4,}\b", raw.lower())
        stop = set("about above after again against also among another because before being between could during each from further have having into its more most other over same should some such than that their them then there these they this those through under until very were what when where which while with would your their using used into".split())
        counts = collections.Counter(w for w in words if w not in stop)
        key_terms = [w for w, _ in counts.most_common(8)]
        if key_terms:
            lines += ["", "## Repeated key terms", "", "- " + ", ".join(key_terms)]
    lines += ["", "## Active recall", "", f"1. Explain {topic} in your own words.",
              "2. Which three ideas are most important?", "3. Explain one definition or process without looking.",
              "4. Which formula, example or diagram should you revise?", "", "## My own additions", "",
              "- Example from class/textbook:", "- Diagram to practise:", "- Doubt to ask my teacher:"]
    return "\n".join(lines), subject



def passage_questions(passage, limit=10):
    """Build answerable multiple-choice questions by masking terms in supplied text."""
    clean = re.sub(r"\s+", " ", (passage or "")).strip()
    sentences = [x.strip(" \t-•") for x in re.split(r"(?<=[.!?।])\s+|\n+", clean) if len(x.strip()) >= 35]
    stop = set("about above after again also among and are because been before being between both but can could does each from have into its more most other our should some such than that the their them then there these they this those through was were what when where which while with would your using used".split())
    candidates = []
    for sentence in sentences:
        words = re.findall(r"[A-Za-z][A-Za-z-]{3,}|[0-9]+(?:\.[0-9]+)?", sentence)
        useful = [w for w in words if w.lower() not in stop and len(w) >= 4]
        if useful:
            # Prefer a meaningful term from the middle/end rather than repeatedly blanking the first word.
            answer = max(useful, key=lambda w: (len(w), w.lower() not in {"which", "when", "where", "because"}))
            if answer.lower() not in stop:
                candidates.append((sentence, answer))
    # Build distractors from other terms in the supplied passage.
    vocab = []
    for sentence in sentences:
        for word in re.findall(r"[A-Za-z][A-Za-z-]{3,}|[0-9]+(?:\.[0-9]+)?", sentence):
            if word.lower() not in stop and word.lower() not in {v.lower() for v in vocab}:
                vocab.append(word)
    questions, seen = [], set()
    for sentence, answer in candidates:
        if answer.lower() in seen:
            continue
        seen.add(answer.lower())
        distractors = [w for w in vocab if w.lower() != answer.lower() and w.lower() not in sentence.lower()]
        # Prefer similar-length terms to avoid obvious answer cues.
        distractors.sort(key=lambda w: abs(len(w) - len(answer)))
        distractors = distractors[:3]
        if len(distractors) < 3:
            continue
        options = [answer] + distractors
        # Deterministic shuffle per question keeps correct positions varied.
        random.Random(answer.lower() + sentence[:12]).shuffle(options)
        masked = re.sub(r"\b" + re.escape(answer) + r"\b", "________", sentence, count=1, flags=re.I)
        questions.append({
            "question": "According to the supplied material, complete the statement:\n\n" + masked,
            "options": options, "answer": answer,
            "explanation": "The supplied text states: " + sentence
        })
        if len(questions) >= limit:
            break
    return questions


def topic_questions(topic, limit=10):
    """Offline starter bank for selected common school topics; no unsupported claims for unknown topics."""
    key = re.sub(r"[^a-z0-9 ]", "", (topic or "").lower()).strip()
    banks = {
        "photosynthesis": [
            ("Which green pigment absorbs light energy for photosynthesis?", ["Chlorophyll", "Haemoglobin", "Melanin", "Keratin"], "Chlorophyll absorbs light energy in plant cells."),
            ("Which gas is taken in by plants during photosynthesis?", ["Carbon dioxide", "Oxygen", "Nitrogen", "Hydrogen"], "Plants use carbon dioxide as a raw material."),
            ("Which gas is released during photosynthesis?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Methane"], "Oxygen is released during the process."),
            ("In which cell structure does photosynthesis mainly occur?", ["Chloroplast", "Mitochondrion", "Nucleus", "Ribosome"], "Chloroplasts contain chlorophyll and are the main site."),
            ("Which two substances are raw materials for photosynthesis?", ["Water and carbon dioxide", "Oxygen and glucose", "Protein and oxygen", "Nitrogen and glucose"], "Water and carbon dioxide are used to make glucose."),
        ],
        "solar system": [
            ("Which star is at the centre of our solar system?", ["The Sun", "Sirius", "Polaris", "Proxima Centauri"], "The Sun is the star at the centre of our solar system."),
            ("Which planet is known for its prominent ring system?", ["Saturn", "Mercury", "Mars", "Venus"], "Saturn has the most prominent visible ring system."),
            ("Which planet is closest to the Sun?", ["Mercury", "Venus", "Earth", "Mars"], "Mercury is the innermost planet."),
            ("Which planet is the largest in our solar system?", ["Jupiter", "Saturn", "Neptune", "Earth"], "Jupiter is the largest planet."),
            ("What keeps planets in orbit around the Sun?", ["Gravity", "Sound", "Magnetism alone", "Friction"], "The Sun's gravitational attraction governs planetary orbits."),
        ],
        "water cycle": [
            ("What is the change from liquid water to water vapour called?", ["Evaporation", "Condensation", "Precipitation", "Collection"], "Evaporation changes liquid water into vapour."),
            ("What happens when water vapour cools and forms tiny droplets?", ["Condensation", "Evaporation", "Infiltration", "Transpiration"], "Condensation forms liquid droplets from water vapour."),
            ("What is water falling from clouds called?", ["Precipitation", "Collection", "Evaporation", "Melting"], "Rain, snow and hail are forms of precipitation."),
            ("Which energy source drives much of the water cycle?", ["The Sun", "The Moon", "Earth's core", "Ocean tides alone"], "Solar energy drives evaporation."),
            ("What is the process by which plants release water vapour?", ["Transpiration", "Condensation", "Freezing", "Precipitation"], "Plants release water vapour through transpiration."),
        ],
        "cell biology": [
            ("What is commonly called the basic structural and functional unit of life?", ["Cell", "Tissue", "Organ", "Organ system"], "The cell is the basic unit of life."),
            ("Which cell structure contains most of the genetic material in a typical plant or animal cell?", ["Nucleus", "Cell wall", "Vacuole", "Cytoplasm"], "The nucleus contains most of the cell's genetic material."),
            ("Which structure controls what enters and leaves a cell?", ["Cell membrane", "Ribosome", "Nucleolus", "Chromosome"], "The cell membrane regulates movement into and out of the cell."),
            ("Which organelle is a major site of aerobic respiration?", ["Mitochondrion", "Chloroplast", "Golgi apparatus", "Vacuole"], "Mitochondria are a major site of aerobic respiration."),
            ("Which structures make proteins in cells?", ["Ribosomes", "Lysosomes", "Vacuoles", "Centrioles"], "Ribosomes are the sites of protein synthesis."),
        ],
        "python": [
            ("Which Python keyword defines a function?", ["def", "class", "return", "import"], "The def keyword begins a function definition."),
            ("Which Python data type stores an ordered, changeable collection?", ["list", "tuple", "str", "bool"], "Lists are ordered and mutable collections."),
            ("Which symbol begins a single-line comment in Python?", ["#", "//", "<!--", "**"], "Python uses # to begin a single-line comment."),
            ("Which built-in function displays output in Python?", ["print()", "input()", "len()", "type()"], "print() writes output to the console."),
            ("What does len() return for a sequence?", ["Number of items", "Memory address", "Data type", "Last item"], "len() returns the number of items in a sequence."),
        ],
    }
    selected = banks.get(key)
    if not selected:
        # Accept common aliases without pretending the app knows every possible subject.
        aliases = {"photosynthesis": "photosynthesis", "solar system": "solar system", "water cycle": "water cycle", "cell": "cell biology", "cells": "cell biology", "python programming": "python"}
        selected = banks.get(aliases.get(key, ""))
    if not selected:
        return []
    result = []
    for question, options, explanation in selected[:limit]:
        result.append({"question": question, "options": options, "answer": options[0], "explanation": explanation})
    return result

def extract_pdf_text(uploaded_file):
    data = io.BytesIO(uploaded_file.getvalue())
    try:
        from pypdf import PdfReader
    except ImportError:
        from PyPDF2 import PdfReader
    reader = PdfReader(data)
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            raise ValueError("This PDF is password-protected. Please upload an unlocked copy.")
    if len(reader.pages) > 100:
        raise ValueError("Please use a PDF with 100 pages or fewer.")
    extracted = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    if not extracted.strip():
        raise ValueError("No selectable text was found. This may be a scanned PDF; try the Picture tab or use a text-based PDF.")
    return extracted[:250000]


def extract_image_text(uploaded_file):
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        raise RuntimeError("Image text extraction needs Pillow and pytesseract. Install them with: python -m pip install pillow pytesseract")
    image = Image.open(io.BytesIO(uploaded_file.getvalue())).convert("RGB")
    if image.width * image.height > 25000000:
        image.thumbnail((5000, 5000))
    try:
        return pytesseract.image_to_string(image, lang="eng").strip()
    except Exception as exc:
        raise RuntimeError("The Tesseract OCR engine is not installed or could not be found. Install Tesseract OCR, then restart LifeBridgeAI. " + str(exc))

# ---------------------------- PAGE: DASHBOARD ----------------------------

page = st.session_state.page

if page in {"Lesson Organizer", "Note Maker", "Quiz Center", "Learning Games", "Calculator", "Translator", "Progress Detector", "Leaderboard"}:
    if st.button("← Back to Learning Studio", key="tool_back_to_learning_studio"):
        set_page("Learning Studio")
        st.rerun()

if page == "Dashboard":
    st.markdown("""
    <style>
    /* Dashboard-only premium visual identity */
    .lb-premium-hero {
        position: relative;
        overflow: hidden;
        padding: 38px 38px 34px;
        margin: 8px 0 30px;
        border-radius: 25px;
        color: #F5F8F3;
        background:
            radial-gradient(ellipse at 88% 8%, rgba(166,202,157,.24), transparent 35%),
            radial-gradient(ellipse at 8% 100%, rgba(113,140,120,.25), transparent 40%),
            linear-gradient(120deg, #173B2B 0%, #244B37 55%, #315B40 100%);
        border: 1px solid rgba(255,255,255,.12);
        box-shadow: 0 16px 38px rgba(30,62,43,.14);
    }
    .lb-premium-hero:after {
        content: "";
        position: absolute;
        width: 230px;
        height: 230px;
        right: -65px;
        bottom: -125px;
        border: 1px solid rgba(235,246,228,.19);
        border-radius: 50%;
        box-shadow: 0 0 0 24px rgba(235,246,228,.035),
                    0 0 0 49px rgba(235,246,228,.025);
    }
    .lb-premium-eyebrow {
        color: #C5D9C2;
        font-size: .75rem;
        letter-spacing: 2.2px;
        font-weight: 750;
        text-transform: uppercase;
    }
    .lb-premium-hero h1 {
        color: #FFFFFF !important;
        font-size: clamp(2.35rem,5vw,3.7rem);
        letter-spacing: -2px;
        line-height: 1.08;
        margin: 15px 0 12px;
        max-width: 720px;
    }
    .lb-premium-hero p {
        color: #D6E3D6;
        font-size: 1.02rem;
        line-height: 1.7;
        max-width: 650px;
        margin: 0;
    }
    .lb-domain-card {
        min-height: 275px;
        padding: 25px 25px 21px;
        border-radius: 21px;
        border: 1px solid #E1E9E1;
        background: linear-gradient(145deg,#FFFFFF 0%,#F4F8F3 100%);
        box-shadow: 0 7px 22px rgba(39,62,44,.045);
        margin: 5px 0 10px;
    }
    .lb-domain-card.agriculture {
        background: linear-gradient(145deg,#F4F8F0 0%,#EAF2E5 100%);
        border-color: #DCE8D5;
    }
    .lb-domain-icon {
        display: inline-flex;
        width: 48px;
        height: 48px;
        align-items: center;
        justify-content: center;
        border-radius: 15px;
        background: #E6EEE5;
        color: #365C40;
        font-size: 25px;
        margin-bottom: 17px;
    }
    .lb-domain-card.agriculture .lb-domain-icon {
        background: #DCEBD5;
        color: #315D36;
    }
    .lb-domain-label {
        font-size: .72rem;
        text-transform: uppercase;
        letter-spacing: 1.6px;
        color: #718477;
        font-weight: 750;
    }
    .lb-domain-card h3 {
        font-size: 1.55rem;
        margin: 5px 0 8px;
        letter-spacing: -.7px;
    }
    .lb-domain-card p {
        color: #657369;
        line-height: 1.65;
        font-size: .91rem;
        min-height: 48px;
    }
    .lb-domain-features {
        color: #506255;
        font-size: .83rem;
        line-height: 1.9;
        padding-top: 8px;
        border-top: 1px solid rgba(95,120,96,.14);
    }
    .lb-section-heading {
        font-size: 1.45rem;
        font-weight: 750;
        letter-spacing: -.7px;
        color: #263B2D;
        margin: 25px 0 3px;
    }
    .lb-section-subtitle {
        color: #7A887E;
        font-size: .9rem;
        margin-bottom: 16px;
    }
    .lb-metric {
        background: linear-gradient(145deg,#FFFFFF,#F7F9F6);
        border: 1px solid #E4EAE3;
        border-radius: 17px;
        padding: 18px 17px;
        min-height: 112px;
        box-shadow: 0 5px 15px rgba(39,62,44,.035);
    }
    .lb-metric-label {
        color: #758278;
        font-size: .78rem;
        font-weight: 600;
    }
    .lb-metric-value {
        color: #294633;
        font-family: Manrope,sans-serif;
        font-weight: 800;
        font-size: 1.9rem;
        letter-spacing: -1px;
        margin-top: 8px;
    }
    .lb-capability {
        border: 1px solid #E3EAE1;
        border-radius: 15px;
        padding: 17px 18px;
        min-height: 108px;
        margin-bottom: 10px;
        background: #FFFFFF;
    }
    .lb-capability strong {
        color: #344D39;
        font-size: .96rem;
    }
    .lb-capability p {
        color: #77847A;
        font-size: .84rem;
        line-height: 1.55;
        margin: 7px 0 0;
    }
    .lb-premium-hero + div { margin-top: 0; }
    @media(max-width:700px) {
        .lb-premium-hero {padding:27px 23px;border-radius:20px}
        .lb-domain-card {min-height:0}
        .lb-premium-hero h1 {letter-spacing:-1.2px}
    }
    
    /* LifeBridgeAI premium motion system */

    /* LifeBridgeAI premium motion system */

    @keyframes lbFadeUp {
        from {
            opacity: 0;
            transform: translateY(18px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    @keyframes lbSoftReveal {
        from { opacity: 0; }
        to { opacity: 1; }
    }

    .lb-premium-hero {
        animation: lbFadeUp .85s cubic-bezier(.2,.75,.25,1) both;
    }

    .lb-domain-card {
        animation: lbFadeUp .75s cubic-bezier(.2,.75,.25,1) .12s both;
        transition:
            transform .35s cubic-bezier(.2,.75,.25,1),
            box-shadow .35s ease,
            border-color .35s ease;
        will-change: transform;
    }

    .lb-domain-card.agriculture {
        animation-delay: .22s;
    }

    .lb-domain-card:hover {
        transform: translateY(-6px);
        box-shadow: 0 17px 35px rgba(35,65,43,.12);
        border-color: #C7D8C6;
    }

    .lb-domain-icon {
        transition: transform .4s cubic-bezier(.2,.75,.25,1),
                    background .3s ease;
    }

    .lb-domain-card:hover .lb-domain-icon {
        transform: scale(1.08) rotate(-4deg);
    }

    .lb-metric {
        animation: lbFadeUp .65s cubic-bezier(.2,.75,.25,1) both;
        transition:
            transform .3s ease,
            box-shadow .3s ease,
            border-color .3s ease;
    }

    .lb-metric:hover {
        transform: translateY(-4px);
        box-shadow: 0 12px 25px rgba(35,65,43,.09);
        border-color: #C9D9C8;
    }

    .lb-capability {
        animation: lbSoftReveal .65s ease both;
        transition:
            transform .3s ease,
            box-shadow .3s ease,
            border-color .3s ease;
    }

    .lb-capability:hover {
        transform: translateY(-3px);
        box-shadow: 0 9px 20px rgba(35,65,43,.07);
        border-color: #C9D9C8;
    }

    /* Dashboard buttons only */
    .stMain .stButton > button {
        transition:
            transform .22s ease,
            box-shadow .22s ease,
            background-color .22s ease,
            border-color .22s ease;
    }

    .stMain .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 15px rgba(45,83,53,.13);
    }

    .stMain .stButton > button:active {
        transform: scale(.985);
        box-shadow: none;
    }

    @media (prefers-reduced-motion: reduce) {
        .lb-premium-hero,
        .lb-domain-card,
        .lb-metric,
        .lb-capability {
            animation: none !important;
            transition: none !important;
        }

        .lb-domain-card:hover,
        .lb-metric:hover,
        .lb-capability:hover,
        .lb-domain-card:hover .lb-domain-icon,
        .stMain .stButton > button:hover,
        .stMain .stButton > button:active {
            transform: none !important;
        }
    }


    /* LIFEBRIDGE_GLASS_3D_V1 */

    .lb-premium-hero {
        isolation: isolate;
        border: 1px solid rgba(255,255,255,.24);
        background:
            radial-gradient(ellipse at 82% 12%, rgba(218,239,210,.22), transparent 34%),
            linear-gradient(135deg, rgba(23,59,43,.97), rgba(49,91,64,.94));
        box-shadow:
            0 2px 3px rgba(255,255,255,.13) inset,
            0 -1px 2px rgba(12,35,23,.22) inset,
            0 18px 42px rgba(30,62,43,.17);
        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
    }

    .lb-premium-hero:before {
        content: "";
        position: absolute;
        inset: 0;
        z-index: -1;
        pointer-events: none;
        border-radius: inherit;
        background: linear-gradient(
            125deg,
            rgba(255,255,255,.13),
            transparent 38%,
            transparent 72%,
            rgba(255,255,255,.045)
        );
    }

    .lb-domain-card,
    .lb-metric,
    .lb-capability {
        position: relative;
        overflow: hidden;
        border: 1px solid rgba(255,255,255,.88);
        background:
            linear-gradient(145deg, rgba(255,255,255,.94), rgba(244,248,243,.82));
        box-shadow:
            0 1px 2px rgba(255,255,255,.95) inset,
            0 -1px 2px rgba(96,120,99,.055) inset,
            0 5px 12px rgba(39,62,44,.045),
            0 15px 32px rgba(39,62,44,.045);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
    }

    .lb-domain-card:before,
    .lb-metric:before,
    .lb-capability:before {
        content: "";
        position: absolute;
        inset: 0;
        pointer-events: none;
        border-radius: inherit;
        background: linear-gradient(
            135deg,
            rgba(255,255,255,.58),
            transparent 38%,
            transparent 75%,
            rgba(113,140,120,.035)
        );
    }

    .lb-domain-card.agriculture {
        background:
            linear-gradient(145deg, rgba(247,250,243,.97), rgba(231,241,226,.88));
        border-color: rgba(214,229,207,.95);
    }

    .lb-domain-card:hover {
        transform: translateY(-7px);
        border-color: #C4D8C2;
        box-shadow:
            0 2px 3px rgba(255,255,255,.95) inset,
            0 9px 18px rgba(39,62,44,.075),
            0 22px 42px rgba(39,62,44,.105);
    }

    .lb-metric:hover,
    .lb-capability:hover {
        transform: translateY(-4px);
        border-color: #C9DCC8;
        box-shadow:
            0 2px 3px rgba(255,255,255,.95) inset,
            0 9px 18px rgba(39,62,44,.07),
            0 18px 32px rgba(39,62,44,.075);
    }

    .lb-domain-icon {
        border: 1px solid rgba(255,255,255,.85);
        box-shadow:
            0 2px 4px rgba(255,255,255,.8) inset,
            0 -2px 4px rgba(65,98,68,.07) inset,
            0 5px 12px rgba(50,82,55,.08);
    }

    .stMain .stButton > button {
        position: relative;
        overflow: hidden;
        border: 1px solid rgba(255,255,255,.36);
        border-radius: 12px;
        background: linear-gradient(180deg, #829B87 0%, #718C78 48%, #607B67 100%);
        color: #FFFFFF;
        font-weight: 700;
        letter-spacing: .1px;
        box-shadow:
            0 1px 0 rgba(255,255,255,.36) inset,
            0 -2px 0 rgba(42,70,48,.20) inset,
            0 3px 0 #506B57,
            0 6px 13px rgba(45,83,53,.13);
        transition:
            transform .2s cubic-bezier(.2,.75,.25,1),
            box-shadow .2s ease,
            filter .2s ease;
    }

    .stMain .stButton > button:hover {
        filter: brightness(1.045);
        transform: translateY(-2px);
        box-shadow:
            0 1px 0 rgba(255,255,255,.42) inset,
            0 -2px 0 rgba(42,70,48,.16) inset,
            0 4px 0 #506B57,
            0 10px 20px rgba(45,83,53,.17);
    }

    .stMain .stButton > button:active {
        filter: brightness(.98);
        transform: translateY(2px);
        box-shadow:
            0 1px 2px rgba(42,70,48,.15) inset,
            0 1px 0 #506B57,
            0 2px 5px rgba(45,83,53,.10);
    }

    @media (max-width: 700px) {
        .lb-domain-card,
        .lb-metric,
        .lb-capability {
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
        }

        .stMain .stButton > button {
            min-height: 2.7rem;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        .lb-domain-card,
        .lb-metric,
        .lb-capability,
        .stMain .stButton > button {
            transition: none !important;
        }
    }

    /* END LIFEBRIDGE_GLASS_3D_V1 */


    /* LIFEBRIDGE_TODAYS_FOCUS_GLASS_V1 */

    .st-key-lb-todays-focus {
        position: relative;
        padding: 22px 24px 18px;
        margin: 12px 0 28px;
        border: 1px solid rgba(255,255,255,.92);
        border-radius: 22px;
        background:
            linear-gradient(145deg,
                rgba(255,255,255,.96),
                rgba(244,248,243,.88));
        box-shadow:
            0 1px 1px rgba(255,255,255,.95) inset,
            0 -1px 2px rgba(94,119,98,.045) inset,
            0 10px 28px rgba(39,62,44,.055);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
    }

    .st-key-lb-todays-focus .lb-section-heading {
        margin-top: 0;
        color: #263B2D;
        letter-spacing: -.8px;
    }

    .st-key-lb-todays-focus .lb-section-subtitle {
        margin-bottom: 20px;
    }

    .st-key-lb-todays-focus input,
    .st-key-lb-todays-focus [data-baseweb="select"] > div {
        border-radius: 12px !important;
        border-color: #DCE6DC !important;
        background: rgba(255,255,255,.88) !important;
        box-shadow: 0 1px 2px rgba(35,65,43,.025);
    }

    .st-key-lb-todays-focus input:focus {
        border-color: #91A995 !important;
        box-shadow: 0 0 0 3px rgba(113,140,120,.12) !important;
    }

    .st-key-lb-todays-focus .stFormSubmitButton > button,
    .st-key-lb-todays-focus .stButton > button {
        min-height: 2.65rem;
        border: 1px solid rgba(255,255,255,.62);
        border-radius: 12px;
        color: #FFFFFF;
        background: linear-gradient(180deg,#829B86 0%,#6F8974 100%);
        box-shadow:
            0 1px 0 rgba(255,255,255,.28) inset,
            0 3px 8px rgba(49,79,54,.10);
        font-weight: 650;
        letter-spacing: .05px;
        transition: transform .18s ease, box-shadow .18s ease,
                    filter .18s ease;
    }

    .st-key-lb-todays-focus .stFormSubmitButton > button:hover,
    .st-key-lb-todays-focus .stButton > button:hover {
        filter: brightness(1.035);
        transform: translateY(-1px);
        box-shadow:
            0 1px 0 rgba(255,255,255,.34) inset,
            0 5px 12px rgba(49,79,54,.13);
    }

    .st-key-lb-todays-focus .stFormSubmitButton > button:active,
    .st-key-lb-todays-focus .stButton > button:active {
        transform: scale(.985);
        box-shadow: 0 1px 3px rgba(49,79,54,.10) inset;
    }

    /* Refined dashboard-wide button finish; sidebar remains untouched. */
    .stMain .stButton > button {
        border-radius: 12px;
        box-shadow:
            0 1px 0 rgba(255,255,255,.24) inset,
            0 2px 6px rgba(39,62,44,.07);
        transition: transform .18s ease, box-shadow .18s ease,
                    filter .18s ease;
    }

    .stMain .stButton > button:hover {
        transform: translateY(-1px);
        filter: brightness(1.035);
        box-shadow:
            0 1px 0 rgba(255,255,255,.3) inset,
            0 5px 12px rgba(39,62,44,.10);
    }

    .stMain .stButton > button:active {
        transform: scale(.985);
        box-shadow: 0 1px 3px rgba(39,62,44,.10) inset;
    }

    @media(max-width:700px) {
        .st-key-lb-todays-focus {
            padding: 17px 15px 14px;
            border-radius: 18px;
        }
    }

    @media(prefers-reduced-motion:reduce) {
        .st-key-lb-todays-focus *,
        .stMain .stButton > button {
            transition: none !important;
        }
    }


    /* LIFEBRIDGE_EMERALD_BUTTONS_V1 */

    .stMain .stButton > button,
    .stMain .stFormSubmitButton > button,
    .st-key-lb-todays-focus .stButton > button,
    .st-key-lb-todays-focus .stFormSubmitButton > button {
        position: relative;
        isolation: isolate;
        overflow: hidden;
        min-height: 2.75rem;
        border: 1px solid rgba(177,255,216,.66) !important;
        border-radius: 15px !important;
        color: #F2FFF8 !important;

        background:
            radial-gradient(120% 100% at 12% 0%,
                rgba(190,255,222,.48), transparent 43%),
            radial-gradient(90% 120% at 100% 100%,
                rgba(0,255,145,.20), transparent 58%),
            linear-gradient(145deg,
                rgba(31,151,99,.76),
                rgba(5,91,60,.79) 48%,
                rgba(3,55,40,.84)) !important;

        -webkit-backdrop-filter: blur(18px) saturate(165%);
        backdrop-filter: blur(18px) saturate(165%);

        box-shadow:
            0 1px 1px rgba(255,255,255,.55) inset,
            0 -1px 2px rgba(0,25,15,.24) inset,
            0 0 0 1px rgba(45,235,144,.17),
            0 5px 12px rgba(0,76,46,.15),
            0 12px 24px rgba(16,112,68,.12),
            0 0 17px rgba(35,230,132,.19);

        font-weight: 700 !important;
        letter-spacing: .08px;
        text-shadow: 0 1px 2px rgba(0,30,17,.35);

        transition:
            transform .25s cubic-bezier(.2,.75,.25,1),
            box-shadow .25s ease,
            filter .25s ease;
    }

    /* Broad, soft liquid-glass reflection */
    .stMain .stButton > button::before,
    .stMain .stFormSubmitButton > button::before {
        content: "";
        position: absolute;
        z-index: 0;
        inset: 0;
        pointer-events: none;
        border-radius: inherit;
        background:
            linear-gradient(112deg,
                rgba(255,255,255,.31) 0%,
                rgba(255,255,255,.12) 17%,
                transparent 39%,
                transparent 72%,
                rgba(167,255,210,.10) 100%),
            linear-gradient(180deg,
                rgba(255,255,255,.17),
                transparent 43%);
        opacity: .95;
    }

    /* Fine inner glass rim */
    .stMain .stButton > button::after,
    .stMain .stFormSubmitButton > button::after {
        content: "";
        position: absolute;
        z-index: 0;
        pointer-events: none;
        inset: 1px;
        border-radius: 13px;
        border: 1px solid rgba(220,255,235,.19);
        box-shadow:
            0 1px 2px rgba(255,255,255,.20) inset,
            0 -1px 2px rgba(0,30,18,.12) inset;
    }

    .stMain .stButton > button > div,
    .stMain .stFormSubmitButton > button > div {
        position: relative;
        z-index: 1;
    }

    .stMain .stButton > button:hover,
    .stMain .stFormSubmitButton > button:hover,
    .st-key-lb-todays-focus .stButton > button:hover,
    .st-key-lb-todays-focus .stFormSubmitButton > button:hover {
        border-color: rgba(202,255,226,.92) !important;
        filter: brightness(1.10) saturate(1.12);
        transform: translateY(-2px);
        box-shadow:
            0 1px 2px rgba(255,255,255,.68) inset,
            0 -1px 2px rgba(0,25,15,.19) inset,
            0 0 0 1px rgba(50,255,155,.28),
            0 7px 16px rgba(0,90,52,.20),
            0 14px 27px rgba(16,130,77,.16),
            0 0 24px rgba(35,245,139,.31);
    }

    .stMain .stButton > button:active,
    .stMain .stFormSubmitButton > button:active,
    .st-key-lb-todays-focus .stButton > button:active,
    .st-key-lb-todays-focus .stFormSubmitButton > button:active {
        transform: translateY(1px) scale(.99);
        filter: brightness(.97);
        box-shadow:
            0 2px 5px rgba(0,30,18,.20) inset,
            0 0 0 1px rgba(50,255,155,.15),
            0 2px 6px rgba(0,70,42,.12);
    }

    .stMain .stButton > button:focus-visible,
    .stMain .stFormSubmitButton > button:focus-visible {
        outline: 3px solid rgba(35,205,123,.30) !important;
        outline-offset: 3px;
    }

    @media (max-width: 700px) {
        .stMain .stButton > button,
        .stMain .stFormSubmitButton > button {
            min-height: 2.8rem;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        .stMain .stButton > button,
        .stMain .stFormSubmitButton > button {
            transition: none !important;
        }
    }

    /* END LIFEBRIDGE_EMERALD_BUTTONS_V1 */
    </style>
    """, unsafe_allow_html=True)

    st.markdown(f"""
    <div class="lb-premium-hero">
      <div class="lb-premium-eyebrow">{tr("LIFEBRIDGEAI &nbsp; / &nbsp; INTELLIGENCE FOR EVERYDAY PROGRESS")}</div>
      <h1>{tr("Ideas into action.<br>Knowledge into impact.")}</h1>
      <p>{tr("One connected platform for learning, discovery and smarter agricultural awareness.")}</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(f'<div class="lb-section-heading">{tr("Explore your world")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="lb-section-subtitle">{tr("Two meaningful domains. One place to move forward.")}</div>', unsafe_allow_html=True)

    edu_col, agro_col = st.columns(2, gap="large")

    with edu_col:
        st.markdown(f"""
        <div class="lb-domain-card">
          <div class="lb-domain-icon">✳</div>
          <div class="lb-domain-label">{tr("Knowledge · Skills · Progress")}</div>
          <h3>{tr("Education")}</h3>
          <p>{tr("A focused space to understand concepts, practise skills and build lasting knowledge.")}</p>
          <div class="lb-domain-features">
            {tr("Guided lessons &nbsp; · &nbsp; Revision notes<br>Quizzes &nbsp; · &nbsp; Learning games &nbsp; · &nbsp; Progress")}
          </div>
        </div>
        """, unsafe_allow_html=True)
        if st.button(tr("Enter Learning Studio") + "  ?", key="dashboard_open_education", use_container_width=True):
            set_page("Learning Studio")
            st.rerun()

    with agro_col:
        st.markdown(f"""
        <div class="lb-domain-card agriculture">
          <div class="lb-domain-icon">❋</div>
          <div class="lb-domain-label">{tr("Nature · Technology · Awareness")}</div>
          <h3>{tr("Agriculture")}</h3>
          <p>{tr("Bring intelligent technology closer to crop observations and practical care awareness.")}</p>
          <div class="lb-domain-features">
            {tr("Leaf observations &nbsp; · &nbsp; Health reports<br>Crop monitoring &nbsp; · &nbsp; Care guidance")}
          </div>
        </div>
        """, unsafe_allow_html=True)
        if st.button(tr("Enter AgroBridge") + "  ?", key="dashboard_open_agriculture", use_container_width=True):
            set_page("AgroBridge")
            st.rerun()

    st.markdown(f'<div class="lb-section-heading">{tr("Your learning overview")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="lb-section-subtitle">{tr("A snapshot of your learning activity and progress.")}</div>', unsafe_allow_html=True)

    if not student:
        st.markdown(
            f'<div class="lb-card"><b>{tr("Welcome to LifeBridgeAI")}</b>'
            f'<p class="lb-muted">{tr("Create a learner profile to save notes, tasks, quizzes and learning progress. You can explore AgroBridge without creating a profile.")}</p></div>',
            unsafe_allow_html=True,
        )
        with st.form("create_profile_dashboard"):
            name = st.text_input(tr("Student name"))
            grade = st.selectbox(tr("Class / grade"), ["Class 8", "Class 9", "Class 10", "Class 11", "Class 12", "Other"])
            school = st.text_input(tr("School (optional)"))
            language = st.selectbox(
                tr("Preferred language"),
                list(SUPPORTED_LANGUAGES),
                format_func=lambda code: SUPPORTED_LANGUAGES[code],
            )
            submitted = st.form_submit_button(tr("Create my profile"))
        if submitted:
            if not name.strip():
                st.error(tr("Please enter your name."))
            else:
                create_student(name, grade, school, language)
                st.rerun()
    else:
        tasks = query_all(
            "SELECT * FROM tasks WHERE student_id=? ORDER BY completed,due_date,id DESC",
            (student["student_id"],),
        )
        notes_count = query_all(
            "SELECT COUNT(*) n FROM notes WHERE student_id=?",
            (student["student_id"],),
        )[0]["n"]
        attempts = query_all(
            "SELECT * FROM attempts WHERE student_id=? ORDER BY attempted_at DESC",
            (student["student_id"],),
        )
        total_score = sum(r["score"] for r in attempts)
        total_q = sum(r["total"] for r in attempts)
        done = sum(r["completed"] for r in tasks)

        metric_values = [
            (tr("TASKS COMPLETED"), done),
            (tr("SAVED NOTES"), notes_count),
            (tr("QUIZ ATTEMPTS"), len(attempts)),
            (tr("QUIZ ACCURACY"), f"{round(100 * total_score / total_q) if total_q else 0}%"),
        ]
        metric_cols = st.columns(4, gap="medium")
        for metric_col, (metric_label, metric_value) in zip(metric_cols, metric_values):
            with metric_col:
                st.markdown(
                    f'<div class="lb-metric"><div class="lb-metric-label">{metric_label}</div>'
                    f'<div class="lb-metric-value">{esc(metric_value)}</div></div>',
                    unsafe_allow_html=True,
                )

        with st.container(key="lb-todays-focus"):
            st.markdown(f'<div class="lb-section-heading">{tr("Today\'s focus")}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="lb-section-subtitle">{tr("Small steps, consistent progress.")}</div>', unsafe_allow_html=True)

            with st.form("quick_task"):
                c1, c2 = st.columns([3, 1])
                with c1:
                    task_title = st.text_input(tr("Add a study task"), placeholder=tr("e.g. Revise chemical reactions"))
                with c2:
                    task_subject = st.selectbox(
                        tr("Subject"),
                        ["General", "Science", "Mathematics", "Social Science", "English", "Computer"],
                    )
                if st.form_submit_button(tr("Add task")):
                    if task_title.strip():
                        execute(
                            "INSERT INTO tasks(student_id,title,subject,due_date,created_at) VALUES(?,?,?,?,?)",
                            (student["student_id"], task_title.strip(), task_subject, date.today().isoformat(), now_text()),
                        )
                        st.success(tr("Task added."))
                        st.rerun()
                    else:
                        st.warning(tr("Enter a task title."))

            if tasks:
                for task in tasks[:8]:
                    col_a, col_b = st.columns([5, 1])
                    col_a.write(
                        (tr("Done: ") if task["completed"] else tr("Pending: "))
                        + task["title"] + f" | {task['subject']}"
                    )
                    if not task["completed"] and col_b.button(tr("Done"), key=f"dash_done_{task['id']}"):
                        execute(
                            "UPDATE tasks SET completed=1 WHERE id=? AND student_id=?",
                            (task["id"], student["student_id"]),
                        )
                        st.rerun()
            else:
                st.caption(tr("No tasks yet. Add your first study task above."))

        st.markdown(f'<div class="lb-section-heading">{tr("Continue learning")}</div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        if c1.button(tr("Organise a lesson"), key="dashboard_lesson", use_container_width=True):
            set_page("Lesson Organizer")
            st.rerun()
        if c2.button(tr("Make revision notes"), key="dashboard_notes", use_container_width=True):
            set_page("Note Maker")
            st.rerun()
        if c3.button(tr("Start a quiz"), key="dashboard_quiz", use_container_width=True):
            set_page("Quiz Center")
            st.rerun()

    st.markdown(f'<div class="lb-section-heading">{tr("Agriculture at a glance")}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="lb-section-subtitle">{tr("Explore the tools available in your AgroBridge workspace.")}</div>', unsafe_allow_html=True)

    ag1, ag2 = st.columns(2, gap="medium")
    with ag1:
        st.markdown(f"""
        <div class="lb-capability">
          <strong>{tr("Leaf Disease Analysis")}</strong>
          <p>{tr("Record crop symptoms and receive an AI-assisted educational assessment.")}</p>
        </div>
        <div class="lb-capability">
          <strong>{tr("Crop Health Reports")}</strong>
          <p>{tr("Review the latest assessment available in your current session.")}</p>
        </div>
        """, unsafe_allow_html=True)
    with ag2:
        st.markdown(f"""
        <div class="lb-capability">
          <strong>{tr("Crop Monitoring")}</strong>
          <p>{tr("Record growth-stage and field observations during your session.")}</p>
        </div>
        <div class="lb-capability">
          <strong>{tr("Treatment Guidance")}</strong>
          <p>{tr("Explore general crop-care practices and when to consult an expert.")}</p>
        </div>
        """, unsafe_allow_html=True)

    st.caption(tr("Report history and monitoring history are not yet stored permanently."))

    if st.button(tr("Open AgroBridge workspace") + "  ?", key="dashboard_agro_footer", use_container_width=True):
        set_page("AgroBridge")
        st.rerun()
elif page == "Learning Studio":
    learning_studio_html = """
    <style>
    .ls-hero {
        position: relative;
        overflow: hidden;
        padding: 36px 34px;
        margin: 4px 0 30px;
        border-radius: 23px;
        color: #f7faf5;
        background: linear-gradient(120deg, #173d32, #245443 58%, #315f4d);
        animation: lsFadeUp .65s ease both;
    }
    .ls-hero:before {
        content: "";
        z-index: 0;
        position: absolute;
        width: 260px;
        height: 260px;
        right: -75px;
        top: -135px;
        border-radius: 50%;
        background: rgba(220,239,218,.10);
        box-shadow: 0 0 0 38px rgba(220,239,218,.035),
                    0 0 0 76px rgba(220,239,218,.025);
    }
    .ls-hero > * {
        position: relative;
        z-index: 1;
    }
    .ls-eyebrow {
        color: #c5dfc9;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin-bottom: 12px;
    }
    .ls-hero h2 {
        color: white !important;
        -webkit-text-fill-color: white;
        font-family: 'Manrope', sans-serif;
        font-size: clamp(27px, 4vw, 39px);
        font-weight: 800;
        letter-spacing: -1.3px;
        line-height: 1.15;
        margin: 0 0 12px;
    }
    .ls-hero p {
        color: #e0ebe2;
        font-size: 14px;
        line-height: 1.7;
        max-width: 590px;
        margin: 0;
    }
    .ls-section-label {
        color: #688477;
        font-size: 11px;
        font-weight: 750;
        letter-spacing: 1.8px;
        text-transform: uppercase;
        margin: 0 0 5px 2px;
    }
    .ls-section-heading {
        color: #203b30;
        font-family: 'Manrope', sans-serif;
        font-size: 23px;
        font-weight: 800;
        margin: 0 0 5px 2px;
    }
    .ls-section-subtitle {
        color: #78867e;
        font-size: 13px;
        margin: 0 0 19px 2px;
    }
    .ls-tool-card {
        min-height: 145px;
        padding: 19px 19px 15px;
        margin: 0 0 8px;
        border: 1px solid #e5ebe5;
        border-radius: 17px;
        background: white;
        transition: transform .24s ease, box-shadow .24s ease,
                    border-color .24s ease;
        animation: lsFadeUp .55s ease both;
    }
    .ls-tool-card:hover {
        transform: translateY(-4px);
        border-color: #b8cdbd;
        box-shadow: 0 12px 28px rgba(35,75,54,.09);
    }
    .ls-tool-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 13px;
    }
    .ls-tool-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 42px;
        height: 42px;
        border-radius: 13px;
        color: #315c47;
        background: #edf4ed;
        font-size: 23px;
        transition: transform .24s ease, background .24s ease;
    }
    .ls-tool-card:hover .ls-tool-icon {
        transform: scale(1.08) rotate(-4deg);
        background: #e1eee2;
    }
    .ls-tool-number {
        color: #a2b1a7;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
    }
    .ls-tool-card h3 {
        color: #263d31;
        font-family: 'Manrope', sans-serif;
        font-size: 17px;
        font-weight: 750;
        margin: 0 0 5px;
    }
    .ls-tool-card p {
        color: #78847c;
        font-size: 12px;
        line-height: 1.55;
        margin: 0;
    }
    div[class*="st-key-learning_studio_open_"] button {
        border-radius: 11px;
        border: 1px solid #dce7dd;
        color: #315c47;
        background: #f5f8f4;
        font-weight: 650;
        transition: background .2s ease, transform .2s ease;
    }
    div[class*="st-key-learning_studio_open_"] button:hover {
        color: white;
        background: #315c47;
        border-color: #315c47;
        transform: translateY(-1px);
    }
    .ls-tool-card {
        position: relative;
        overflow: hidden;
        min-height: 168px;
        padding: 21px 21px 18px;
        border: 1px solid #e4ebe4;
        border-radius: 20px;
        background: linear-gradient(145deg, #ffffff 0%, #f7faf6 100%);
        box-shadow: 0 4px 15px rgba(34, 66, 46, .045);
        transition: transform .26s ease, box-shadow .26s ease, border-color .26s ease;
    }
    .ls-tool-card:before {
        content: "";
        position: absolute;
        top: 0;
        left: 21px;
        width: 43px;
        height: 3px;
        border-radius: 0 0 5px 5px;
        background: #6b9877;
    }
    .ls-tool-card:after {
        content: "";
        position: absolute;
        width: 145px;
        height: 145px;
        right: -75px;
        top: -82px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(112, 151, 119, .10), transparent 70%);
        pointer-events: none;
    }
    .ls-tool-card > * { position: relative; z-index: 1; }
    .ls-tool-card:hover {
        transform: translateY(-5px);
        border-color: #c8d8ca;
        box-shadow: 0 15px 32px rgba(35, 75, 54, .11);
    }
    .ls-tool-top { margin-bottom: 17px; }
    .ls-tool-icon {
        width: 49px;
        height: 49px;
        border-radius: 16px;
        font-size: 25px;
        box-shadow: inset 0 1px 0 rgba(255,255,255,.8), 0 4px 10px rgba(40,70,48,.06);
        transition: transform .26s ease, box-shadow .26s ease;
    }
    .ls-tool-card:hover .ls-tool-icon {
        transform: translateY(-2px) scale(1.07) rotate(-3deg);
        box-shadow: 0 7px 15px rgba(40,70,48,.12);
    }
    .ls-tool-number {
        padding: 6px 9px;
        border-radius: 20px;
        background: #f0f4ef;
        color: #809187;
        font-size: 10px;
    }
    .ls-tool-card h3 { font-size: 18px; letter-spacing: -.35px; margin-bottom: 6px; }
    .ls-tool-card p { font-size: 12.5px; line-height: 1.6; }
    .ls-tool-card-1:before { background: #639b72; }
    .ls-tool-card-1 .ls-tool-icon { background: linear-gradient(135deg,#e8f4e9,#d5ead8); }
    .ls-tool-card-2:before { background: #8585bd; }
    .ls-tool-card-2 .ls-tool-icon { background: linear-gradient(135deg,#efedfa,#dedcf4); }
    .ls-tool-card-3:before { background: #c89a4f; }
    .ls-tool-card-3 .ls-tool-icon { background: linear-gradient(135deg,#fbf2df,#f3e4c3); }
    .ls-tool-card-4:before { background: #6395b8; }
    .ls-tool-card-4 .ls-tool-icon { background: linear-gradient(135deg,#e5f1f8,#d1e5f2); }
    .ls-tool-card-5:before { background: #55a09a; }
    .ls-tool-card-5 .ls-tool-icon { background: linear-gradient(135deg,#e2f3f0,#cce9e4); }
    .ls-tool-card-6:before { background: #d08069; }
    .ls-tool-card-6 .ls-tool-icon { background: linear-gradient(135deg,#faece7,#f3d9d0); }
    .ls-tool-card-7:before { background: #6e9c83; }
    .ls-tool-card-7 .ls-tool-icon { background: linear-gradient(135deg,#e7f2eb,#d3e7da); }
    .ls-tool-card-8:before { background: #b18b51; }
    .ls-tool-card-8 .ls-tool-icon { background: linear-gradient(135deg,#f6f0e3,#eae0c9); }
    @media (prefers-reduced-motion: reduce) {
        .ls-tool-card, .ls-tool-icon { transition: none !important; }
    }
    @keyframes lsFadeUp {
        from { opacity: 0; transform: translateY(13px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @media (prefers-reduced-motion: reduce) {
        .ls-hero, .ls-tool-card { animation: none !important; }
        .ls-tool-card, .ls-tool-icon,
        div[class*="st-key-learning_studio_open_"] button {
            transition: none !important;
        }
    }

    /* LIFEBRIDGE_LEARNING_STUDIO_LIQUID_EMERALD_V1 */

    div[class*="st-key-learning_studio_open_"] button {
        position: relative !important;
        isolation: isolate;
        overflow: hidden;
        min-height: 2.75rem;
        border: 1px solid rgba(177,255,216,.66) !important;
        border-radius: 15px !important;
        color: #F2FFF8 !important;

        background:
            radial-gradient(120% 100% at 12% 0%,
                rgba(190,255,222,.48), transparent 43%),
            radial-gradient(90% 120% at 100% 100%,
                rgba(0,255,145,.20), transparent 58%),
            linear-gradient(145deg,
                rgba(31,151,99,.76),
                rgba(5,91,60,.79) 48%,
                rgba(3,55,40,.84)) !important;

        -webkit-backdrop-filter: blur(18px) saturate(165%);
        backdrop-filter: blur(18px) saturate(165%);

        box-shadow:
            0 1px 1px rgba(255,255,255,.55) inset,
            0 -1px 2px rgba(0,25,15,.24) inset,
            0 0 0 1px rgba(45,235,144,.17),
            0 5px 12px rgba(0,76,46,.15),
            0 12px 24px rgba(16,112,68,.12),
            0 0 17px rgba(35,230,132,.19) !important;

        font-weight: 700 !important;
        letter-spacing: .08px;
        text-shadow: 0 1px 2px rgba(0,30,17,.35);

        transition:
            transform .25s cubic-bezier(.2,.75,.25,1),
            box-shadow .25s ease,
            filter .25s ease,
            border-color .25s ease;
    }

    div[class*="st-key-learning_studio_open_"] button::before {
        content: "";
        position: absolute;
        z-index: 0;
        inset: 0;
        pointer-events: none;
        border-radius: inherit;
        background:
            linear-gradient(112deg,
                rgba(255,255,255,.31) 0%,
                rgba(255,255,255,.12) 17%,
                transparent 39%,
                transparent 72%,
                rgba(167,255,210,.10) 100%),
            linear-gradient(180deg,
                rgba(255,255,255,.17),
                transparent 43%);
    }

    div[class*="st-key-learning_studio_open_"] button::after {
        content: "";
        position: absolute;
        z-index: 0;
        pointer-events: none;
        inset: 1px;
        border-radius: 13px;
        border: 1px solid rgba(220,255,235,.19);
        box-shadow:
            0 1px 2px rgba(255,255,255,.20) inset,
            0 -1px 2px rgba(0,30,18,.12) inset;
    }

    div[class*="st-key-learning_studio_open_"] button > div {
        position: relative;
        z-index: 1;
    }

    div[class*="st-key-learning_studio_open_"] button:hover {
        color: #FFFFFF !important;
        border-color: rgba(202,255,226,.92) !important;
        background:
            radial-gradient(120% 100% at 12% 0%,
                rgba(190,255,222,.48), transparent 43%),
            radial-gradient(90% 120% at 100% 100%,
                rgba(0,255,145,.20), transparent 58%),
            linear-gradient(145deg,
                rgba(31,151,99,.76),
                rgba(5,91,60,.79) 48%,
                rgba(3,55,40,.84)) !important;
        filter: brightness(1.10) saturate(1.12);
        transform: translateY(-2px);
        box-shadow:
            0 1px 2px rgba(255,255,255,.68) inset,
            0 -1px 2px rgba(0,25,15,.19) inset,
            0 0 0 1px rgba(50,255,155,.28),
            0 7px 16px rgba(0,90,52,.20),
            0 14px 27px rgba(16,130,77,.16),
            0 0 24px rgba(35,245,139,.31) !important;
    }

    div[class*="st-key-learning_studio_open_"] button:active {
        transform: translateY(1px) scale(.99);
        filter: brightness(.97);
        box-shadow:
            0 2px 5px rgba(0,30,18,.20) inset,
            0 0 0 1px rgba(50,255,155,.15),
            0 2px 6px rgba(0,70,42,.12) !important;
    }

    div[class*="st-key-learning_studio_open_"] button:focus-visible {
        outline: 3px solid rgba(35,205,123,.30) !important;
        outline-offset: 3px;
    }

    @media (prefers-reduced-motion: reduce) {
        div[class*="st-key-learning_studio_open_"] button {
            transition: none !important;
        }
    }

    /* END LIFEBRIDGE_LEARNING_STUDIO_LIQUID_EMERALD_V1 */

    </style>
    <div class="ls-hero">
        <div class="ls-eyebrow">Your personal learning space</div>
        <h2>Learn with clarity.<br>Grow with confidence.</h2>
        <p>Everything you need to explore ideas, build understanding
        and make every study session count — all in one place.</p>
    </div>
    <div class="ls-section-label">The learning workspace</div>
    <div class="ls-section-heading">Explore your tools</div>
    <div class="ls-section-subtitle">
        Choose a space and pick up where your curiosity takes you.
    </div>
    """
    for source_text in (
        "Your personal learning space",
        "Learn with clarity.",
        "Grow with confidence.",
        "The learning workspace",
        "Explore your tools",
        "Everything you need to explore ideas, build understanding",
        "and make every study session count",
        "all in one place.",
        "Choose a space and pick up where your curiosity takes you.",
    ):
        learning_studio_html = learning_studio_html.replace(source_text, tr(source_text))
    st.markdown(learning_studio_html, unsafe_allow_html=True)

    studio_tools = [
        ("Lessons", "Lesson Organizer", "\U0001F4D8",
         "Explore topics with guided lessons."),
        ("Note Maker", "Note Maker", "\U0001F4DD",
         "Create and organize revision notes."),
        ("Quiz Center", "Quiz Center", "\U0001F3AF",
         "Practise questions and test your understanding."),
        ("Calculator", "Calculator", "\U0001F9EE",
         "Work through everyday calculations."),
        ("Translator", "Translator", "\U0001F310",
         "Translate text between languages."),
        ("Learning Games", "Learning Games", "\U0001F3AE",
         "Learn through interactive games."),
        ("Progress", "Progress Detector", "\U0001F4C8",
         "Review your learning progress."),
        ("Leaderboard", "Leaderboard", "\U0001F3C6",
         "View learning rankings."),
    ]

    columns = st.columns(2, gap="medium")
    for index, (label, target, icon, description) in enumerate(studio_tools):
        display_label = tr(label)
        display_description = tr(description)
        with columns[index % 2]:
            st.markdown(
                f"""
                <div class="ls-tool-card ls-tool-card-{index + 1}">
                    <div class="ls-tool-top">
                        <span class="ls-tool-icon">
                            {icon}
                        </span>
                        <span class="ls-tool-number">
                            {index + 1:02d} / 08
                        </span>
                    </div>
                    <h3>{display_label}</h3>
                    <p>{display_description}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                f"{tr('Open')} {display_label}  →",
                key=f"learning_studio_open_{target}",
                use_container_width=True,
            ):
                set_page(target)
                st.rerun()

# ---------------------------- PAGE: LESSON ORGANIZER ----------------------------

elif page == "Lesson Organizer":
    st.title(tr("Lesson Organizer"))
    st.caption(tr('Organise lesson text or extract readable text from a PDF into smaller study points.'))
    topic = st.text_input(tr('Lesson title'), placeholder="e.g. The human eye", key="lesson_topic")
    subject = st.selectbox("Subject", ["General", "Science", "Mathematics", "Social Science", "English", "Computer"], key="lesson_subject", format_func=tr)

    paste_tab, pdf_tab = st.tabs([tr('Paste lesson text'), tr('Add PDF')])
    with paste_tab:
        passage = st.text_area(tr('Lesson or reading passage'), height=210,
                               placeholder="Paste text from your class notes or textbook...", key="lesson_passage")
        if st.button(tr('Organize pasted lesson'), key="organize_pasted_lesson", use_container_width=True):
            if not passage.strip():
                st.warning(tr('Paste some lesson text first.'))
            else:
                parts = [part.strip() for part in re.split(r"(?<=[.!?।])\s+", passage.strip()) if part.strip()]
                st.session_state.organized_lesson = {
                    "topic": topic.strip() or "Your lesson", "subject": subject,
                    "parts": parts, "source": "Pasted text"
                }

    with pdf_tab:
        st.caption(tr('Upload a text-based PDF. The app extracts its text locally; the PDF is not sent to an AI service.'))
        pdf_file = st.file_uploader(tr('Choose a PDF'), type=["pdf"], key="lesson_pdf_upload",
                                    help="Maximum file size: 15 MB. Scanned image-only PDFs need OCR and are not supported in this version.")
        if pdf_file is not None:
            st.caption(f"Selected: {pdf_file.name} · {pdf_file.size / 1024:.0f} KB")
            if st.button(tr('Extract and organize PDF'), key="organize_pdf_lesson", use_container_width=True):
                if pdf_file.size > 15 * 1024 * 1024:
                    st.error(tr('This PDF is larger than 15 MB. Please choose a smaller file.'))
                else:
                    try:
                        from io import BytesIO
                        try:
                            from pypdf import PdfReader
                        except ImportError:
                            from PyPDF2 import PdfReader
                        reader = PdfReader(BytesIO(pdf_file.getvalue()))
                        if reader.is_encrypted:
                            try:
                                unlocked = reader.decrypt("")
                            except Exception:
                                unlocked = 0
                            if not unlocked:
                                raise ValueError("This PDF is password-protected. Please upload an unlocked copy.")
                        if len(reader.pages) > 100:
                            raise ValueError("This PDF has more than 100 pages. Please split it into smaller files.")
                        page_text = []
                        for page_number, pdf_page in enumerate(reader.pages, start=1):
                            extracted = (pdf_page.extract_text() or "").strip()
                            if extracted:
                                page_text.append(f"[Page {page_number}]\n{extracted}")
                        extracted_text = "\n\n".join(page_text).strip()
                        if not extracted_text:
                            raise ValueError("No selectable text was found. This may be a scanned/image-only PDF; OCR support is not included yet.")
                        if len(extracted_text) > 250000:
                            extracted_text = extracted_text[:250000]
                            st.warning(tr('The extracted text was limited to the first 250,000 characters.'))
                        parts = [part.strip() for part in re.split(r"(?<=[.!?।])\s+", extracted_text) if part.strip()]
                        st.session_state.organized_lesson = {
                            "topic": topic.strip() or Path(pdf_file.name).stem or "PDF lesson",
                            "subject": subject, "parts": parts,
                            "source": f"PDF · {pdf_file.name}"
                        }
                        st.success(f"Extracted text from {len(page_text)} page(s).")
                    except ImportError:
                        st.error("PDF support needs the pypdf package. In CMD, run: python -m pip install pypdf")
                    except Exception as exc:
                        st.error(f"Could not read this PDF: {exc}")

    lesson = st.session_state.get("organized_lesson")
    if lesson:
        st.divider()
        st.subheader(lesson["topic"])
        st.caption(f"{len(lesson['parts'])} reading points · {lesson['subject']} · {lesson.get('source', 'Lesson text')}")
        for i, part in enumerate(lesson["parts"], 1):
            st.markdown(f'<div class="lb-card"><b>{i:02d}</b> &nbsp; {esc(part)}</div>', unsafe_allow_html=True)
        if require_student() and st.button(tr('Add this lesson to my tasks'), key="add_organized_lesson_task"):
            execute("INSERT INTO tasks(student_id,title,subject,due_date,created_at) VALUES(?,?,?,?,?)",
                    (student["student_id"], "Study: " + lesson["topic"], lesson["subject"], "", now_text()))
            st.success(tr('Lesson added to your task list.'))

# ---------------------------- PAGE: NOTE MAKER ----------------------------

elif page == "Note Maker":
    st.title(tr('Smart Note Maker'))
    st.caption(tr('Turn paragraphs, textbook pictures or PDFs into clear, editable revision notes.'))
    st.markdown(f"<div class='lb-card'><b>{tr('Three ways to create notes')}</b><br><span class='lb-muted'>{tr('Paste text ? Upload a picture ? Upload a PDF')}</span></div>", unsafe_allow_html=True)

    topic = st.text_input(tr('Topic / chapter name'), placeholder=tr("e.g. Chemical Reactions"), key="note_topic_input")
    subject_choice = st.selectbox(tr("Subject"), ["Auto-detect", "Science", "Mathematics", "Social Science", "English", "Computer", "General"], key="note_subject_input", format_func=tr)
    style = st.selectbox(tr('Note format'), ["Exam-focused", "Quick Revision", "Detailed"], key="note_style_input", format_func=tr)

    paste_tab, picture_tab, pdf_tab = st.tabs([tr("① Paste text"), tr("② Upload picture"), tr("③ Upload PDF")])
    with paste_tab:
        pasted_text = st.text_area(tr('Paste your paragraph or class notes'), height=220,
                                   placeholder="Paste one or more paragraphs from your textbook or class notes...", key="note_pasted_text")
        if st.button(tr('Create notes from text'), key="make_notes_from_text", use_container_width=True):
            if not pasted_text.strip():
                st.warning(tr('Paste some text first.'))
            else:
                final_topic = topic.strip() or "Chapter revision"
                try:
                    note, detected = ai_make_note_pack(final_topic, pasted_text, style)
                    st.success(tr('AI-powered notes created with Gemini.'))
                except Exception as ai_error:
                    note, detected = make_note_pack(final_topic, pasted_text, style)
                    st.warning(f"Gemini unavailable. Offline notes generated instead: {ai_error}")

                if not topic.strip():
                    detected = detect_subject(pasted_text[:500])

                subject_name = detected if subject_choice == "Auto-detect" else subject_choice
                st.session_state.generated_note = {"title": final_topic, "subject": subject_name, "body": note, "source": "Pasted text", "editor_key": uuid.uuid4().hex}
                st.success(tr('Your notes are ready. You can edit them below.'))
    with picture_tab:
        st.caption(tr('Upload a clear JPG, JPEG or PNG photo. Text is read locally using OCR.'))
        picture = st.file_uploader(tr('Choose a picture'), type=["png", "jpg", "jpeg"], key="note_picture_upload")
        if picture:
            st.image(picture, caption=picture.name, use_container_width=True)
        if st.button(tr('Read picture and create notes'), key="make_notes_from_picture", use_container_width=True):
            if not picture:
                st.warning(tr('Upload a picture first.'))
            else:
                try:
                    with st.spinner(tr('Reading text from picture...')):
                        extracted = extract_image_text(picture)
                    if not extracted:
                        st.warning(tr('No readable text was detected. Try a sharper, well-lit picture with the page facing the camera.'))
                    else:
                        final_topic = topic.strip() or Path(picture.name).stem.replace("_", " ") or "Picture notes"
                        try:
                            note, detected = ai_make_note_pack(final_topic, extracted, style)
                            st.success(tr('AI-powered notes created with Gemini.'))
                        except Exception as ai_error:
                            note, detected = make_note_pack(final_topic, extracted, style)
                            st.warning(f"Gemini unavailable. Offline notes generated instead: {ai_error}")
                        if not topic.strip(): detected = detect_subject(extracted[:500])
                        subject_name = detected if subject_choice == "Auto-detect" else subject_choice
                        st.session_state.generated_note = {"title": final_topic, "subject": subject_name, "body": note, "source": picture.name, "editor_key": uuid.uuid4().hex}
                        st.success(tr('Picture text extracted and notes created. Review OCR accuracy before saving.'))
                except Exception as exc:
                    st.error(str(exc))
    with pdf_tab:
        st.caption(tr('Upload a text-based PDF. Maximum 15 MB and 100 pages. Scanned PDFs need OCR first.'))
        pdf_file = st.file_uploader(tr('Choose a PDF'), type=["pdf"], key="note_pdf_upload")
        if st.button(tr('Extract PDF and create notes'), key="make_notes_from_pdf", use_container_width=True):
            if not pdf_file:
                st.warning(tr('Upload a PDF first.'))
            elif pdf_file.size > 15 * 1024 * 1024:
                st.error(tr('The PDF is larger than 15 MB. Please use a smaller file.'))
            else:
                try:
                    with st.spinner(tr('Extracting PDF text...')):
                        extracted = extract_pdf_text(pdf_file)
                    final_topic = topic.strip() or Path(pdf_file.name).stem.replace("_", " ") or "PDF notes"
                    try:
                        note, detected = ai_make_note_pack(final_topic, extracted, style)
                        st.success(tr('AI-powered notes created with Gemini.'))
                    except Exception as ai_error:
                        note, detected = make_note_pack(final_topic, extracted, style)
                        st.warning(f"Gemini unavailable. Offline notes generated instead: {ai_error}")
                    if not topic.strip(): detected = detect_subject(extracted[:500])
                    subject_name = detected if subject_choice == "Auto-detect" else subject_choice
                    st.session_state.generated_note = {"title": final_topic, "subject": subject_name, "body": note, "source": pdf_file.name, "editor_key": uuid.uuid4().hex}
                    st.success(tr('PDF extracted and notes created. Review the result before saving.'))
                except Exception as exc:
                    st.error(f"Could not process this PDF: {exc}")

    generated = st.session_state.get("generated_note")
    if generated:
        st.divider()
        st.subheader(tr('Your interactive notes'))
        st.caption(f"Source: {generated.get('source', 'Text')} · {generated['subject']}")
        edit_tab, preview_tab = st.tabs([tr('Edit notes'), tr('Preview')])
        with edit_tab:
            edited_body = st.text_area(tr('Edit, add or remove anything'), value=generated["body"], height=420, key=f"generated_note_editor_{generated.get('editor_key', 'default')}")
            st.session_state.generated_note["body"] = edited_body
        with preview_tab:
            st.markdown(st.session_state.generated_note["body"])
        current_body = st.session_state.generated_note["body"]
        col_download, col_copy = st.columns(2)
        col_download.download_button("Download notes (.md)", current_body, file_name="lifebridge_notes.md", mime="text/markdown", use_container_width=True)
        col_copy.caption("You can edit the notes above before downloading or saving.")
        if require_student():
            with st.form("save_note_form"):
                saved_title = st.text_input(tr('Save note as'), value=generated["title"])
                save = st.form_submit_button(tr('Save to my library'))
            if save:
                execute("INSERT INTO notes(student_id,title,subject,body,updated_at) VALUES(?,?,?,?,?)",
                        (student["student_id"], saved_title.strip() or generated["title"], generated["subject"], current_body, now_text()))
                st.success(tr('Note saved to your library.'))
    if require_student():
        st.divider()
        st.subheader(tr('My saved notes'))
        saved_notes = query_all("SELECT * FROM notes WHERE student_id=? ORDER BY updated_at DESC", (student["student_id"],))
        if not saved_notes:
            st.caption(tr('Your saved notes will appear here.'))
        for row in saved_notes:
            with st.expander(f"{row['title']} · {row['subject']}"):
                st.markdown(row["body"])
                st.download_button("Download", row["body"], file_name=f"note_{row['id']}.md", key=f"note_dl_{row['id']}")
                if st.button(tr('Delete note'), key=f"note_del_{row['id']}"):
                    execute("DELETE FROM notes WHERE id=? AND student_id=?", (row["id"], student["student_id"]))
                    st.rerun()

# ---------------------------- PAGE: QUIZ CENTER ----------------------------

elif page == "Quiz Center":
    st.title(tr('Smart Quiz Center'))
    st.caption(tr('Build a practice quiz from a topic, your pasted text, a textbook picture or a PDF.'))
    if not require_student():
        st.stop()

    quiz_topic = st.text_input(tr('Quiz title / topic'), placeholder="e.g. Photosynthesis", key="quiz_topic_input")
    question_count_option = st.selectbox(tr('Number of questions'), [5, 10, 15, 20, "Custom"], index=0, key="quiz_question_count")
    if question_count_option == "Custom":
        count = st.number_input(tr("Custom question count"), min_value=1, max_value=100, value=25, step=1, key="quiz_custom_question_count")
    else:
        count = question_count_option
    st.markdown(f"<div class='lb-card'><b>{tr('Choose your quiz source')}</b><br><span class='lb-muted'>{tr('Gemini can generate quizzes from any topic or your supplied learning material.')}</span></div>", unsafe_allow_html=True)
    title_tab, text_tab, picture_tab, pdf_tab = st.tabs([tr("① Topic title"), tr("② Paste paragraph"), tr("③ Upload picture"), tr("④ Upload PDF")])

    source_text = ""
    source_name = ""
    with title_tab:
        st.info(tr('Gemini generates questions directly from your topic title. If Gemini is unavailable, LifeBridgeAI tries its offline question bank.'))
        if st.button(tr('Create quiz from title'), key="quiz_from_title", use_container_width=True):
            if not quiz_topic.strip():
                st.warning(tr('Enter a topic title first.'))
            else:
                pool = generate_quiz_questions(quiz_topic, count, from_topic=True)
                if not pool:
                    st.warning(tr('This topic is not in the offline starter bank yet. Paste a paragraph or upload a picture/PDF about this topic to create a source-based quiz.'))
                else:
                    st.session_state.active_quiz = {"topic": quiz_topic.strip(), "questions": pool[:count], "started": now_text(), "source": "Offline topic bank"}
                    st.session_state.quiz_result = None
                    st.rerun()
    with text_tab:
        pasted = st.text_area(tr('Paste your textbook paragraph or class notes'), height=190, key="quiz_source_text", placeholder="Paste one or more paragraphs. The quiz will be built from details in this text...")
        if st.button(tr('Generate quiz from paragraph'), key="quiz_from_text", use_container_width=True):
            if not pasted.strip():
                st.warning(tr('Paste some text first.'))
            else:
                pool = generate_quiz_questions(pasted, count)
                if len(pool) < 3:
                    st.warning(tr('There is not enough extractable information for a reliable quiz. Paste a longer passage with complete sentences and factual details.'))
                else:
                    st.session_state.active_quiz = {"topic": quiz_topic.strip() or "Paragraph practice", "questions": pool[:min(count, len(pool))], "started": now_text(), "source": "Pasted paragraph"}
                    st.session_state.quiz_result = None
                    st.rerun()
    with picture_tab:
        st.caption(tr('Upload a clear JPG, JPEG or PNG image. Text is extracted locally with OCR.'))
        picture = st.file_uploader(tr('Choose a textbook picture'), type=["png", "jpg", "jpeg"], key="quiz_picture_upload")
        if picture is not None:
            st.image(picture, caption=picture.name, use_container_width=True)
        if st.button(tr('Read picture and generate quiz'), key="quiz_from_picture", use_container_width=True):
            if picture is None:
                st.warning(tr('Upload a picture first.'))
            else:
                try:
                    with st.spinner(tr('Reading the picture...')):
                        extracted = extract_image_text(picture)
                    pool = generate_quiz_questions(extracted, count)
                    if len(pool) < 3:
                        st.warning(tr('The picture did not contain enough clear text to build a reliable quiz. Try a sharper, well-lit image.'))
                    else:
                        st.session_state.active_quiz = {"topic": quiz_topic.strip() or picture.name, "questions": pool[:min(count, len(pool))], "started": now_text(), "source": picture.name}
                        st.session_state.quiz_result = None
                        st.rerun()
                except Exception as exc:
                    st.error(str(exc))
    with pdf_tab:
        st.caption(tr('Upload a text-based PDF. Scanned PDFs need OCR and may not work in this version.'))
        pdf_file = st.file_uploader(tr('Choose a PDF'), type=["pdf"], key="quiz_pdf_upload")
        if pdf_file is not None:
            st.caption(f"Selected: {pdf_file.name} · {pdf_file.size / 1024:.0f} KB")
        if st.button(tr('Extract PDF and generate quiz'), key="quiz_from_pdf", use_container_width=True):
            if pdf_file is None:
                st.warning(tr('Upload a PDF first.'))
            elif pdf_file.size > 15 * 1024 * 1024:
                st.error(tr('This PDF is larger than 15 MB. Please choose a smaller file.'))
            else:
                try:
                    with st.spinner(tr('Extracting PDF text...')):
                        extracted = extract_pdf_text(pdf_file)
                    pool = generate_quiz_questions(extracted, count)
                    if len(pool) < 3:
                        st.warning(tr('The PDF did not contain enough extractable text for a reliable quiz. Try a longer text-based PDF.'))
                    else:
                        st.session_state.active_quiz = {"topic": quiz_topic.strip() or pdf_file.name, "questions": pool[:min(count, len(pool))], "started": now_text(), "source": pdf_file.name}
                        st.session_state.quiz_result = None
                        st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    active_quiz = st.session_state.get("active_quiz")
    if active_quiz:
        st.divider()
        st.subheader(active_quiz["topic"] + " · Practice quiz")
        st.caption(f"{len(active_quiz['questions'])} questions · Source: {active_quiz.get('source', 'Study material')}")
        if not st.session_state.get("quiz_result"):
            with st.form("answer_quiz"):
                answers = []
                for i, q in enumerate(active_quiz["questions"], 1):
                    st.markdown(f"**Question {i} of {len(active_quiz['questions'])}**")
                    st.write(q["question"])
                    answers.append(st.radio(tr('Choose an answer'), q["options"], index=None, key=f"ans_{active_quiz['started']}_{i}", label_visibility="collapsed"))
                    st.divider()
                submit = st.form_submit_button(tr('Submit answers'), use_container_width=True)
            if submit:
                if any(a is None for a in answers):
                    st.error(tr('Answer every question before submitting.'))
                else:
                    score = sum(a == q["answer"] for a, q in zip(answers, active_quiz["questions"]))
                    st.session_state.quiz_result = {"score": score, "answers": answers}
                    execute("INSERT INTO attempts(student_id,topic,score,total,attempted_at) VALUES(?,?,?,?,?)",
                            (student["student_id"], active_quiz["topic"], score, len(answers), now_text()))
                    st.rerun()
        result = st.session_state.get("quiz_result")
        if result:
            score, total = result["score"], len(active_quiz["questions"])
            st.subheader(tr('Your result'))
            st.metric(tr('Score'), f"{score}/{total}", f"{round(score/total*100)}%")
            st.progress(score / total)
            for i, (q, answer) in enumerate(zip(active_quiz["questions"], result["answers"]), 1):
                correct = answer == q["answer"]
                st.markdown(f"**{i}. {'Correct' if correct else 'Review this answer'}**")
                st.caption(tr('Your answer: ') + answer)
                if not correct:
                    st.write("Correct answer: " + q["answer"])
                st.write(q["explanation"])
            if st.button(tr('Start another quiz'), key="reset_quiz"):
                st.session_state.active_quiz = None
                st.session_state.quiz_result = None
                st.rerun()

# ---------------------------- PAGE: LEARNING GAMES ----------------------------

elif page == "Learning Games":
    st.title(tr('Learning Arcade'))
    st.caption(tr('Choose a world. Play a challenge. Grow your knowledge.'))

    arcade_games = [
        {"id": "Code & Conquer", "name": "Code & Conquer", "emoji": "⚔️", "tag": "ADVENTURE RPG", "desc": "Defeat dungeon monsters with Maths, Science and Vocabulary.", "theme": "#30234f"},
        {"id": "EmojiQuest", "name": "EmojiQuest", "emoji": "🧩", "tag": "EMOJI MYSTERY", "desc": "Decode clever emoji clues to discover countries and words.", "theme": "#49345f"},
        {"id": "Flashcard practice", "name": "Memory Sprint", "emoji": "🃏", "tag": "MEMORY TRAINING", "desc": "Memorize and identify 16 science diagrams.", "theme": "#49321f"},
        {"id": "Quick maths", "name": "Maths Rush", "emoji": "⚡", "tag": "MATHS ARCADE", "desc": "Solve fresh calculations and sharpen number skills.", "theme": "#174437"},
        {"id": "Science word scramble", "name": "Science Scramble", "emoji": "🧪", "tag": "SCIENCE PUZZLE", "desc": "Unscramble scientific words using smart clues.", "theme": "#47294f"},
    ]

    if "selected_arcade_game" not in st.session_state:
        st.session_state.selected_arcade_game = None

    selected_game = st.session_state.selected_arcade_game

    if selected_game is None:
        st.markdown(f"""
        <style>
        .arcade-intro{{padding:17px 18px;border-radius:18px;background:linear-gradient(120deg,rgba(91,75,160,.18),rgba(30,145,130,.12));border:1px solid rgba(130,130,160,.22);margin:8px 0 16px}}
        .arcade-intro strong{{font-size:1.08rem;letter-spacing:-.3px}}
        .arcade-card{{min-height:174px;border-radius:18px;padding:16px;color:#fff;display:flex;flex-direction:column;justify-content:space-between;border:1px solid rgba(255,255,255,.13);box-shadow:0 8px 22px rgba(0,0,0,.12);margin-bottom:8px}}
        .arcade-card .arcade-icon{{font-size:2rem;line-height:1.2}}
        .arcade-card .arcade-tag{{font-size:.64rem;letter-spacing:1.15px;font-weight:800;opacity:.78;margin-top:9px}}
        .arcade-card .arcade-name{{font-size:1.18rem;font-weight:800;letter-spacing:-.45px;margin-top:4px}}
        .arcade-card .arcade-desc{{font-size:.79rem;line-height:1.4;opacity:.84;margin-top:5px}}
        div.stButton>button[kind="secondary"]{{border-radius:12px;font-weight:700;min-height:42px}}
        </style>
        <div class="arcade-intro"><div style="font-size:.68rem;font-weight:800;letter-spacing:1.3px;opacity:.7">LIFEBRIDGE ARCADE</div><strong>{tr("Pick your next challenge")}</strong><div style="font-size:.82rem;opacity:.75;margin-top:4px">{tr("Five games. Five ways to train your brain.")}</div></div>
        """, unsafe_allow_html=True)

        for row_start in range(0, len(arcade_games), 2):
            cols = st.columns(2, gap="medium")
            for offset, col in enumerate(cols):
                idx = row_start + offset
                if idx >= len(arcade_games):
                    continue
                item = arcade_games[idx]
                with col:
                    st.markdown(
                        f"""<div class="arcade-card" style="background:linear-gradient(145deg,{item['theme']},#171923)">
                        <div><div class="arcade-icon">{item['emoji']}</div><div class="arcade-tag">{esc(tr(item['tag']))}</div>
                        <div class="arcade-name">{esc(item['name'])}</div><div class="arcade-desc">{esc(tr(item['desc']))}</div></div></div>""",
                        unsafe_allow_html=True,
                    )
                    if st.button(tr('PLAY NOW  →'), key=f"arcade_open_{idx}", type="secondary", use_container_width=True):
                        st.session_state.selected_arcade_game = item["id"]
                        st.rerun()
        st.caption(tr('Your game results continue to save to your existing progress records when supported.'))

    else:
        selected_meta = next((g for g in arcade_games if g["id"] == selected_game), None)
        if selected_meta is None:
            st.session_state.selected_arcade_game = None
            st.rerun()
        back_col, title_col = st.columns([1, 3])
        with back_col:
            if st.button(tr('← Arcade'), key="back_to_arcade"):
                st.session_state.selected_arcade_game = None
                st.rerun()
        with title_col:
            st.markdown(f"<div style='padding:7px 0 0;font-weight:800;font-size:1.1rem'>{selected_meta['emoji']} {esc(selected_meta['name'])}</div>", unsafe_allow_html=True)

        if selected_game == "Code & Conquer":
            # Questions are deliberately authored locally. No network or AI service is used.
            dungeon_bank = {
                "Mathematics": [
                    ("What is 12 × 7?", ["72", "84", "96", "81"], "84", "12 groups of 7 make 84."),
                    ("What is the square root of 144?", ["10", "11", "12", "14"], "12", "12 × 12 = 144."),
                    ("What is 25% of 200?", ["25", "40", "50", "75"], "50", "25% is one quarter; 200 ÷ 4 = 50."),
                    ("Solve: 3x = 27", ["6", "8", "9", "12"], "9", "Divide both sides by 3: x = 9."),
                    ("What is the area of a rectangle 8 cm by 5 cm?", ["13 cm²", "26 cm²", "40 cm²", "80 cm²"], "40 cm²", "Area = length × breadth = 8 × 5 = 40 cm²."),
                ],
                "Science": [
                    ("Which gas do plants absorb during photosynthesis?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Hydrogen"], "Carbon dioxide", "Plants use carbon dioxide and water to make sugars using light energy."),
                    ("What is the SI unit of force?", ["Joule", "Watt", "Newton", "Pascal"], "Newton", "Force is measured in newtons (N)."),
                    ("Which part of a cell contains most genetic material?", ["Cell wall", "Nucleus", "Cytoplasm", "Vacuole"], "Nucleus", "In typical plant and animal cells, most genetic material is in the nucleus."),
                    ("At standard atmospheric pressure, water boils at what temperature?", ["0°C", "50°C", "100°C", "150°C"], "100°C", "At standard atmospheric pressure, water boils at 100°C."),
                    ("Which particle has a negative electric charge?", ["Proton", "Neutron", "Electron", "Nucleus"], "Electron", "Electrons carry a negative electric charge."),
                ],
                "Vocabulary": [
                    ("Which word is closest in meaning to 'rapid'?", ["Slow", "Quick", "Quiet", "Weak"], "Quick", "Rapid means happening at a fast speed."),
                    ("What is the opposite of 'ancient'?", ["Old", "Historic", "Modern", "Traditional"], "Modern", "Modern means relating to the present or recent times."),
                    ("Choose the correctly spelled word.", ["Enviroment", "Envirnoment", "Environment", "Environmant"], "Environment", "Environment is the standard spelling."),
                    ("A person who writes poems is a...", ["Painter", "Poet", "Pilot", "Editor"], "Poet", "A poet writes poetry."),
                    ("What does 'observe' mean?", ["To notice carefully", "To forget", "To damage", "To predict randomly"], "To notice carefully", "To observe is to watch or examine carefully."),
                ],
            }

            if "dungeon_run" not in st.session_state:
                st.session_state.dungeon_run = None

            run = st.session_state.dungeon_run
            if run is None:
                st.subheader(tr('Prepare your hero'))
                hero_class = st.radio(tr('Choose your class'), ["Mage", "Rogue", "Warrior"], horizontal=True,
                                      help="Mage: extra damage on Science. Rogue: extra damage on Vocabulary. Warrior: extra damage on Mathematics.")
                subject = st.selectbox(tr('Choose your study path'), list(dungeon_bank.keys()))
                st.caption({"Mage": "Arcane focus · bonus damage on Science questions", "Rogue": "Quick thinking · bonus damage on Vocabulary questions", "Warrior": "Mighty intellect · bonus damage on Mathematics questions"}[hero_class])
                if st.button(tr('Enter the dungeon'), type="primary", use_container_width=True):
                    st.session_state.dungeon_run = {
                        "hero": hero_class, "subject": subject, "hp": 5, "max_hp": 5,
                        "gold": 0, "wins": 0, "streak": 0, "floor": 1,
                        "monster_hp": 1, "boss": False, "boss_stage": 0,
                        "gear": ["Apprentice cloak"], "question": random.choice(dungeon_bank[subject]),
                        "question_id": uuid.uuid4().hex, "finished": False, "victory": False,
                        "feedback": "", "last_reward": ""
                    }
                    st.rerun()
            else:
                run = st.session_state.dungeon_run
                if run["finished"]:
                    st.subheader(tr('Dungeon complete') if run["victory"] else tr('Adventure ended'))
                    st.metric(tr('Gold collected'), run["gold"])
                    st.write(f"Rooms cleared: {run['wins']} · Gear collected: {len(run['gear'])}")
                    st.write("Your gear: " + " · ".join(run["gear"]))
                    if student and not run.get("saved"):
                        execute("INSERT INTO attempts(student_id,topic,score,total,attempted_at) VALUES(?,?,?,?,?)",
                                (student["student_id"], "Syntax Dungeon · " + run["subject"], run["wins"], max(1, run["wins"] + (1 if not run["victory"] else 0)), now_text()))
                        run["saved"] = True
                        st.caption(tr('Adventure result saved to your progress.'))
                    if st.button(tr('Start a new adventure'), type="primary"):
                        st.session_state.dungeon_run = None
                        st.rerun()
                else:
                    col1, col2, col3, col4 = st.columns(4)
                    with col1: st.metric(tr('Health'), f"{run['hp']}/{run['max_hp']} ❤️")
                    with col2: st.metric(tr('Gold'), f"{run['gold']} 🪙")
                    with col3: st.metric(tr('Combo'), f"{run['streak']} 🔥")
                    with col4: st.metric(tr('Floor'), run["floor"])
                    st.caption(f"{run['hero']} · {run['subject']} path · Gear: {', '.join(run['gear'])}")

                    if run["boss"]:
                        st.markdown(f"### 🐉 Dungeon Boss · Stage {run['boss_stage']}/3")
                        st.progress(run["boss_stage"] / 3)
                        st.write("Three consecutive correct answers are needed to defeat the boss. A wrong answer breaks your combo.")
                    else:
                        st.markdown(f"### ⚔️ Floor {run['floor']} · Shadow Sentinel")
                        st.caption("The monster blocks the passage. Answer correctly to strike!")

                    q = run["question"]
                    with st.form("dungeon_question_" + run["question_id"]):
                        st.markdown("#### " + q[0])
                        choice = st.radio(tr('Choose your answer'), q[1], key="dungeon_answer_" + run["question_id"])
                        submitted = st.form_submit_button(tr('Cast attack'), type="primary", use_container_width=True)
                    if submitted:
                        correct = choice == q[2]
                        if correct:
                            run["streak"] += 1
                            bonus = 1 if ((run["hero"] == "Mage" and run["subject"] == "Science") or (run["hero"] == "Rogue" and run["subject"] == "Vocabulary") or (run["hero"] == "Warrior" and run["subject"] == "Mathematics")) else 0
                            damage = 1 + bonus + (1 if run["streak"] >= 3 else 0)
                            run["gold"] += 10 + (5 if run["streak"] >= 3 else 0)
                            run["wins"] += 1
                            run["feedback"] = "hit"
                            run["last_reward"] = f"{tr('Correct! Your attack dealt ')}{damage}{tr(' damage. ')}{q[3]}"
                            if run["boss"]:
                                run["boss_stage"] += 1
                                if run["boss_stage"] >= 3:
                                    run["finished"] = True
                                    run["victory"] = True
                                    run["gold"] += 50
                                    run["gear"].append("Dragonheart crown")
                            else:
                                run["floor"] += 1
                                if run["wins"] % 3 == 0:
                                    loot = random.choice(["Scholar's ring", "Focus crystal", "Ironbound boots", "Rune-bound staff"])
                                    if loot not in run["gear"]: run["gear"].append(loot)
                                    run["last_reward"] += f" Loot found: {loot}!"
                                if run["wins"] >= 5:
                                    run["boss"] = True
                                    run["boss_stage"] = 0
                        else:
                            run["hp"] -= 1
                            run["streak"] = 0
                            run["feedback"] = "miss"
                            run["last_reward"] = f"{tr('The monster counterattacks! Correct answer: ')}{q[2]}. {q[3]}"
                            if run["boss"]:
                                run["boss_stage"] = 0
                            if run["hp"] <= 0:
                                run["finished"] = True
                                run["victory"] = False
                        if not run["finished"]:
                            run["question"] = random.choice(dungeon_bank[run["subject"]])
                            run["question_id"] = uuid.uuid4().hex
                        st.rerun()

                    if run["feedback"]:
                        if run["feedback"] == "hit": st.success(run["last_reward"])
                        else: st.warning(run["last_reward"])
                    if st.button(tr('Leave dungeon'), key="leave_dungeon"):
                        run["finished"] = True
                        run["victory"] = False
                        st.rerun()

        else:
            game = selected_game
            if game == "Flashcard practice":
                import time as _time

                diagrams = [
                    {"id": "plant", "name": "Plant cell", "tier": "Foundation",
                     "svg": '<svg viewBox="0 0 160 105"><rect x="12" y="12" width="136" height="81" rx="18" fill="#d8f0c8" stroke="#397b45" stroke-width="4"/><circle cx="48" cy="48" r="15" fill="#8bcf76" stroke="#397b45" stroke-width="2"/><circle cx="48" cy="48" r="6" fill="#397b45"/><ellipse cx="101" cy="51" rx="29" ry="19" fill="#b7dff0" stroke="#4285a5" stroke-width="2"/><circle cx="121" cy="27" r="6" fill="#e3a34b"/></svg>'},
                    {"id": "animal", "name": "Animal cell", "tier": "Foundation",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M23 55 C15 22 57 8 91 19 C132 7 151 42 133 73 C113 101 47 99 25 76Z" fill="#f5d7dc" stroke="#a64f70" stroke-width="3"/><circle cx="79" cy="52" r="19" fill="#b9a3df" stroke="#7459a5" stroke-width="2"/><circle cx="79" cy="52" r="7" fill="#7459a5"/><ellipse cx="42" cy="39" rx="10" ry="5" fill="#e5a35b"/><ellipse cx="111" cy="69" rx="11" ry="5" fill="#e5a35b"/></svg>'},
                    {"id": "heart", "name": "Human heart", "tier": "Foundation",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M80 87 C65 72 27 49 39 25 C48 7 70 16 80 33 C91 14 116 8 126 27 C139 52 101 76 80 87Z" fill="#dc6870" stroke="#8e3444" stroke-width="3"/><path d="M77 34 L77 14 M91 34 L101 12 M66 48 L54 35" stroke="#376c9c" stroke-width="7" stroke-linecap="round"/><path d="M83 40 L87 70" stroke="#f5b2ad" stroke-width="4"/></svg>'},
                    {"id": "brain", "name": "Human brain", "tier": "Foundation",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M78 17 C58 3 43 20 47 34 C26 32 24 58 42 66 C33 86 59 96 75 80 C91 98 115 83 109 68 C134 59 126 35 109 32 C108 12 88 8 78 17Z" fill="#e9a7b5" stroke="#995b75" stroke-width="3"/><path d="M79 18 Q69 37 80 51 Q68 65 76 83 M51 35 Q69 40 62 54 M107 34 Q91 40 100 55 M44 67 Q61 61 67 77 M111 66 Q94 61 92 81" fill="none" stroke="#995b75" stroke-width="2.5"/></svg>'},
                    {"id": "neuron", "name": "Neuron", "tier": "Foundation",
                     "svg": '<svg viewBox="0 0 160 105"><circle cx="65" cy="52" r="17" fill="#f2c66d" stroke="#a77a27" stroke-width="3"/><circle cx="65" cy="52" r="6" fill="#a77a27"/><g stroke="#b27c30" stroke-width="3" fill="none" stroke-linecap="round"><path d="M50 40 L31 22 L16 20 M49 53 L25 53 L12 43 M52 65 L31 82 L17 88 M78 52 L111 52 L128 42 L145 42 M97 52 L111 65 L127 65"/></g><g fill="#f2c66d" stroke="#a77a27" stroke-width="2"><circle cx="31" cy="22" r="4"/><circle cx="16" cy="20" r="3"/><circle cx="12" cy="43" r="3"/></g></svg>'},
                    {"id": "lungs", "name": "Human lungs", "tier": "Foundation",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M78 12 L78 46 M84 12 L84 46" stroke="#d49a55" stroke-width="7"/><path d="M80 40 L54 56 M80 40 L106 56" stroke="#d49a55" stroke-width="5" fill="none"/><path d="M53 32 C30 30 18 69 31 88 C43 101 66 86 70 62 L70 45Z" fill="#ef9d9d" stroke="#a94f61" stroke-width="3"/><path d="M107 32 C130 30 142 69 129 88 C117 101 94 86 90 62 L90 45Z" fill="#ef9d9d" stroke="#a94f61" stroke-width="3"/></svg>'},
                    {"id": "kidney", "name": "Kidney", "tier": "Core",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M85 13 C45 3 25 35 34 69 C42 99 78 91 88 69 C99 48 78 42 78 29 C78 21 91 23 101 31 C111 15 98 12 85 13Z" fill="#b85d65" stroke="#783b49" stroke-width="3"/><path d="M84 48 Q110 49 112 78 L112 96" fill="none" stroke="#e0b65e" stroke-width="6"/><path d="M83 49 L102 44" stroke="#e0b65e" stroke-width="4"/></svg>'},
                    {"id": "eye", "name": "Human eye", "tier": "Core",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M13 53 Q80 -1 147 53 Q80 107 13 53Z" fill="#f5f5ed" stroke="#55758a" stroke-width="3"/><circle cx="80" cy="53" r="25" fill="#72b7bd" stroke="#39747d" stroke-width="3"/><circle cx="80" cy="53" r="12" fill="#263d51"/><circle cx="88" cy="44" r="5" fill="white"/></svg>'},
                    {"id": "ear", "name": "Human ear", "tier": "Core",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M93 89 C62 105 49 78 57 60 C35 40 51 11 79 12 C115 10 127 46 108 64 C98 74 100 84 93 89Z" fill="#e8b5a0" stroke="#9a675c" stroke-width="3"/><path d="M91 76 C78 83 69 68 79 56 C96 43 92 27 78 28 C66 28 62 39 68 47 M79 67 Q90 58 84 49" fill="none" stroke="#9a675c" stroke-width="4" stroke-linecap="round"/></svg>'},
                    {"id": "skeleton", "name": "Human skeleton", "tier": "Core",
                     "svg": '<svg viewBox="0 0 160 105"><g stroke="#8b8170" stroke-width="4" fill="none" stroke-linecap="round"><circle cx="80" cy="16" r="11" fill="#eee7d7"/><path d="M80 28 L80 65 M62 38 L98 38 M62 38 L48 65 M98 38 L112 65 M80 65 L61 91 M80 65 L99 91"/><path d="M69 42 Q80 53 91 42 M69 49 Q80 60 91 49 M70 57 Q80 67 90 57"/></g></svg>'},
                    {"id": "digestive", "name": "Digestive system", "tier": "Core",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M77 8 L77 35" stroke="#d49a55" stroke-width="7"/><path d="M77 35 C54 35 48 55 66 62 C85 70 107 51 96 42 C90 37 83 42 82 48" fill="#e99c75" stroke="#9d5d49" stroke-width="3"/><path d="M72 64 C42 58 46 91 70 88 C94 85 112 91 115 73 C117 58 97 61 91 72 C83 84 65 72 72 64Z" fill="none" stroke="#b77c57" stroke-width="6"/></svg>'},
                    {"id": "flower", "name": "Flower structure", "tier": "Core",
                     "svg": '<svg viewBox="0 0 160 105"><g fill="#e9a4c2" stroke="#a65d83" stroke-width="2"><ellipse cx="80" cy="25" rx="12" ry="20"/><ellipse cx="80" cy="65" rx="12" ry="20"/><ellipse cx="58" cy="45" rx="20" ry="12"/><ellipse cx="102" cy="45" rx="20" ry="12"/></g><circle cx="80" cy="45" r="11" fill="#efc75c" stroke="#a77d27" stroke-width="2"/><path d="M80 76 L80 102 M80 88 Q54 75 48 88 M80 92 Q104 75 111 87" stroke="#498b55" stroke-width="4" fill="none"/></svg>'},
                    {"id": "dna", "name": "DNA double helix", "tier": "Challenge",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M48 8 C125 28 35 76 112 97 M112 8 C35 28 125 76 48 97" fill="none" stroke="#4c8bb5" stroke-width="5"/><g stroke="#c58b45" stroke-width="3"><path d="M61 17 L99 17 M70 31 L90 31 M70 46 L90 46 M61 61 L99 61 M53 77 L107 77 M49 91 L111 91"/></g></svg>'},
                    {"id": "circuit", "name": "Electric circuit", "tier": "Challenge",
                     "svg": '<svg viewBox="0 0 160 105"><g stroke="#527e9a" stroke-width="3" fill="none"><path d="M20 52 L48 52 M70 52 L91 52 M112 52 L140 52 L140 84 L20 84 L20 52"/><path d="M48 42 L48 62 M58 35 L58 69"/></g><path d="M91 52 L98 42 L105 62 L112 52" fill="none" stroke="#bd8542" stroke-width="3"/><circle cx="101" cy="84" r="9" fill="#f3cf69" stroke="#a77d27" stroke-width="2"/></svg>'},
                    {"id": "leaf", "name": "Leaf structure", "tier": "Challenge",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M20 82 C27 20 92 4 140 17 C132 74 75 104 20 82Z" fill="#9bcf85" stroke="#4d8b52" stroke-width="3"/><path d="M20 82 Q76 56 140 17 M62 65 L52 39 M83 55 L91 30 M104 42 L122 45 M45 72 L37 59" fill="none" stroke="#4d8b52" stroke-width="2.5"/></svg>'},
                    {"id": "stomata", "name": "Stomata", "tier": "Challenge",
                     "svg": '<svg viewBox="0 0 160 105"><path d="M66 15 C26 14 29 91 66 89 C79 87 78 17 66 15Z" fill="#8bcf8c" stroke="#43834e" stroke-width="3"/><path d="M94 15 C134 14 131 91 94 89 C81 87 82 17 94 15Z" fill="#8bcf8c" stroke="#43834e" stroke-width="3"/><path d="M80 24 L80 80" stroke="#4b8d56" stroke-width="3" stroke-dasharray="4 4"/><circle cx="49" cy="50" r="3" fill="#43834e"/><circle cx="111" cy="50" r="3" fill="#43834e"/></svg>'}
                ]

                if "memory_sprint_run" not in st.session_state:
                    st.session_state.memory_sprint_run = None

                run = st.session_state.memory_sprint_run

                st.markdown("""
                <style>
                .ms-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:12px 0}
                .ms-tile{background:#fff;border:1px solid #dce5df;border-radius:13px;padding:8px;text-align:center;min-width:0}
                .ms-art svg{width:100%;height:88px}
                .ms-name{font-size:12px;font-weight:700;color:#34463b;padding:3px 0 5px}
                .ms-number{font-size:22px;font-weight:800;color:#426b55;padding:14px 0}
                .ms-intro{background:#eef4ef;border:1px solid #dce7dd;border-radius:15px;padding:18px;margin:10px 0}
                @media(max-width:600px){.ms-grid{gap:6px}.ms-art svg{height:65px}.ms-tile{padding:5px}.ms-name{font-size:10px}}
                </style>
                """, unsafe_allow_html=True)

                if run is None:
                    st.markdown(
                        '<div class="ms-intro"><h3>🧠 Science Diagram Memory Challenge</h3>'
                        '<p>Study 16 original science diagrams, memorize their positions in 3 seconds, '
                        'then identify each one from a numbered grid.</p>'
                        '<b>16 questions · 100 points each · No repeated questions</b></div>',
                        unsafe_allow_html=True
                    )
                    if st.button(tr('Start Memory Sprint'), key="memory_sprint_start", use_container_width=True):
                        cards = [dict(item) for item in diagrams]
                        positions = random.sample(range(1, 17), 16)
                        for item, slot in zip(cards, positions):
                            item["slot"] = slot
                        questions = []
                        for tier in ("Foundation", "Core", "Challenge"):
                            group = [item for item in cards if item["tier"] == tier]
                            questions.extend(random.sample(group, len(group)))
                        st.session_state.memory_sprint_run = {
                            "cards": cards, "questions": questions, "index": 0,
                            "score": 0, "phase": "memorize", "selected": None,
                            "saved": False
                        }
                        st.rerun()

                else:
                    if run["phase"] == "memorize":
                        st.markdown("### Memorize the diagrams")
                        st.caption(tr('Study each diagram and its position carefully, then start the questions.'))
                        ordered = sorted(run["cards"], key=lambda item: item["slot"])
                        tiles = []
                        for item in ordered:
                            tiles.append(
                                '<div class="ms-tile"><div class="ms-art">' + item["svg"] +
                                '</div><div class="ms-name">' + esc(item["name"]) + '</div></div>'
                            )
                        st.markdown('<div class="ms-grid">' + ''.join(tiles) + '</div>', unsafe_allow_html=True)
                        if st.button(tr('Ready - start questions'), key="memory_sprint_scan", use_container_width=True):
                            run["phase"] = "question"
                            st.rerun()

                    elif run["phase"] == "question":
                        index = run["index"]
                        question = run["questions"][index]
                        st.progress(index / 16, text=f"Question {index + 1} of 16")
                        st.markdown(f"### {tr('Which card showed the')} **{esc(question['name'])}**?")
                        st.caption(f"Difficulty: {question['tier']} · Choose one numbered card.")
                        st.markdown('<div class="ms-grid">' + ''.join(
                            f'<div class="ms-tile"><div class="ms-number">{n:02d}</div></div>'
                            for n in range(1, 17)
                        ) + '</div>', unsafe_allow_html=True)

                        for row in range(4):
                            cols = st.columns(4)
                            for col_index, col in enumerate(cols):
                                slot = row * 4 + col_index + 1
                                with col:
                                    if st.button(f"Card {slot:02d}", key=f"memory_pick_{index}_{slot}", use_container_width=True):
                                        run["selected"] = slot
                                        run["correct"] = slot == question["slot"]
                                        if run["correct"]:
                                            run["score"] += 1
                                        run["phase"] = "feedback"
                                        st.rerun()

                    elif run["phase"] == "feedback":
                        index = run["index"]
                        question = run["questions"][index]
                        if run["correct"]:
                            st.success(tr('Correct! +100 points'))
                        else:
                            st.error(f"{tr('Not quite. The ')}{tr(question['name'])}{tr(' was card ')}{question['slot']:02d}.")
                        st.markdown(f"**Your choice:** Card {run['selected']:02d} · **Correct card:** {question['slot']:02d}")
                        st.markdown(f"**Score:** {run['score'] * 100} points")
                        st.progress((index + 1) / 16, text=f"{tr('Completed ')}{index + 1}{tr(' of 16 questions')}")
                        if st.button(tr('Next question →'), key="memory_next", use_container_width=True):
                            run["index"] += 1
                            run["selected"] = None
                            if run["index"] >= 16:
                                run["phase"] = "complete"
                            else:
                                run["phase"] = "question"
                            st.rerun()

                    elif run["phase"] == "complete":
                        if not run["saved"]:
                            execute(
                                "INSERT INTO attempts(student_id,topic,score,total,attempted_at) VALUES(?,?,?,?,?)",
                                (student["student_id"], "Memory Sprint — Science Diagrams",
                                 run["score"], 16, now_text())
                            )
                            run["saved"] = True

                        points = run["score"] * 100
                        accuracy = round(run["score"] * 100 / 16)
                        st.balloons()
                        st.markdown("### " + tr("Challenge complete!"))
                        st.metric(tr('Total points'), f"{points:,} / 1,600")
                        c1, c2 = st.columns(2)
                        c1.metric("Correct answers", f"{run['score']} / 16")
                        c2.metric("Accuracy", f"{accuracy}%")
                        st.progress(run["score"] / 16, text="Your final accuracy")
                        st.caption(tr('Your completed run has been added to your existing progress records.'))
                        if st.button(tr('Play again'), key="memory_play_again", use_container_width=True):
                            st.session_state.memory_sprint_run = None
                            st.rerun()
            elif game == "Quick maths":
                if "math_game" not in st.session_state:
                    a, b = random.randint(2, 15), random.randint(2, 12)
                    st.session_state.math_game = {"a": a, "b": b, "answer": a*b}
                m = st.session_state.math_game
                st.markdown(f"### ⚡ {m['a']} × {m['b']} = ?")
                guess = st.number_input(tr('Your answer'), min_value=0, max_value=1000, step=1, key="math_guess")
                if st.button(tr('Check answer'), key="check_math_game"):
                    if int(guess) == m["answer"]: st.success(tr('Correct. Your calculation speed is improving!'))
                    else: st.info(tr('Not quite. Try again, or generate a new question.'))
                if st.button(tr('New maths question'), key="new_math_game"):
                    a, b = random.randint(2, 15), random.randint(2, 12)
                    st.session_state.math_game = {"a": a, "b": b, "answer": a*b}
                    st.rerun()

            elif game == "Science word scramble":
                pairs = [
                    ("chlorophyll", "Green pigment that helps plants absorb light"),
                    ("gravity", "Attractive force between masses"),
                    ("evaporation", "Liquid changing into vapour"),
                    ("friction", "Force that opposes motion"),
                    ("condensation", "Gas changing into liquid"),
                    ("photosynthesis", "Process by which plants make food"),
                    ("oxygen", "Gas needed for respiration"),
                    ("hydrogen", "Lightest chemical element"),
                    ("molecule", "Two or more atoms chemically bonded"),
                    ("atom", "Smallest unit of an element"),
                    ("nucleus", "Control centre of a cell"),
                    ("ecosystem", "Living things interacting with their environment"),
                    ("magnetism", "Force associated with magnets"),
                    ("energy", "Ability to do work"),
                    ("density", "Mass per unit volume"),
                    ("melting", "Solid changing into liquid"),
                    ("freezing", "Liquid changing into solid"),
                    ("boiling", "Rapid change from liquid to gas"),
                    ("precipitation", "Water falling from clouds"),
                    ("respiration", "Process of releasing energy from food"),
                    ("habitat", "Natural home of an organism"),
                    ("bacteria", "Microscopic single-celled organisms"),
                    ("mineral", "Naturally occurring inorganic substance"),
                    ("sediment", "Small particles deposited by water or wind"),
                    ("orbit", "Path followed by an object around another"),
                    ("planet", "Large body that orbits a star"),
                    ("telescope", "Instrument used to observe distant objects"),
                    ("circuit", "Complete path for electric current"),
                    ("conductor", "Material that allows electricity to flow"),
                    ("insulator", "Material that resists electric current")
                ]
                if "scramble" not in st.session_state:
                    word, clue = random.choice(pairs)
                    st.session_state.scramble = {"word": word, "clue": clue}
                item = st.session_state.scramble
                scrambled = "".join(random.sample(item["word"], len(item["word"])))
                st.markdown(f"### 🧩 Unscramble: `{scrambled}`")
                st.caption(tr("Clue: ") + item["clue"])
                guess = st.text_input(tr('Your word'), key="scramble_guess")
                if st.button(tr('Check word'), key="check_scramble"):
                    if guess.strip().lower() == item["word"]: st.success(tr('Correct! Science vocabulary unlocked.'))
                    else: st.info(tr('Not quite. Use the clue and try again.'))
                if st.button(tr('New word'), key="new_scramble"):
                    word, clue = random.choice(pairs)
                    st.session_state.scramble = {"word": word, "clue": clue}
                    st.rerun()

            else:  # EmojiQuest
                with st.container(key='emojiquest_shell'):
                    # EMOJIQUEST_DASHBOARD_STYLE_V1
                    st.markdown("""
                    <style>
                    /* EMOJIQUEST LOCAL DESIGN ? dashboard-inspired emerald */
                    .st-key-emojiquest_shell .emojiquest-disabled .stButton > button {
                        min-height: 3rem;
                        border-radius: 14px !important;
                        border: 1px solid #78977B !important;
                        background: linear-gradient(180deg,#477653 0%,#315B40 58%,#244B37 100%) !important;
                        color: white !important;
                        font-weight: 700 !important;
                        box-shadow: 0 5px 0 #173B2B, 0 9px 19px rgba(30,62,43,.17), inset 0 1px 0 rgba(255,255,255,.22) !important;
                        transition: transform .16s ease, box-shadow .16s ease !important;
                    }
                    .st-key-emojiquest_shell .emojiquest-disabled .stButton > button:hover {
                        transform: translateY(-2px);
                        filter: brightness(1.08);
                        box-shadow: 0 7px 0 #173B2B, 0 13px 23px rgba(30,62,43,.20) !important;
                    }
                    .st-key-emojiquest_shell .emojiquest-disabled .stButton > button:active {
                        transform: translateY(3px);
                        box-shadow: 0 2px 0 #173B2B !important;
                    }
                    .st-key-emojiquest_shell .stTextInput input {
                        min-height: 3.1rem;
                        border-radius: 14px !important;
                        border: 1px solid #C9D9CB !important;
                        background: white !important;
                    }
                    .st-key-emojiquest_shell .emojiquest-clue-card {
                        position: relative;
                        overflow: hidden;
                        margin: 18px 0 24px;
                        padding: 34px 14px !important;
                        border: 1px solid rgba(255,255,255,.27);
                        border-radius: 25px;
                        background: radial-gradient(ellipse at 50% -15%,rgba(180,218,173,.28),transparent 58%), linear-gradient(145deg,#315B40 0%,#214833 55%,#173B2B 100%);
                        color: white;
                        box-shadow: 0 7px 0 #102D20, 0 16px 32px rgba(30,62,43,.17), inset 0 1px 0 rgba(255,255,255,.22);
                        text-shadow: 0 3px 12px rgba(0,0,0,.15);
                    }
                    .st-key-emojiquest_shell [data-testid="stProgressBar"] {
                        padding: 4px;
                        border-radius: 30px;
                        background: #E6EEE6;
                    }
                    .st-key-emojiquest_shell [data-testid="stProgressBar"] > div > div {
                        border-radius: 30px;
                        background: linear-gradient(90deg,#78977B,#315B40);
                    }
                    .st-key-emojiquest_shell [data-testid="stMetric"] {
                        padding: 13px 15px;
                        border: 1px solid #E1EAE1;
                        border-radius: 15px;
                        background: linear-gradient(145deg,#FFFFFF,#F1F6F0);
                        box-shadow: 0 5px 15px rgba(38,51,43,.055);
                    }
                    @media(max-width:640px) {
                        .st-key-emojiquest_shell .emojiquest-clue-card {
                            padding: 27px 10px !important;
                            border-radius: 21px;
                        }
                    }
                    </style>
                    """, unsafe_allow_html=True)
                    # EMOJIQUEST_REPLACEMENT_V1
                    import random
                    import re


                    # EMOJIQUEST_LIQUID_EMERALD_V1
                    st.markdown("""
                    <style>
                    .stApp:has(.emojiquest-scope) .main {
                        background:
                            radial-gradient(ellipse at 50% 0%, rgba(87,190,139,.12), transparent 48%),
                            linear-gradient(180deg,#F5FAF6 0%,#F9FBF9 55%,#F1F7F2 100%);
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stMainBlockContainer"] {
                        padding-top: 1.8rem;
                        max-width: 1050px;
                    }
                    .emojiquest-scope { height: 0; overflow: hidden; }

                    .emojiquest-hero {
                        position: relative;
                        overflow: hidden;
                        padding: 28px 30px;
                        margin: 4px 0 24px;
                        border-radius: 28px;
                        color: #F2FFF7;
                        border: 1px solid rgba(255,255,255,.22);
                        background:
                            radial-gradient(ellipse at 88% 0%,rgba(126,255,190,.24),transparent 42%),
                            radial-gradient(ellipse at 0% 100%,rgba(48,139,99,.35),transparent 48%),
                            linear-gradient(135deg,#102E24,#174C38 55%,#216849);
                        box-shadow:
                            0 22px 48px rgba(25,76,53,.18),
                            inset 0 1px 0 rgba(255,255,255,.24),
                            inset 0 -2px 5px rgba(0,0,0,.14);
                    }
                    .emojiquest-hero:after {
                        content:"";
                        position:absolute;
                        width:230px;height:230px;
                        right:-85px;top:-125px;
                        border-radius:50%;
                        border:1px solid rgba(220,255,235,.16);
                        box-shadow:0 0 0 24px rgba(220,255,235,.035),
                                   0 0 0 52px rgba(220,255,235,.025);
                        pointer-events:none;
                    }
                    .emojiquest-kicker {
                        color:#A9EBC5;
                        font-size:11px;
                        font-weight:800;
                        letter-spacing:2.4px;
                        text-transform:uppercase;
                    }
                    .emojiquest-title {
                        color:#F4FFF8;
                        font-size:clamp(30px,5vw,43px);
                        line-height:1.08;
                        letter-spacing:-1.8px;
                        font-weight:850;
                        margin:10px 0 8px;
                    }
                    .emojiquest-subtitle {
                        color:rgba(235,255,243,.76);
                        font-size:14px;
                        line-height:1.65;
                        max-width:520px;
                    }
                    .emojiquest-clue-card {
                        position:relative;
                        overflow:hidden;
                        display:flex;
                        min-height:205px;
                        align-items:center;
                        justify-content:center;
                        flex-direction:column;
                        gap:16px;
                        margin:15px 0 22px;
                        padding:30px 18px;
                        border-radius:30px;
                        border:1px solid rgba(255,255,255,.95);
                        background:
                            radial-gradient(ellipse at 50% 0%,rgba(255,255,255,.98),transparent 58%),
                            linear-gradient(145deg,#F0FAF3,#DCEFE2 52%,#EAF5EC);
                        box-shadow:
                            0 18px 38px rgba(38,91,60,.12),
                            0 4px 10px rgba(38,91,60,.07),
                            inset 0 2px 3px rgba(255,255,255,.95),
                            inset 0 -3px 7px rgba(55,118,77,.08);
                    }
                    .emojiquest-clue-card:before {
                        content:"";
                        position:absolute;
                        inset:7px;
                        border-radius:23px;
                        border:1px solid rgba(87,151,108,.17);
                        pointer-events:none;
                    }
                    .emojiquest-clue-label {
                        color:#648773;
                        font-size:10px;
                        font-weight:850;
                        letter-spacing:2.5px;
                        text-transform:uppercase;
                    }
                    .emojiquest-clue {
                        color:#173F2D;
                        font-size:clamp(48px,8vw,76px);
                        line-height:1.35;
                        letter-spacing:5px;
                        text-align:center;
                        filter:drop-shadow(0 5px 3px rgba(36,90,56,.13));
                        animation:emojiquestFloat 3.8s ease-in-out infinite;
                    }
                    @keyframes emojiquestFloat {
                        0%,100% { transform:translateY(0); }
                        50% { transform:translateY(-4px); }
                    }
                    .emojiquest-section-title {
                        color:#244B35;
                        font-size:21px;
                        font-weight:800;
                        letter-spacing:-.5px;
                        margin:8px 0 5px;
                    }
                    .emojiquest-progress-label {
                        color:#567765;
                        font-size:11px;
                        font-weight:800;
                        letter-spacing:1.5px;
                        text-transform:uppercase;
                        margin:12px 0 5px;
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stProgress"] > div > div {
                        background:linear-gradient(90deg,#2F9D69,#7BE5A7,#B0F3C7);
                        border-radius:99px;
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stProgress"] > div {
                        background:#DDECE1;
                        border-radius:99px;
                        height:9px;
                    }
                    .stApp:has(.emojiquest-scope) .emojiquest-disabled .stButton > button {
                        position:relative;
                        overflow:hidden;
                        min-height:49px;
                        padding:10px 20px;
                        border-radius:17px;
                        border:1px solid rgba(255,255,255,.66);
                        color:#F5FFF8;
                        font-weight:800;
                        letter-spacing:.15px;
                        background:
                            linear-gradient(180deg,rgba(255,255,255,.27),transparent 48%),
                            linear-gradient(135deg,#43B77C,#168354 58%,#106744);
                        box-shadow:
                            0 7px 0 #0D5C3B,
                            0 11px 21px rgba(25,119,75,.22),
                            inset 0 1px 0 rgba(255,255,255,.48),
                            inset 0 -2px 3px rgba(0,0,0,.13);
                        transition:transform .16s ease,box-shadow .16s ease,filter .16s ease;
                    }
                    .stApp:has(.emojiquest-scope) .emojiquest-disabled .stButton > button:hover {
                        color:#FFFFFF;
                        border-color:rgba(255,255,255,.8);
                        filter:brightness(1.08) saturate(1.08);
                        transform:translateY(-2px);
                        box-shadow:
                            0 9px 0 #0D5C3B,
                            0 15px 25px rgba(25,119,75,.25),
                            inset 0 1px 0 rgba(255,255,255,.55);
                    }
                    .stApp:has(.emojiquest-scope) .emojiquest-disabled .stButton > button:active {
                        transform:translateY(4px);
                        box-shadow:
                            0 2px 0 #0D5C3B,
                            0 5px 10px rgba(25,119,75,.17),
                            inset 0 2px 4px rgba(0,0,0,.12);
                    }
                    .stApp:has(.emojiquest-scope) .stTextInput input {
                        min-height:53px;
                        border-radius:16px !important;
                        border:1px solid #C9DFD0 !important;
                        background:rgba(255,255,255,.88) !important;
                        color:#173F2D !important;
                        box-shadow:0 5px 15px rgba(40,90,58,.06),
                                   inset 0 1px 2px rgba(255,255,255,.9);
                    }
                    .stApp:has(.emojiquest-scope) .stTextInput input:focus {
                        border-color:#50B982 !important;
                        box-shadow:0 0 0 3px rgba(72,183,122,.14) !important;
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stSelectbox"] > div > div {
                        border-radius:15px;
                        border-color:#C9DFD0;
                        background:rgba(255,255,255,.9);
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stMetric"] {
                        padding:15px 16px;
                        border:1px solid #DCEBE0;
                        border-radius:19px;
                        background:linear-gradient(145deg,#FFFFFF,#F0F8F2);
                        box-shadow:0 8px 20px rgba(38,91,60,.07),
                                   inset 0 1px 0 #FFFFFF;
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stMetricLabel"] {
                        color:#668574;
                        font-weight:750;
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stMetricValue"] {
                        color:#194C33;
                        font-weight:850;
                    }
                    .stApp:has(.emojiquest-scope) [data-testid="stAlert"] {
                        border-radius:16px;
                    }
                    .stApp:has(.emojiquest-scope) hr {
                        border-color:#DCEBE0;
                    }
                    @media(max-width:640px) {
                        .stApp:has(.emojiquest-scope) [data-testid="stMainBlockContainer"] {
                            padding-left:1rem;
                            padding-right:1rem;
                            padding-top:1rem;
                        }
                        .emojiquest-hero {
                            padding:23px 20px;
                            border-radius:23px;
                        }
                        .emojiquest-clue-card {
                            min-height:175px;
                            padding:24px 12px;
                            border-radius:24px;
                        }
                        .emojiquest-clue-card:before { border-radius:18px; }
                        .stApp:has(.emojiquest-scope) .emojiquest-disabled .stButton > button {
                            border-radius:15px;
                        }
                    }
                    @media(prefers-reduced-motion:reduce) {
                        .emojiquest-clue { animation:none; }
                        .stApp:has(.emojiquest-scope) .emojiquest-disabled .stButton > button {
                            transition:none;
                        }
                    }
                    </style>
                    <div class="emojiquest-scope"></div>
                    """, unsafe_allow_html=True)

                    st.markdown("""
                    <div class="emojiquest-hero">
                        <div class="emojiquest-kicker">LIFEBRIDGEAI &nbsp; / &nbsp; ARCADE SERIES</div>
                        <div class="emojiquest-title">EmojiQuest</div>
                        <div class="emojiquest-subtitle">
                            Think beyond the symbols. Decode clever emoji clues,
                            discover hidden countries and words, and build your streak.
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    def normalize_emojiquest(value):
                        return re.sub(r"[^a-z0-9]", "", value.casefold())

                    def em(codes):
                        return "".join(chr(int(code, 16)) for code in codes.split())

                    def make_clue(codes, answer, hint):
                        return (em(codes), answer, hint)

                    emojiquest_bank = {
                        "Easy": [
                            make_clue("1F9CA 1F3DD", "Iceland", "A country whose name sounds like ice + land."),
                            make_clue("1F327 1F38A", "Rainbow", "A colourful arc that can appear after rain."),
                            make_clue("2600 FE0F 1F33B", "Sunflower", "A bright flower associated with the sun."),
                            make_clue("2B50 1F41F", "Starfish", "A sea creature named after something in the sky."),
                            make_clue("1F525 1F98B", "Firefly", "A tiny insect that can glow."),
                            make_clue("2744 FE0F 1F9D1", "Snowman", "A winter figure made from snow."),
                            make_clue("1F9B7 1F9F9", "Toothbrush", "Something used to clean your teeth."),
                            make_clue("1F9B6 1F3C8", "Football", "A popular team sport."),
                            make_clue("1F95E 1F370", "Pancake", "A flat breakfast food."),
                            make_clue("1F9C8 1F98B", "Butterfly", "A colourful insect with wings."),
                            make_clue("1F30A 1F40E", "Seahorse", "A small sea animal."),
                            make_clue("1F4D6 1F41B", "Bookworm", "A word for someone who loves reading."),
                            make_clue("1F964 1F370", "Cupcake", "A small cake baked in a paper cup.")
                        ],
                        "Medium": [
                            make_clue("1F511 1F5A5 FE0F", "Keyboard", "A device used to type on a computer."),
                            make_clue("1F4DD 1F4D6", "Notebook", "A place to write notes."),
                            make_clue("1F319 1F4A1", "Moonlight", "The light seen at night from the moon."),
                            make_clue("1F4A7 1F4A7 2B07 FE0F", "Waterfall", "Water flowing over a steep edge."),
                            make_clue("1F9FA 1F3C0", "Basketball", "A sport played with a ball and a hoop."),
                            make_clue("1F409 1F98B", "Dragonfly", "An insect with a long body and large wings."),
                            make_clue("1F3E0 1F98B", "Housefly", "A common insect often found indoors."),
                            make_clue("1F327 1F9E5", "Raincoat", "Clothing worn in wet weather."),
                            make_clue("1F9C3 1F41F", "Jellyfish", "A soft-bodied sea animal."),
                            make_clue("1F332 1F34E", "Pineapple", "A tropical fruit. Think pine + apple."),
                            make_clue("1F375 1F3FA", "Teapot", "A container used to brew tea."),
                            make_clue("1F4E8 1F4E6", "Mailbox", "A place where letters are delivered."),
                            make_clue("1F9B7 1F4A7", "Toothpaste", "A product used when brushing teeth.")
                        ],
                        "Hard": [
                            make_clue("1F986", "Turkey", "The name of a country is also the name of a bird."),
                            make_clue("1F336 FE0F", "Chile", "A country's name is also a type of spicy pepper."),
                            make_clue("1F9CA 1F3DD", "Iceland", "Its name combines frozen water and land."),
                            make_clue("1F7E2 1F3DD", "Greenland", "Its name combines a colour and land."),
                            make_clue("1F981 1F306", "Singapore", "Think of the famous lion city."),
                            make_clue("1F3DC FE0F 1F53A", "Egypt", "Think of deserts and ancient pyramids."),
                            make_clue("1F998", "Australia", "A country famous for this hopping animal."),
                            make_clue("1F5FE", "Japan", "The emoji shows this country's map."),
                            make_clue("1F341", "Canada", "A maple leaf is a well-known national symbol."),
                            make_clue("26BD 1F389", "Brazil", "Think football and colourful celebrations."),
                            make_clue("1F5FC 1F950", "France", "Think of a famous tower and a pastry."),
                            make_clue("1F32E 1F3BA", "Mexico", "Think tacos and lively music."),
                            make_clue("1F9F5 1F469 1F3DD", "Netherlands", "The clue starts with net, then her, then lands.")
                        ],
                        "Expert": [
                            make_clue("1F9E0 26C8 FE0F", "Brainstorm", "A creative idea session: brain + storm."),
                            make_clue("1F319 1F6B6", "Moonwalk", "A famous dance move: moon + walk."),
                            make_clue("1F480 1F4C5", "Deadline", "The final date for completing something."),
                            make_clue("1F7E2 1F3E0", "Greenhouse", "A glass building for growing plants; green + house."),
                            make_clue("1F4A1 1F3E0", "Lighthouse", "A tower that guides ships at night."),
                            make_clue("1F30D 1F4A5", "Earthquake", "A sudden shaking of the ground."),
                            make_clue("2B50 1F441 FE0F", "Stargazing", "Looking up at stars in the night sky."),
                            make_clue("1F9E0 1F4F1", "Headphone", "A listening device worn on your head."),
                            make_clue("1F91A 1F9F3", "Handshake", "A greeting made with two hands."),
                            make_clue("1F463 1F5A8 FE0F", "Footprint", "A mark left behind by a foot."),
                            make_clue("2600 FE0F 1F4AD", "Daydream", "A pleasant chain of thoughts while awake."),
                            make_clue("2B07 FE0F 1F9CD", "Understand", "A word that can be split into under + stand."),
                            make_clue("1F550 1F4C6", "Timekeeper", "Someone or something that tracks time.")
                        ]
                    }

                    if "emojiquest_run" not in st.session_state:
                        st.session_state.emojiquest_run = None

                    run = st.session_state.emojiquest_run

                    if run is None:
                        st.markdown("### Choose your challenge")
                        level = st.selectbox(
                            "Difficulty",
                            ["Easy", "Medium", "Hard", "Expert"],
                            key="emojiquest_level"
                        )
                        st.caption("Each round has 10 fresh clues. Hints reduce the points for that answer.")
                        if st.button("Start EmojiQuest", type="primary", use_container_width=True):
                            pool = emojiquest_bank[level]
                            questions = random.sample(pool, min(10, len(pool)))
                            st.session_state.emojiquest_run = {
                                "level": level,
                                "questions": questions,
                                "index": 0,
                                "score": 0,
                                "coins": 0,
                                "xp": 0,
                                "streak": 0,
                                "hints_used": [],
                                "answered": False,
                                "last_points": 0,
                                "token": str(__import__("time").time_ns()),
                                "saved": False
                            }
                            st.rerun()

                    else:
                        questions = run["questions"]
                        total = len(questions)
                        index = run["index"]

                        if index >= total:
                            st.balloons()
                            st.markdown("### Quest completed!")
                            st.success("You decoded all the clues. Excellent work!")
                            col1, col2, col3 = st.columns(3)
                            col1.metric("Score", f'{run["score"]} / {total * 150}')
                            col2.metric("Coins", run["coins"])
                            col3.metric("XP earned", run["xp"])

                            if not run["saved"]:
                                execute(
                                    "INSERT INTO attempts(student_id,topic,score,total,attempted_at) VALUES(?,?,?,?,?)",
                                    (
                                        student["student_id"],
                                        "EmojiQuest - " + run["level"],
                                        run["score"],
                                        total * 150,
                                        now_text()
                                    )
                                )
                                run["saved"] = True
                                st.success("Your result has been saved to your progress.")

                            if st.button("Play again", type="primary", use_container_width=True):
                                st.session_state.emojiquest_run = None
                                st.rerun()

                        else:
                            question = questions[index]
                            clue, answer, hint = question
                            hint_used = index in run["hints_used"]

                            st.progress(index / total)
                            st.markdown(
                                f'<div class="emojiquest-progress-label">'
                                f'QUESTION {index + 1} OF {total} '
                                f'&nbsp; / &nbsp; {run["level"].upper()} '
                                f'&nbsp; / &nbsp; STREAK {run["streak"]}'
                                f'</div>',
                                unsafe_allow_html=True
                            )
                            st.markdown(
                                '<div class="emojiquest-section-title">Decode the clue</div>'
                                '<div class="emojiquest-clue-card">'
                                '<div class="emojiquest-clue-label">Read the symbols</div>'
                                '<div class="emojiquest-clue">' + clue + '</div>'
                                '</div>',
                                unsafe_allow_html=True
                            )

                            if not run["answered"]:
                                if st.button(
                                    "Show hint",
                                    key=f'emojiquest_hint_{run["token"]}_{index}'
                                ):
                                    if index not in run["hints_used"]:
                                        run["hints_used"].append(index)
                                    st.rerun()

                                if hint_used:
                                    st.info("Hint: " + hint)

                                answer_key = f'emojiquest_answer_{run["token"]}_{index}'
                                guess = st.text_input(
                                    "Your answer",
                                    placeholder="Type the country or word...",
                                    key=answer_key
                                )

                                if st.button(
                                    "Check answer",
                                    type="primary",
                                    use_container_width=True,
                                    key=f'emojiquest_check_{run["token"]}_{index}'
                                ):
                                    if not guess.strip():
                                        st.warning("Enter your guess first.")
                                    elif normalize_emojiquest(guess) == normalize_emojiquest(answer):
                                        base = 70 if hint_used else 100
                                        bonus = min(run["streak"] * 10, 50)
                                        earned = base + bonus
                                        run["score"] += earned
                                        run["coins"] += max(5, earned // 10)
                                        run["xp"] += 20
                                        run["streak"] += 1
                                        run["last_points"] = earned
                                        run["answered"] = True
                                        st.rerun()
                                    else:
                                        run["streak"] = 0
                                        st.error("Not quite. Try another guess, or use the hint.")

                            else:
                                st.success(f"Correct! The answer is **{answer}**.")
                                st.caption(f'+{run["last_points"]} points  |  +20 XP')
                                if st.button(
                                    "Next clue",
                                    type="primary",
                                    use_container_width=True,
                                    key=f'emojiquest_next_{run["token"]}_{index}'
                                ):
                                    run["index"] += 1
                                    run["answered"] = False
                                    run["last_points"] = 0
                                    st.rerun()

                            st.divider()
                            st.caption(
                                f'Current score: {run["score"]}  |  '
                                f'Coins: {run["coins"]}  |  XP: {run["xp"]}'
                            )
                            if st.button("Exit quest", key=f'emojiquest_exit_{run["token"]}'):
                                st.session_state.emojiquest_run = None
                                st.rerun()


# ---------------------------- PAGE: PROGRESS ----------------------------

elif page == "Progress Detector":
    st.title("Progress Detector")
    if not require_student():
        st.stop()
    attempts = query_all("SELECT * FROM attempts WHERE student_id=? ORDER BY attempted_at", (student["student_id"],))
    tasks = query_all("SELECT * FROM tasks WHERE student_id=?", (student["student_id"],))
    sessions = query_all("SELECT * FROM study_sessions WHERE student_id=? ORDER BY studied_on", (student["student_id"],))
    total_q = sum(x["total"] for x in attempts)
    total_correct = sum(x["score"] for x in attempts)
    accuracy = round(100 * total_correct / total_q) if total_q else 0
    cols = st.columns(3)
    with cols[0]: stat_card("Quiz accuracy", accuracy, "%")
    with cols[1]: stat_card("Quiz attempts", len(attempts))
    with cols[2]: stat_card("Tasks completed", sum(x["completed"] for x in tasks))
    st.subheader("Quiz history")
    if attempts:
        import pandas as pd
        frame = pd.DataFrame([{"Attempt": i+1, "Topic": a["topic"], "Score (%)": round(100*a["score"]/a["total"]), "Date": a["attempted_at"][:10]} for i, a in enumerate(attempts)])
        st.dataframe(frame, use_container_width=True, hide_index=True)
        st.line_chart(frame.set_index("Attempt")["Score (%)"])
    else:
        st.info("Complete a quiz to start building your progress history.")
    st.subheader("Study time")
    with st.form("study_log"):
        subject = st.selectbox("Subject studied", ["Science", "Mathematics", "Social Science", "English", "Computer", "Other"])
        minutes = st.number_input("Minutes studied", min_value=5, max_value=600, value=30, step=5)
        log = st.form_submit_button("Save study session")
    if log:
        execute("INSERT INTO study_sessions(student_id,subject,minutes,studied_on) VALUES(?,?,?,?)",
                (student["student_id"], subject, int(minutes), date.today().isoformat()))
        st.success("Study session saved.")
        st.rerun()
    if sessions:
        st.metric("Total logged study time", f"{sum(x['minutes'] for x in sessions)} minutes")
        import pandas as pd
        study_frame = pd.DataFrame([{"Date": x["studied_on"], "Minutes": x["minutes"], "Subject": x["subject"]} for x in sessions])
        st.bar_chart(study_frame.groupby("Subject")["Minutes"].sum())

# ---------------------------- PAGE: LEADERBOARD ----------------------------

elif page == "Leaderboard":
    st.title("Leaderboard")
    st.caption("Rankings are calculated only from learner profiles saved in this app's local database. They are not global or online rankings.")
    rows = query_all("""
        SELECT s.student_id,s.name,s.grade,
               COALESCE(SUM(a.score),0) AS points,
               COALESCE(SUM(a.total),0) AS questions,
               COUNT(a.id) AS attempts
        FROM students s LEFT JOIN attempts a ON a.student_id=s.student_id
        GROUP BY s.student_id
        ORDER BY points DESC, attempts DESC, s.name COLLATE NOCASE
        LIMIT 50
    """)
    if rows:
        for rank, row in enumerate(rows, 1):
            mark = "🏆" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"#{rank}"
            st.markdown(
                f'<div class="lb-card"><b>{mark} &nbsp; {esc(row["name"])}</b>'
                f'<span class="lb-muted"> · {esc(row["grade"])}</span>'
                f'<div class="lb-muted">{row["points"]} correct answers · {row["attempts"]} quiz attempts · {row["questions"]} questions</div></div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("Create a profile and complete a quiz to appear here.")

# ---------------------------- PAGE: PROFILE ----------------------------

elif page == "My Profile":
    st.title(tr("My Profile"))
    if not require_student():
        with st.form("create_profile_profile"):
            name = st.text_input(tr("Student name"))
            grade = st.selectbox(tr("Class / grade"), ["Class 8", "Class 9", "Class 10", "Class 11", "Class 12", "Other"])
            school = st.text_input(tr("School (optional)"))
            language = st.selectbox(
                tr("Preferred language"),
                list(SUPPORTED_LANGUAGES),
                format_func=lambda code: SUPPORTED_LANGUAGES[code],
            )
            submit = st.form_submit_button(tr("Create profile"))
        if submit:
            if name.strip():
                create_student(name, grade, school, language)
                st.rerun()
            else:
                st.error(tr("Enter your name."))
    else:
        st.markdown('<div class="lb-card">', unsafe_allow_html=True)
        st.write(f"**{tr('Student name')}:**", student["name"])
        st.write(f"**{tr('Student ID')}:**", student["student_id"])
        st.write(f"**{tr('Class')}:**", student["grade"])
        st.write(f"**{tr('School')}:**", student["school"] or tr("Not provided"))
        st.write(f"**{tr('Preferred language')}:**", student["language"])
        st.write(f"**{tr('Profile created')}:**", student["created_at"][:10])
        st.markdown('</div>', unsafe_allow_html=True)
        st.caption(tr("Your information is stored locally in lifebridge_data/lifebridge.db on this computer."))
        with st.form("edit_profile"):
            new_name = st.text_input(tr("Update name"), value=student["name"])
            new_grade = st.selectbox(tr("Update class"), ["Class 8", "Class 9", "Class 10", "Class 11", "Class 12", "Other"], index=["Class 8", "Class 9", "Class 10", "Class 11", "Class 12", "Other"].index(student["grade"]) if student["grade"] in ["Class 8", "Class 9", "Class 10", "Class 11", "Class 12", "Other"] else 5)
            new_school = st.text_input(tr("Update school"), value=student["school"])
            new_language = st.selectbox(
                tr("Update language"),
                list(SUPPORTED_LANGUAGES),
                index=list(SUPPORTED_LANGUAGES).index(student["language"])
                if student["language"] in SUPPORTED_LANGUAGES else 0,
                format_func=lambda code: SUPPORTED_LANGUAGES[code],
            )
            save = st.form_submit_button(tr("Save profile"))
        if save:
            if new_name.strip():
                execute("UPDATE students SET name=?,grade=?,school=?,language=? WHERE student_id=?",
                        (new_name.strip(), new_grade, new_school.strip(), new_language, student["student_id"]))
                st.success(tr("Profile updated."))
                st.rerun()
            else:
                st.error(tr("Name cannot be empty."))



# ---------------------------- PAGE: MERYCLE CHATBOT ----------------------------



elif page == "Calculator":
    import ast
    import math
    import re

    st.markdown("""
    <style>
    .calc-display {
        background: var(--secondary-background-color);
        border: 1px solid rgba(128,128,128,.25);
        border-radius: 18px;
        padding: 20px 22px;
        min-height: 88px;
        text-align: right;
        margin-bottom: 12px;
    }
    .calc-expression {
        color: var(--text-color);
        font-size: 30px;
        font-weight: 600;
        overflow-wrap: anywhere;
    }
    div.stButton > button {
        border-radius: 16px;
        min-height: 48px;
        font-size: 16px;
        font-weight: 500;
    }
    @media (max-width: 640px) {
        .stHorizontalBlock { flex-wrap: nowrap !important; gap: 4px !important; }
        .stHorizontalBlock > [data-testid=column] { min-width: 0 !important; width: 0 !important; flex: 1 1 0% !important; }
        .stHorizontalBlock [data-testid=stButton] button { min-height: 42px !important; padding: 4px 1px !important; font-size: 12px !important; white-space: nowrap !important; border-radius: 10px !important; }
    }
    </style>
    """, unsafe_allow_html=True)

    st.title("Scientific Calculator")
    st.caption("Everyday and scientific calculations in one place.")

    if "calc_expression" not in st.session_state:
        st.session_state.calc_expression = ""

    if "calc_answer" not in st.session_state:
        st.session_state.calc_answer = 0

    if "calc_history" not in st.session_state:
        st.session_state.calc_history = []

    if "calc_degrees" not in st.session_state:
        st.session_state.calc_degrees = True

    def calc_press(value):
        current = st.session_state.calc_expression

        if value == "AC":
            st.session_state.calc_expression = ""
        elif value == "DEL":
            st.session_state.calc_expression = current[:-1]
        elif value == "Ans":
            st.session_state.calc_expression += str(st.session_state.calc_answer)
        elif value == "π":
            st.session_state.calc_expression += "pi"
        elif value == "e":
            st.session_state.calc_expression += "e"
        elif value == "√":
            st.session_state.calc_expression += "sqrt("
        elif value in ("sin", "cos", "tan", "ln", "log", "abs"):
            st.session_state.calc_expression += value + "("
        elif value == "x!":
            st.session_state.calc_expression += "!"
        elif value == "xʸ":
            st.session_state.calc_expression += "^"
        elif value == "EXP":
            st.session_state.calc_expression += "*10^"
        elif value == "Deg/Rad":
            st.session_state.calc_degrees = not st.session_state.calc_degrees
        elif value == "=":
            calculate_expression()
        else:
            st.session_state.calc_expression += value

    def calculate_expression():
        expression = st.session_state.calc_expression.strip()

        if not expression:
            return

        if len(expression) > 200:
            st.error("Expression is too long.")
            return

        expression = expression.replace("×", "*").replace("÷", "/")
        expression = expression.replace("^", "**")
        expression = re.sub(r"(?<=\d)\s*%", "/100", expression)
        expression = re.sub(r"(\d+(?:\.\d+)?)!", r"factorial(\1)", expression)

        if st.session_state.calc_degrees:
            expression = re.sub(
                r"\b(sin|cos|tan)\(([^()]*)\)",
                lambda m: f"{m.group(1)}(radians({m.group(2)}))",
                expression
            )

        allowed_functions = {
            "sqrt": math.sqrt,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "ln": math.log,
            "log": math.log10,
            "abs": abs,
            "factorial": math.factorial,
            "radians": math.radians,
        }

        allowed_names = {
            "pi": math.pi,
            "e": math.e,
            "Ans": st.session_state.calc_answer,
        }

        try:
            tree = ast.parse(expression, mode="eval")

            def evaluate(node, depth=0):
                if depth > 30:
                    raise ValueError("Expression is too complex.")

                if isinstance(node, ast.Expression):
                    return evaluate(node.body, depth + 1)

                if isinstance(node, ast.Constant):
                    if type(node.value) not in (int, float):
                        raise ValueError("Invalid number.")
                    return node.value

                if isinstance(node, ast.Name):
                    if node.id not in allowed_names:
                        raise ValueError("Unknown symbol.")
                    return allowed_names[node.id]

                if isinstance(node, ast.UnaryOp):
                    value = evaluate(node.operand, depth + 1)
                    if isinstance(node.op, ast.UAdd):
                        return value
                    if isinstance(node.op, ast.USub):
                        return -value
                    raise ValueError("Unsupported operation.")

                if isinstance(node, ast.BinOp):
                    left = evaluate(node.left, depth + 1)
                    right = evaluate(node.right, depth + 1)

                    if isinstance(node.op, ast.Add):
                        return left + right
                    if isinstance(node.op, ast.Sub):
                        return left - right
                    if isinstance(node.op, ast.Mult):
                        return left * right
                    if isinstance(node.op, ast.Div):
                        return left / right
                    if isinstance(node.op, ast.Mod):
                        return left % right
                    if isinstance(node.op, ast.Pow):
                        if abs(right) > 12 or abs(left) > 1e12:
                            raise ValueError("Power is outside the allowed range.")
                        return left ** right

                    raise ValueError("Unsupported operation.")

                if isinstance(node, ast.Call):
                    if not isinstance(node.func, ast.Name):
                        raise ValueError("Unsupported function.")
                    function = allowed_functions.get(node.func.id)
                    if function is None or node.keywords or len(node.args) != 1:
                        raise ValueError("Unsupported function or arguments.")
                    return function(evaluate(node.args[0], depth + 1))

                raise ValueError("Invalid expression.")

            result = evaluate(tree)

            if type(result) not in (int, float) or not math.isfinite(result):
                raise ValueError("Result is outside the supported range.")

            if abs(result) > 1e100:
                raise ValueError("Result is too large.")

            st.session_state.calc_answer = result
            formatted = f"{result:,.12g}"
            st.session_state.calc_history.insert(
                0, (st.session_state.calc_expression, formatted)
            )
            st.session_state.calc_history = st.session_state.calc_history[:10]
            st.session_state.calc_expression = formatted

        except ZeroDivisionError:
            st.error("Cannot divide by zero.")
        except (ValueError, SyntaxError, OverflowError):
            st.error("Invalid expression. Please check your calculation.")

    st.markdown(
        f'<div class="calc-display"><div class="calc-expression">'
        f'{st.session_state.calc_expression or "0"}</div></div>',
        unsafe_allow_html=True
    )

    rows = [
        ["Deg/Rad", "x!", "(", ")", "%", "DEL", "AC"],
        ["Inv", "sin", "ln", "7", "8", "9", "÷"],
        ["π", "cos", "log", "4", "5", "6", "×"],
        ["e", "tan", "√", "1", "2", "3", "−"],
        ["Ans", "EXP", "xʸ", "0", ".", "=", "+"],
    ]

    for row_index, row in enumerate(rows):
        columns = st.columns(7, gap="small")
        for column_index, label in enumerate(row):
            with columns[column_index]:
                if label == "Deg/Rad":
                    shown_label = "Deg" if st.session_state.calc_degrees else "Rad"
                elif label == "−":
                    shown_label = "−"
                else:
                    shown_label = label

                st.button(
                    shown_label,
                    key=f"calc_key_{row_index}_{column_index}",
                    use_container_width=True,
                    type="primary" if label == "=" else "secondary",
                    on_click=calc_press,
                    args=(label,)
                )

    if st.session_state.calc_history:
        with st.expander("Calculation history"):
            for old_expression, old_answer in st.session_state.calc_history:
                st.write(f"{old_expression} = **{old_answer}**")

    st.caption("Scientific functions · DEG/RAD · Powers · Percentages · History")

elif page == "Translator":
    st.markdown("## Language Studio")
    st.caption("Natural translations that preserve meaning, context and tone.")
    st.divider()

    languages = [
        "Auto-detect", "English", "Hindi", "Punjabi", "Urdu",
        "Spanish", "French", "German", "Arabic", "Chinese",
        "Japanese", "Korean", "Portuguese", "Russian",
        "Bengali", "Gujarati", "Marathi", "Tamil", "Telugu"
    ]

    source_language = st.selectbox(
        "Translate from",
        languages,
        index=0,
        key="life_translator_source"
    )

    target_language = st.selectbox(
        "Translate into",
        [language for language in languages if language != "Auto-detect"],
        index=0,
        key="life_translator_target"
    )

    translation_text = st.text_area(
        "Enter text to translate",
        height=180,
        max_chars=5000,
        placeholder="Type or paste your text here...",
        key="life_translator_input"
    )

    if st.button("Translate", type="primary"):
        if not translation_text.strip():
            st.warning("Please enter some text first.")
        else:
            language_instruction = (
                "Detect the source language automatically"
                if source_language == "Auto-detect"
                else f"The source language is {source_language}"
            )

            prompt = f"""
Translate the text naturally into {target_language}.
{language_instruction}.

Preserve meaning, intent, tone, names, numbers, punctuation and paragraph formatting. Translate idioms naturally. Do not omit or invent information. Return only the translated text.
TEXT:
{translation_text}
"""

            try:
                with st.spinner("Translating text..."):
                    translated = gemini_generate(prompt, temperature=0.1)

                st.session_state["life_translator_result"] = translated
                st.success("Translation complete.")

            except Exception as error:
                st.error(f"Translation failed: {error}")

    translated_result = st.session_state.get("life_translator_result", "")

    if translated_result:
        st.markdown("### Translation")
        st.text_area(
            "Translated text",
            value=translated_result,
            height=180,
            key="life_translator_output"
        )

elif page == "Merycle Chatbot":

    import html

    st.markdown("""
    <style>
    /* MERYCLE — custom conversation interface */

    .merycle-header {
        display:flex;
        align-items:center;
        justify-content:space-between;
        padding:8px 0 19px;
        margin-bottom:25px;
        border-bottom:1px solid rgba(130,140,155,.16);
    }

    .merycle-brand {
        display:flex;
        flex-direction:column;
        gap:3px;
    }

    .merycle-title {
        font-size:1.22rem;
        font-weight:750;
        letter-spacing:-.7px;
        color:var(--text-color);
    }

    .merycle-subtitle {
        font-size:.76rem;
        color:rgba(130,140,150,.95);
    }

    .merycle-welcome {
        max-width:680px;
        margin:100px auto 65px;
        text-align:center;
    }

    .merycle-welcome h1 {
        font-size:clamp(2rem,5vw,2.8rem)!important;
        line-height:1.18!important;
        letter-spacing:-1.8px!important;
        font-weight:650!important;
        color:var(--text-color)!important;
        margin-bottom:15px!important;
    }

    .merycle-welcome p {
        font-size:.98rem;
        line-height:1.8;
        color:rgba(130,140,150,.95);
        max-width:480px;
        margin:0 auto;
    }

    /* User message bubble */
    .merycle-user-bubble {
        display:block;
        width:fit-content;
        max-width:100%;
        margin:0 0 0 auto;
        padding:12px 18px;
        border-radius:20px 20px 5px 20px;
        background:var(--secondary-background-color);
        border:1px solid rgba(130,145,165,.13);
        color:var(--text-color);
        font-size:.96rem;
        line-height:1.7;
        overflow-wrap:anywhere;
    }

    /* Assistant response */
    .merycle-assistant-label {
        color:rgba(130,140,150,.9);
        font-size:.69rem;
        font-weight:750;
        letter-spacing:1.5px;
        margin:2px 0 9px;
    }

    .merycle-assistant-content {
        font-size:.97rem;
        line-height:1.8;
        color:var(--text-color);
        overflow-wrap:anywhere;
    }

    .merycle-assistant-content p {
        line-height:1.8;
        margin-bottom:12px;
    }

    .merycle-assistant-content ul,
    .merycle-assistant-content ol {
        padding-left:23px;
        margin-bottom:13px;
    }

            /* LIFEBRIDGE_MERYCLE_CHATBOT_MATCH_ASK_COMPOSER_V1 */

    /* Remove the oversized opaque bottom sheet */
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div {
        background: transparent !important;
        border: 0 !important;
        box-shadow: none !important;
        backdrop-filter: none !important;
        -webkit-backdrop-filter: none !important;
    }

    /* Outer Streamlit chat-input area stays completely transparent */
    [data-testid="stChatInput"] {
        box-sizing: border-box !important;
        min-height: 0 !important;
        height: auto !important;
        padding: 0 !important;
        margin: 0 !important;
        border: 0 !important;
        border-radius: 0 !important;
        background: transparent !important;
        box-shadow: none !important;
        backdrop-filter: none !important;
        -webkit-backdrop-filter: none !important;
    }

    /* The actual capsule: compact, rounded and softly translucent */
    [data-testid="stChatInput"] > div {
        box-sizing: border-box !important;
        display: flex !important;
        align-items: center !important;
        min-height: 49px !important;
        height: 49px !important;
        padding: 3px 5px 3px 12px !important;
        border: 1px solid rgba(132,143,137,.48) !important;
        border-radius: 999px !important;
        background: linear-gradient(
            145deg,
            rgba(255,255,255,.91),
            rgba(237,242,238,.88) 52%,
            rgba(226,234,228,.84)
        ) !important;
        box-shadow:
            0 3px 12px rgba(35,52,39,.075),
            0 1px 2px rgba(255,255,255,.95) inset !important;
        backdrop-filter: blur(10px) saturate(145%) !important;
        -webkit-backdrop-filter: blur(10px) saturate(145%) !important;
        transition:
            border-color .2s ease,
            box-shadow .2s ease !important;
    }

    [data-testid="stChatInput"] > div:focus-within {
        border-color: rgba(82,125,96,.68) !important;
        box-shadow:
            0 0 0 3px rgba(91,132,104,.10),
            0 3px 12px rgba(35,52,39,.07) !important;
    }

    /* Remove BaseWeb's separate rectangular textarea border */
    [data-testid="stChatInput"] [data-baseweb="textarea"],
    [data-testid="stChatInput"] [data-baseweb="textarea"]:focus-within,
    [data-testid="stChatInput"] [data-baseweb="textarea"] > div {
        min-height: 36px !important;
        border: 0 !important;
        outline: 0 !important;
        border-radius: 999px !important;
        background: transparent !important;
        box-shadow: none !important;
    }

    /* Match the compact Ask MeryCle text spacing */
    [data-testid="stChatInput"] textarea {
        box-sizing: border-box !important;
        height: 36px !important;
        min-height: 36px !important;
        max-height: 36px !important;
        padding: 8px 8px !important;
        margin: 0 !important;
        border: 0 !important;
        outline: 0 !important;
        border-radius: 999px !important;
        color: #263B30 !important;
        -webkit-text-fill-color: #263B30 !important;
        caret-color: #246C49 !important;
        background: transparent !important;
        box-shadow: none !important;
        font-size: 13px !important;
        line-height: 20px !important;
    }

    [data-testid="stChatInput"] textarea::placeholder {
        color: #819087 !important;
        -webkit-text-fill-color: #819087 !important;
        opacity: 1 !important;
    }

    /* Compact circular emerald send button */
    [data-testid="stChatInput"] button {
        box-sizing: border-box !important;
        width: 38px !important;
        min-width: 38px !important;
        max-width: 38px !important;
        height: 38px !important;
        min-height: 38px !important;
        padding: 0 !important;
        border: 1px solid rgba(255,255,255,.34) !important;
        border-radius: 50% !important;
        background: linear-gradient(
            145deg,
            #789784 0%,
            #456F59 48%,
            #244A39 100%
        ) !important;
        box-shadow:
            0 3px 9px rgba(25,75,46,.22),
            0 1px 1px rgba(255,255,255,.28) inset !important;
        transition:
            transform .2s ease,
            box-shadow .2s ease,
            filter .2s ease !important;
    }

    [data-testid="stChatInput"] button:hover {
        transform: translateY(-1px) scale(1.035) !important;
        filter: brightness(1.08) !important;
        box-shadow:
            0 5px 13px rgba(25,75,46,.27),
            0 1px 1px rgba(255,255,255,.32) inset !important;
    }

    [data-testid="stChatInput"] button:active {
        transform: scale(.96) !important;
    }

    [data-testid="stChatInput"] button svg {
        color: #F2FFF8 !important;
        fill: #F2FFF8 !important;
    }

    @media (prefers-reduced-motion: reduce) {
        [data-testid="stChatInput"] > div,
        [data-testid="stChatInput"] button {
            transition: none !important;
        }
    }

    /* END LIFEBRIDGE_MERYCLE_CHATBOT_MATCH_ASK_COMPOSER_V1 */

    /* Remove default chat avatars if any remain */
    [data-testid="chatAvatarIcon-user"],
    [data-testid="chatAvatarIcon-assistant"] {
        display:none!important;
    }

    [data-testid="stButton"] button {
        border-radius:10px!important;
    }

    @media(max-width:650px) {
        .merycle-welcome {
            margin:65px auto 45px;
        }

        .merycle-user-bubble {
            max-width:100%;
        }
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown(f"""
    <div class="merycle-header">
        <div class="merycle-brand">
            <div class="merycle-title">Merycle</div>
            <div class="merycle-subtitle">{tr('Your personal learning companion')}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    student_id = st.session_state.get("student_id")
    if "merycle_conversation_id" not in st.session_state:
        st.session_state.merycle_conversation_id = None
    recent_chats = query_all("SELECT conversation_id, title, updated_at FROM merycle_conversations WHERE student_id=? ORDER BY updated_at DESC LIMIT 8", (student_id,))
    with st.expander(tr("Recent chats"), expanded=False):
        if not recent_chats:
            st.caption(tr("No saved conversations yet."))
        for chat in recent_chats:
            if st.button(str(chat[1])[:42], key="merycle_open_" + str(chat[0])):
                saved = query_all("SELECT messages_json FROM merycle_conversations WHERE conversation_id=? AND student_id=?", (chat[0], student_id))
                if saved:
                    st.session_state.merycle_messages = json.loads(saved[0][0])
                    st.session_state.merycle_conversation_id = chat[0]
                    st.rerun()
    if "merycle_messages" not in st.session_state:
        st.session_state.merycle_messages = []

    if st.session_state.merycle_messages:
        left, right = st.columns([5, 1])
        with right:
            if st.button(tr("New chat"), key="merycle_clear_chat", use_container_width=True):
                st.session_state.merycle_messages = []
                st.session_state.merycle_conversation_id = None
                st.rerun()

    else:
        st.markdown(f"""
        <div class="merycle-welcome">
            <h1>{tr('What can I help you understand?')}</h1>
            <p>
                {tr('Bring your questions, ideas and curiosity.')}
                {tr('Work through them together.')}
            </p>
        </div>
        """, unsafe_allow_html=True)

    # Render existing conversation with custom left/right alignment.
    for message in st.session_state.merycle_messages:

        if message["role"] == "user":
            left, right = st.columns([1.3, 4.7], gap="small")
            safe_content = html.escape(message["content"]).replace("\\n", "<br>")

            with right:
                st.markdown(
                    f'<div class="merycle-user-bubble">{safe_content}</div>',
                    unsafe_allow_html=True
                )

        else:
            left, right = st.columns([5.2, 0.8], gap="small")

            with left:
                st.markdown(
                    '<div class="merycle-assistant-label">MERYCLE</div>',
                    unsafe_allow_html=True
                )
                st.markdown(message["content"])

    prompt = st.chat_input(
        tr("Message Merycle..."),
        max_chars=3000,
    )

    if prompt:
        st.session_state.merycle_messages.append({
            "role": "user",
            "content": prompt,
        })

        left, right = st.columns([1.3, 4.7], gap="small")
        safe_prompt = html.escape(prompt).replace("\\n", "<br>")

        with right:
            st.markdown(
                f'<div class="merycle-user-bubble">{safe_prompt}</div>',
                unsafe_allow_html=True
            )

        recent_messages = st.session_state.merycle_messages[-12:]

        conversation = "\\n".join(
            f"{'Student' if item['role'] == 'user' else 'Merycle'}: {item['content']}"
            for item in recent_messages
        )

        ai_prompt = f"""
You are Merycle, a friendly, patient and knowledgeable student study assistant.

Your teaching rules:
1. Explain concepts in simple, clear language, using Class 10 level as the default.
2. Reply in the student's selected language: {student['language'] if student is not None else 'English'}.
3. Explain the reasoning step by step instead of giving only the final answer.
4. For maths and science problems, show the method and important steps.
5. Use short examples when they make an explanation easier.
6. If a question is unclear, ask one brief clarifying question.
7. Never invent facts. Admit when you are uncertain.
8. Keep answers organised and easy for students to understand.
9. Help students learn rather than simply encouraging them to copy answers.

Conversation:
{conversation}

Reply to the latest student message as Merycle.
"""

        left, right = st.columns([5.2, 0.8], gap="small")

        with left:
            st.markdown(
                '<div class="merycle-assistant-label">MERYCLE</div>',
                unsafe_allow_html=True
            )

            with st.spinner(tr("Thinking...")):
                try:
                    answer = gemini_generate(ai_prompt, temperature=0.4)
                except Exception as e:
                    print('MERYCLE GEMINI ERROR:', type(e).__name__, str(e), flush=True)
                    answer = (
                        "I'm unable to connect to Gemini right now. "
                        "Please check your internet connection and try again. "
                        "Your question is still visible in this conversation."
                    )
                    st.warning("Merycle couldn't reach the AI service.")

            st.markdown(answer)

        st.session_state.merycle_messages.append({
            "role": "assistant",
            "content": answer,
        })
        conversation_id = st.session_state.merycle_conversation_id
        if not conversation_id:
            conversation_id = uuid.uuid4().hex
            st.session_state.merycle_conversation_id = conversation_id
        saved_at = __import__("datetime").datetime.now().isoformat(timespec="seconds")
        title = next((m["content"] for m in st.session_state.merycle_messages if m["role"] == "user"), "New conversation")[:60]
        save_sql = "INSERT INTO merycle_conversations (conversation_id, student_id, title, messages_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(conversation_id) DO UPDATE SET title=excluded.title, messages_json=excluded.messages_json, updated_at=excluded.updated_at"
        execute(save_sql, (conversation_id, student_id, title, json.dumps(st.session_state.merycle_messages, ensure_ascii=False), saved_at, saved_at))

elif page == "MeryCle Studio":
    render_merycle_studio(student["language"] if student is not None else "English")

elif page == "AgroBridge":
    render_agrobridge(gemini_generate, student, query_all, execute)

# MERYCLE QUICK CHAT FLOATING WIDGET
st.markdown(
    """
    <style>

.st-key-merycle_quick_launcher {
    position: fixed !important;
    right: 12px !important;
    bottom: 12px !important;
    left: auto !important;
    top: auto !important;
    z-index: 99999 !important;
    width: fit-content !important;
    max-width: calc(100vw - 24px) !important;
}
.st-key-merycle_quick_launcher > div[data-testid="stVerticalBlock"] {
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-end !important;
    gap: 10px !important;
}

/* LIFEBRIDGE_MERYCLE_PANEL_GLASS_V2 */

.st-key-merycle_quick_panel {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    width: 380px !important;
    max-width: calc(100vw - 24px) !important;
    color: #26332B !important;
    background:
        radial-gradient(120% 85% at 5% 0%,
            rgba(198,255,220,.56), transparent 48%),
        radial-gradient(90% 100% at 100% 100%,
            rgba(75,190,125,.13), transparent 58%),
        linear-gradient(145deg,
            rgba(250,255,251,.97),
            rgba(235,247,239,.96) 55%,
            rgba(224,241,229,.97)) !important;
    border: 1px solid rgba(151,205,171,.62) !important;
    border-radius: 24px !important;
    padding: 15px !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.9) inset,
        0 -1px 2px rgba(39,91,57,.08) inset,
        0 0 0 1px rgba(65,170,105,.08),
        0 12px 30px rgba(33,91,56,.13),
        0 24px 55px rgba(22,65,39,.18) !important;
    backdrop-filter: blur(10px) saturate(145%) !important;
    -webkit-backdrop-filter: blur(10px) saturate(145%) !important;
}

.st-key-merycle_quick_controls {
    width: 100% !important;
}

.st-key-merycle_quick_controls [data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 9px !important;
}

.st-key-merycle_quick_controls button,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    min-height: 40px !important;
    border: 1px solid rgba(177,255,216,.66) !important;
    border-radius: 14px !important;
    color: #F2FFF8 !important;
    background:
        radial-gradient(120% 100% at 12% 0%,
            rgba(190,255,222,.48), transparent 43%),
        radial-gradient(90% 120% at 100% 100%,
            rgba(0,255,145,.20), transparent 58%),
        linear-gradient(145deg,
            rgba(31,151,99,.92),
            rgba(5,91,60,.94) 48%,
            rgba(3,55,40,.97)) !important;
    box-shadow:
        0 1px 1px rgba(255,255,255,.55) inset,
        0 -1px 2px rgba(0,25,15,.24) inset,
        0 0 0 1px rgba(45,235,144,.12),
        0 5px 12px rgba(0,76,46,.13),
        0 0 17px rgba(35,230,132,.13) !important;
    backdrop-filter: blur(10px) saturate(145%) !important;
    -webkit-backdrop-filter: blur(10px) saturate(145%) !important;
    font-size: 11px !important;
    font-weight: 700 !important;
    letter-spacing: .08px !important;
    text-shadow: 0 1px 2px rgba(0,30,17,.35) !important;
    transition:
        transform .25s cubic-bezier(.2,.75,.25,1),
        box-shadow .25s ease,
        filter .25s ease !important;
}

.st-key-merycle_quick_controls button::before,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button::before {
    content: "";
    position: absolute;
    z-index: 0;
    inset: 0;
    pointer-events: none;
    border-radius: inherit;
    background:
        linear-gradient(112deg,
            rgba(255,255,255,.31) 0%,
            rgba(255,255,255,.12) 17%,
            transparent 39%,
            transparent 72%,
            rgba(167,255,210,.10) 100%),
        linear-gradient(180deg,
            rgba(255,255,255,.17),
            transparent 43%);
}

.st-key-merycle_quick_controls button::after,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button::after {
    content: "";
    position: absolute;
    z-index: 0;
    pointer-events: none;
    inset: 1px;
    border-radius: inherit;
    border: 1px solid rgba(220,255,235,.19);
    box-shadow:
        0 1px 2px rgba(255,255,255,.20) inset,
        0 -1px 2px rgba(0,30,18,.12) inset;
}

.st-key-merycle_quick_controls button > div,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button > div {
    position: relative !important;
    z-index: 1 !important;
}

.st-key-merycle_quick_controls .st-key-merycle_quick_clear button {
    color: #426451 !important;
    text-shadow: none !important;
    border: 1px solid rgba(135,190,151,.62) !important;
    background:
        linear-gradient(145deg,
            rgba(255,255,255,.88),
            rgba(225,244,231,.82)) !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.95) inset,
        0 4px 12px rgba(43,105,66,.09),
        0 0 0 1px rgba(102,175,125,.07) !important;
}

.st-key-merycle_quick_controls button:hover,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button:hover {
    filter: brightness(1.10) saturate(1.12) !important;
    transform: translateY(-2px) !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.68) inset,
        0 -1px 2px rgba(0,25,15,.19) inset,
        0 0 0 1px rgba(50,255,155,.22),
        0 7px 16px rgba(0,90,52,.18),
        0 0 22px rgba(35,245,139,.23) !important;
}

.st-key-merycle_quick_controls .st-key-merycle_quick_clear button:hover {
    color: #315B42 !important;
    background:
        linear-gradient(145deg,
            rgba(255,255,255,.98),
            rgba(215,241,223,.94)) !important;
}

.st-key-merycle_quick_controls button:active,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button:active {
    transform: translateY(1px) scale(.99) !important;
}

.st-key-merycle_quick_messages_view {
    background:
        linear-gradient(145deg,
            rgba(255,255,255,.88),
            rgba(242,250,244,.84)) !important;
    border: 1px solid rgba(174,207,182,.64) !important;
    border-radius: 17px !important;
    padding: 10px 12px !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.9) inset,
        0 5px 16px rgba(41,91,55,.06) !important;
    backdrop-filter: blur(10px) saturate(130%) !important;
    -webkit-backdrop-filter: blur(10px) saturate(130%) !important;
}

.st-key-merycle_quick_messages_view [data-testid="stChatMessage"] {
    background: rgba(230,245,234,.48) !important;
    border: 1px solid rgba(193,220,199,.35) !important;
    border-radius: 13px !important;
    box-shadow: none !important;
    padding: 8px 9px !important;
    margin-bottom: 7px !important;
}

.st-key-merycle_quick_messages_view [data-testid="stMarkdown"] p {
    color: #304638 !important;
    line-height: 1.55 !important;
    margin-bottom: 7px !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] {
    border: 0 !important;
    padding: 0 !important;
    background: transparent !important;
}

.st-key-merycle_quick_panel [data-testid="stTextInput"] {
    margin: 0 !important;
}

.st-key-merycle_quick_panel [data-baseweb="input"] {
    min-height: 46px !important;
    background: rgba(255,255,255,.88) !important;
    border: 1px solid rgba(151,195,162,.65) !important;
    border-radius: 999px !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.95) inset,
        0 3px 10px rgba(37,91,54,.06) !important;
    transition: border-color .2s ease, box-shadow .2s ease !important;
}

.st-key-merycle_quick_panel [data-baseweb="input"]:focus-within {
    border-color: rgba(65,157,99,.85) !important;
    box-shadow:
        0 0 0 3px rgba(67,174,105,.12),
        0 1px 2px rgba(255,255,255,.95) inset !important;
}

.st-key-merycle_quick_panel [data-baseweb="input"] input {
    color: #263F30 !important;
    background: transparent !important;
    padding: 10px 15px !important;
}

.st-key-merycle_quick_panel [data-baseweb="input"] input::placeholder {
    color: #819487 !important;
}

.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button {
    min-height: 44px !important;
    width: 44px !important;
    min-width: 44px !important;
    border-radius: 50% !important;
}

@media (prefers-reduced-motion: reduce) {
    .st-key-merycle_quick_controls button,
    .st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button {
        transition: none !important;
    }
}


/* LIFEBRIDGE_MERYCLE_PANEL_READABLE_TEXT_V1 */

/* Panel-wide readable typography */
.st-key-merycle_quick_panel,
.st-key-merycle_quick_panel [data-testid="stMarkdown"],
.st-key-merycle_quick_panel [data-testid="stMarkdown"] p,
.st-key-merycle_quick_panel [data-testid="stMarkdown"] li,
.st-key-merycle_quick_panel [data-testid="stMarkdown"] span,
.st-key-merycle_quick_panel label,
.st-key-merycle_quick_panel [data-testid="stCaptionContainer"],
.st-key-merycle_quick_panel [data-testid="stCaptionContainer"] p {
    color: #263B30 !important;
    -webkit-text-fill-color: #263B30 !important;
}

/* Conversation text */
.st-key-merycle_quick_messages_view,
.st-key-merycle_quick_messages_view *,
.st-key-merycle_quick_messages_view [data-testid="stMarkdown"] *,
.st-key-merycle_quick_messages_view [data-testid="stChatMessage"] p {
    color: #304638 !important;
    -webkit-text-fill-color: #304638 !important;
}

/* Chat input */
.st-key-merycle_quick_panel [data-baseweb="input"] input {
    color: #263B30 !important;
    -webkit-text-fill-color: #263B30 !important;
    caret-color: #246C49 !important;
}

.st-key-merycle_quick_panel [data-baseweb="input"] input::placeholder {
    color: #718477 !important;
    -webkit-text-fill-color: #718477 !important;
    opacity: 1 !important;
}

/* Emerald control buttons: white text */
.st-key-merycle_quick_controls button,
.st-key-merycle_quick_controls button *,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button,
.st-key-merycle_quick_panel [data-testid="stFormSubmitButton"] button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* Light glass Clear button: dark readable text */
.st-key-merycle_quick_controls .st-key-merycle_quick_clear button,
.st-key-merycle_quick_controls .st-key-merycle_quick_clear button * {
    color: #315B42 !important;
    -webkit-text-fill-color: #315B42 !important;
}


/* LIFEBRIDGE_MERYCLE_APPLE_CHAT_V1 */

/* Remove the old Streamlit chat-message presentation completely */
.st-key-merycle_quick_messages_view [data-testid="stChatMessage"],
.st-key-merycle_quick_messages_view [data-testid="chatAvatarIcon"],
.st-key-merycle_quick_messages_view [data-testid="chatAvatar"],
.st-key-merycle_quick_messages_view [data-testid="stChatMessageAvatar"] {
    display: none !important;
}

/* Message row spacing */
.st-key-merycle_quick_messages_view [data-testid="stHorizontalBlock"] {
    align-items: flex-end !important;
    gap: 0 !important;
    margin: 0 0 9px !important;
}

/* Shared bubble surface */
.st-key-merycle_quick_messages_view [class*="st-key-merycle_quick_user_"] [data-testid="stMarkdownContainer"],
.st-key-merycle_quick_messages_view [class*="st-key-merycle_quick_assistant_"] [data-testid="stMarkdownContainer"] {
    display: block !important;
    width: fit-content !important;
    max-width: 100% !important;
    padding: 10px 13px !important;
    border-radius: 17px !important;
    font-size: 12.5px !important;
    line-height: 1.58 !important;
    overflow-wrap: anywhere !important;
}

/* Student: right-aligned muted sage */
.st-key-merycle_quick_messages_view [class*="st-key-merycle_quick_user_"] [data-testid="stMarkdownContainer"] {
    margin-left: auto !important;
    background: linear-gradient(145deg,
        rgba(220,237,226,.98),
        rgba(202,225,210,.96)) !important;
    border: 1px solid rgba(117,158,131,.34) !important;
    border-bottom-right-radius: 6px !important;
    box-shadow:
        0 3px 10px rgba(38,76,51,.075),
        0 1px 1px rgba(255,255,255,.82) inset !important;
}

/* MeryCle: left-aligned soft ivory */
.st-key-merycle_quick_messages_view [class*="st-key-merycle_quick_assistant_"] [data-testid="stMarkdownContainer"] {
    margin-right: auto !important;
    background: linear-gradient(145deg,
        rgba(255,255,255,.96),
        rgba(247,249,246,.94)) !important;
    border: 1px solid rgba(190,199,190,.42) !important;
    border-bottom-left-radius: 6px !important;
    box-shadow:
        0 3px 11px rgba(35,52,39,.055),
        0 1px 1px rgba(255,255,255,.95) inset !important;
}

/* Consistent readable message typography */
.st-key-merycle_quick_messages_view [data-testid="stMarkdownContainer"],
.st-key-merycle_quick_messages_view [data-testid="stMarkdownContainer"] * {
    color: #304638 !important;
    -webkit-text-fill-color: #304638 !important;
}

.st-key-merycle_quick_messages_view [data-testid="stMarkdownContainer"] p {
    font-size: 12.5px !important;
    line-height: 1.58 !important;
    margin: 0 0 6px !important;
}

.st-key-merycle_quick_messages_view [data-testid="stMarkdownContainer"] p:last-child {
    margin-bottom: 0 !important;
}


/* Unified glass chat composer */
.st-key-merycle_quick_chat_form [data-testid="stForm"] {
    border: 0 !important;
    padding: 0 !important;
    background: transparent !important;
}

.st-key-merycle_quick_chat_form [data-testid="stHorizontalBlock"] {
    position: relative !important;
    display: flex !important;
    align-items: center !important;
    gap: 0 !important;
    min-height: 50px !important;
}

.st-key-merycle_quick_chat_form [data-testid="column"]:first-child {
    width: 100% !important;
    min-width: 100% !important;
    flex: 1 1 100% !important;
}

.st-key-merycle_quick_chat_form [data-testid="column"]:last-child {
    position: absolute !important;
    right: 6px !important;
    top: 50% !important;
    transform: translateY(-50%) !important;
    width: 38px !important;
    min-width: 38px !important;
    max-width: 38px !important;
    flex: 0 0 38px !important;
    z-index: 10 !important;
    padding: 0 !important;
}

.st-key-merycle_quick_chat_form [data-baseweb="input"] {
    width: 100% !important;
    min-height: 49px !important;
    background: rgba(255,255,255,.78) !important;
    border: 1px solid rgba(133,126,158,.38) !important;
    border-radius: 999px !important;
    box-shadow:
        0 3px 12px rgba(35,31,52,.075),
        0 1px 2px rgba(255,255,255,.95) inset !important;
    backdrop-filter: blur(10px) saturate(145%) !important;
    -webkit-backdrop-filter: blur(10px) saturate(145%) !important;
    transition: border-color .2s ease, box-shadow .2s ease !important;
}

.st-key-merycle_quick_chat_form [data-baseweb="input"]:focus-within {
    border-color: rgba(82,125,96,.68) !important;
    box-shadow:
        0 0 0 3px rgba(91,132,104,.10),
        0 3px 12px rgba(35,31,52,.07) !important;
}

.st-key-merycle_quick_chat_form [data-baseweb="input"] input {
    color: #263B30 !important;
    -webkit-text-fill-color: #263B30 !important;
    background: transparent !important;
    padding: 12px 58px 12px 18px !important;
    font-size: 13px !important;
}

.st-key-merycle_quick_chat_form [data-baseweb="input"] input::placeholder {
    color: #819087 !important;
    -webkit-text-fill-color: #819087 !important;
    opacity: 1 !important;
}

.st-key-merycle_quick_chat_form [data-testid="InputInstructions"],
.st-key-merycle_quick_chat_form [data-testid="stInputInstructions"] {
    display: none !important;
}

/* Floating circular emerald send button */
.st-key-merycle_quick_chat_form [data-testid="stFormSubmitButton"] {
    width: 38px !important;
    min-width: 38px !important;
}

.st-key-merycle_quick_chat_form [data-testid="stFormSubmitButton"] button {
    width: 38px !important;
    min-width: 38px !important;
    max-width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: linear-gradient(145deg,
        #789784 0%,
        #47765A 52%,
        #244D3A 100%) !important;
    border: 1px solid rgba(189,235,202,.52) !important;
    box-shadow:
        0 2px 5px rgba(255,255,255,.25) inset,
        0 3px 10px rgba(31,83,52,.25) !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    transition: transform .2s ease, box-shadow .2s ease !important;
}

.st-key-merycle_quick_chat_form [data-testid="stFormSubmitButton"] button:hover {
    transform: scale(1.06) !important;
    box-shadow:
        0 2px 5px rgba(255,255,255,.28) inset,
        0 5px 13px rgba(31,83,52,.30) !important;
}

.st-key-merycle_quick_chat_form [data-testid="stFormSubmitButton"] button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

@media (prefers-reduced-motion: reduce) {
    .st-key-merycle_quick_chat_form [data-testid="stFormSubmitButton"] button {
        transition: none !important;
    }
}

/* END LIFEBRIDGE_MERYCLE_APPLE_CHAT_V1 */


/* END LIFEBRIDGE_MERYCLE_PANEL_READABLE_TEXT_V1 */

/* END LIFEBRIDGE_MERYCLE_PANEL_GLASS_V2 */

.st-key-merycle_quick_toggle {
    width: 68px !important;
    align-self: flex-end !important;
    margin-left: auto !important;
}
/* LIFEBRIDGE_MERYCLE_LIQUID_EMERALD_V1 */
.st-key-merycle_quick_launcher .st-key-merycle_quick_toggle button {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    width: 68px !important;
    min-width: 68px !important;
    height: 68px !important;
    min-height: 68px !important;
    padding: 5px !important;
    border-radius: 15px !important;
    background:
        radial-gradient(circle at 28% 18%, rgba(255,255,255,.20), transparent 42%),
        linear-gradient(145deg, #789784 0%, #557966 27%, #3A6251 61%, #203F35 100%) !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255,255,255,.42) !important;
    box-shadow:
        0 9px 28px rgba(20,63,46,.38),
        0 3px 8px rgba(10,36,28,.28),
        inset 0 1px 2px rgba(255,255,255,.42),
        inset 0 -3px 7px rgba(8,35,25,.38) !important;
    backdrop-filter: blur(10px) saturate(1.3) !important;
    -webkit-backdrop-filter: blur(10px) saturate(1.3) !important;
    font-size: 9px !important;
    font-weight: 750 !important;
    line-height: 1.2 !important;
    text-align: center !important;
    white-space: normal !important;
    transition: transform .25s ease, box-shadow .25s ease, filter .25s ease !important;
}
/* LIFEBRIDGE_MERYCLE_ROUNDED_SQUARE_V1 */
/* LIFEBRIDGE_MERYCLE_WHITE_LABEL_V1 */
.st-key-merycle_quick_launcher .st-key-merycle_quick_toggle button,
.st-key-merycle_quick_launcher .st-key-merycle_quick_toggle button *,
.st-key-merycle_quick_launcher .st-key-merycle_quick_toggle button p,
.st-key-merycle_quick_launcher .st-key-merycle_quick_toggle button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    opacity: 1 !important;
}

.st-key-merycle_quick_toggle button:hover {
    transform: translateY(-3px) scale(1.035) !important;
    filter: brightness(1.06) saturate(1.08) !important;
    box-shadow:
        0 13px 32px rgba(20,63,46,.44),
        0 4px 10px rgba(10,36,28,.32),
        inset 0 1px 2px rgba(255,255,255,.48),
        inset 0 -3px 7px rgba(8,35,25,.42) !important;
}
.st-key-merycle_quick_toggle button:active {
    transform: scale(.96) !important;
}
.st-key-merycle_quick_toggle button:focus-visible {
    outline: 3px solid rgba(116,158,132,.42) !important;
    outline-offset: 4px !important;
}
@media (max-width: 640px) {
    .st-key-merycle_quick_launcher {
        right: 8px !important;
        bottom: 8px !important;
        width: fit-content !important;
    }
    .st-key-merycle_quick_panel {
        width: calc(100vw - 16px) !important;
    }
}

/* LIFEBRIDGE_MERYCLE_LIQUID_COMPOSER_V3 */

/* Refined outer liquid-glass capsule */
.st-key-merycle_quick_panel [data-testid="stForm"] {
    box-sizing: border-box !important;
    width: 100% !important;
    padding: 5px 9px 5px 12px !important;
    margin-top: 8px !important;
    border: 1px solid rgba(132, 143, 137, .48) !important;
    border-radius: 999px !important;
    background:
        linear-gradient(145deg,
            rgba(255,255,255,.91),
            rgba(237,242,238,.80) 52%,
            rgba(222,231,225,.76)) !important;
    box-shadow:
        0 7px 20px rgba(35,55,44,.10),
        0 2px 5px rgba(35,55,44,.06),
        inset 0 1.5px 2px rgba(255,255,255,.98),
        inset 0 -1px 2px rgba(106,120,111,.12) !important;
    backdrop-filter: blur(10px) saturate(145%) !important;
    -webkit-backdrop-filter: blur(10px) saturate(145%) !important;
}

/* Single horizontal composer row */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 0 !important;
    min-height: 42px !important;
    margin: 0 !important;
}

/* Input gets all available space */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="column"]:first-child {
    flex: 1 1 0% !important;
    width: 0 !important;
    min-width: 0 !important;
    padding: 0 !important;
}

/* Reserve room for the inset send button */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="column"]:last-child {
    flex: 0 0 44px !important;
    width: 44px !important;
    min-width: 44px !important;
    padding: 0 !important;
    position: relative !important;
    left: -5px !important;
}

/* Remove every inner rectangular input surface */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] {
    margin: 0 !important;
    padding: 0 !important;
    background: transparent !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] [data-baseweb="input"],
.st-key-merycle_quick_panel [data-testid="stForm"] [data-baseweb="input"]:focus-within,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-baseweb="base-input"] {
    height: 42px !important;
    min-height: 42px !important;
    border: 0 !important;
    outline: 0 !important;
    border-radius: 999px !important;
    background: transparent !important;
    box-shadow: none !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] [data-baseweb="input"] > div {
    border: 0 !important;
    outline: 0 !important;
    background: transparent !important;
    box-shadow: none !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] [data-baseweb="input"] input {
    height: 42px !important;
    padding: 0 8px !important;
    border: 0 !important;
    outline: 0 !important;
    color: #263F30 !important;
    background: transparent !important;
    box-shadow: none !important;
    font-size: 13px !important;
}

/* Hide Streamlit's extra keyboard and character-count hint */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="InputInstructions"],
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stInputInstructions"] {
    display: none !important;
}

/* Premium inset circular emerald send button */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stFormSubmitButton"] {
    margin: 0 !important;
    padding: 0 !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stFormSubmitButton"] button {
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: 39px !important;
    min-width: 39px !important;
    height: 39px !important;
    min-height: 39px !important;
    padding: 0 !important;
    border: 1px solid rgba(255,255,255,.68) !important;
    border-radius: 50% !important;
    background:
        radial-gradient(circle at 29% 17%, rgba(255,255,255,.30), transparent 49%),
        linear-gradient(145deg, #789784 0%, #456F59 52%, #244A39 100%) !important;
    color: #FFFFFF !important;
    box-shadow:
        0 4px 12px rgba(35,83,58,.29),
        inset 0 1px 2px rgba(255,255,255,.46),
        inset 0 -2px 4px rgba(15,48,32,.30) !important;
    transition: transform .18s ease, box-shadow .18s ease !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stFormSubmitButton"] button:hover {
    transform: translateY(-1px) !important;
    box-shadow:
        0 6px 15px rgba(35,83,58,.34),
        inset 0 1px 2px rgba(255,255,255,.48) !important;
}

.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stFormSubmitButton"] button,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stFormSubmitButton"] button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

@media (prefers-reduced-motion: reduce) {
    .st-key-merycle_quick_panel [data-testid="stForm"] button {
        transition: none !important;
    }
}



/* LIFEBRIDGE_MERYCLE_INPUT_BORDER_OVERRIDE_V1 */

/* Remove BaseWeb's inner input border and focus ring */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"],
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="base-input"],
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="base-input"]:focus-within,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"] > div,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"] > div:focus-within,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"] > div > div {
    border: 0 !important;
    border-color: transparent !important;
    outline: 0 !important;
    box-shadow: none !important;
    background: transparent !important;
}

/* Remove decorative pseudo-element borders */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"]::before,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"]::after,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"] > div::before,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] [data-baseweb="input"] > div::after {
    border: 0 !important;
    outline: 0 !important;
    box-shadow: none !important;
    background: transparent !important;
    content: none !important;
}

/* Keep the actual text field clean when focused */
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] input,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] input:focus,
.st-key-merycle_quick_panel [data-testid="stForm"] [data-testid="stTextInput"] input:focus-visible {
    border: 0 !important;
    outline: 0 !important;
    box-shadow: none !important;
    background: transparent !important;
}

/* END LIFEBRIDGE_MERYCLE_INPUT_BORDER_OVERRIDE_V1 */
/* END LIFEBRIDGE_MERYCLE_LIQUID_COMPOSER_V3 */


/* LIFEBRIDGE_MERYCLE_ACTUAL_INPUT_BORDER_FIX_V1 */

/* Target the real keyed form used by MeryCle */
.st-key-merycle_quick_chat_form [data-baseweb="input"],
.st-key-merycle_quick_chat_form [data-baseweb="input"]:focus-within,
.st-key-merycle_quick_chat_form [data-baseweb="base-input"],
.st-key-merycle_quick_chat_form [data-baseweb="base-input"]:focus-within,
.st-key-merycle_quick_chat_form [data-baseweb="input"] > div,
.st-key-merycle_quick_chat_form [data-baseweb="input"] > div:focus-within {
    border: 0 !important;
    border-width: 0 !important;
    border-color: transparent !important;
    outline: 0 !important;
    box-shadow: none !important;
    background: transparent !important;
}

/* Remove any remaining border from the actual text field */
.st-key-merycle_quick_chat_form input,
.st-key-merycle_quick_chat_form input:focus,
.st-key-merycle_quick_chat_form input:focus-visible {
    border: 0 !important;
    outline: 0 !important;
    box-shadow: none !important;
    background: transparent !important;
}

/* END LIFEBRIDGE_MERYCLE_ACTUAL_INPUT_BORDER_FIX_V1 */


/* LIFEBRIDGE_MERYCLE_FLIP_OPEN_ANIMATION_V1 */

/* Give the launcher a 3D stage */
.st-key-merycle_quick_launcher {
    perspective: 900px !important;
    perspective-origin: 100% 100% !important;
}

/* Emerald launcher flips left as the glass panel opens */
.st-key-merycle_quick_launcher:has(.st-key-merycle_quick_panel)
.st-key-merycle_quick_toggle button {
    transform-origin: 50% 50% !important;
    backface-visibility: hidden !important;
    animation: merycle-emerald-roll-in 480ms
        cubic-bezier(.22, .72, .2, 1) both !important;
}

@keyframes merycle-emerald-roll-in {
    0% {
        transform: perspective(700px) translateX(0)
            rotateY(0deg) rotateZ(0deg) scale(1);
    }
    45% {
        transform: perspective(700px) translateX(-20px)
            rotateY(-85deg) rotateZ(-8deg) scale(.92);
    }
    78% {
        transform: perspective(700px) translateX(3px)
            rotateY(9deg) rotateZ(2deg) scale(1.025);
    }
    100% {
        transform: perspective(700px) translateX(0)
            rotateY(0deg) rotateZ(0deg) scale(1);
    }
}

/* Glass panel expands smoothly from the launcher */
.st-key-merycle_quick_launcher:has(.st-key-merycle_quick_panel)
.st-key-merycle_quick_panel {
    transform-origin: bottom right !important;
    animation: merycle-glass-panel-enter 420ms
        cubic-bezier(.18, .82, .22, 1) 100ms both !important;
    will-change: transform, opacity;
}

@keyframes merycle-glass-panel-enter {
    0% {
        opacity: 0;
        transform: translate3d(28px, 18px, 0)
            scale(.90) rotateX(-4deg);
    }
    68% {
        opacity: 1;
        transform: translate3d(-2px, -2px, 0)
            scale(1.012) rotateX(0deg);
    }
    100% {
        opacity: 1;
        transform: translate3d(0, 0, 0)
            scale(1) rotateX(0deg);
    }
}

/* Respect reduced-motion preferences */
@media (prefers-reduced-motion: reduce) {
    .st-key-merycle_quick_launcher:has(.st-key-merycle_quick_panel)
    .st-key-merycle_quick_toggle button,
    .st-key-merycle_quick_launcher:has(.st-key-merycle_quick_panel)
    .st-key-merycle_quick_panel {
        animation: none !important;
        filter: none !important;
        transform: none !important;
    }
}

/* END LIFEBRIDGE_MERYCLE_FLIP_OPEN_ANIMATION_V1 */

</style>
    """,
    unsafe_allow_html=True,
)

st.session_state.setdefault("merycle_quick_messages", [])
st.session_state.setdefault("merycle_quick_open", False)

@st.fragment
def _render_merycle_quick_widget():
    with st.container(key="merycle_quick_launcher"):
        if st.session_state.merycle_quick_open:
            with st.container(key="merycle_quick_panel"):
                with st.container(key="merycle_quick_controls"):
                    control_left, control_right = st.columns([1.65, 1])
                    with control_left:
                        if st.button(
                            "Open Full MeryCle",
                            key="merycle_quick_expand",
                            use_container_width=True,
                        ):
                            set_page("Merycle Chatbot")
                            st.rerun()
                    with control_right:
                        if st.button(
                            "Clear Chat",
                            key="merycle_quick_clear",
                            use_container_width=True,
                        ):
                            st.session_state.merycle_quick_messages = []
                            st.rerun(scope="fragment")

                with st.container(height=250, key="merycle_quick_messages_view"):
                    for message_index, quick_message in enumerate(
                        st.session_state.merycle_quick_messages[-20:]
                    ):
                        message_role = quick_message["role"]
                        message_key = f"merycle_quick_{message_role}_{message_index}"

                        if message_role == "user":
                            message_spacer, message_column = st.columns([1, 4])
                        else:
                            message_column, message_spacer = st.columns([4, 1])

                        with message_column:
                            with st.container(key=message_key):
                                st.markdown(quick_message["content"])

                with st.form("merycle_quick_chat_form", clear_on_submit=True):
                    input_col, send_col = st.columns([1, 0.12])
                    with input_col:
                        quick_prompt = st.text_input(
                            "Ask your question",
                            placeholder="Message MeryCle...",
                            max_chars=2000,
                            label_visibility="collapsed",
                        )
                    with send_col:
                        quick_send = st.form_submit_button("↑", use_container_width=True)

                if quick_send and quick_prompt.strip():
                    st.session_state.merycle_quick_messages.append(
                        {"role": "user", "content": quick_prompt.strip()}
                    )
                    quick_conversation = "\n".join(
                        f"{'Student' if item['role'] == 'user' else 'Merycle'}: {item['content']}"
                        for item in st.session_state.merycle_quick_messages[-20:]
                    )
                    quick_ai_prompt = (
                        "You are Merycle, a friendly, patient and knowledgeable student study assistant.\n\n"
                        "Explain at Class 10 level by default; adapt to English, Hindi or Hinglish; explain reasoning step by step; "
                        "show methods for maths and science; use short examples; ask one brief clarifying question if needed; "
                        "never invent facts; keep answers organised.\n\n"
                        f"Conversation:\n{quick_conversation}\n\nReply to the latest student message."
                    )
                    try:
                        with st.spinner("Merycle is thinking..."):
                            quick_answer = gemini_generate(quick_ai_prompt, temperature=0.4)
                    except Exception as e:
                        print("MERYCLE QUICK CHAT ERROR:", type(e).__name__, str(e), flush=True)
                        quick_answer = "I'm unable to connect right now. Please check your internet connection and try again."
                    st.session_state.merycle_quick_messages.append(
                        {"role": "assistant", "content": quick_answer}
                    )
                    st.rerun(scope="fragment")

        if st.button(
            "Ask MeryCle",
            key="merycle_quick_toggle",
            use_container_width=False,
        ):
            st.session_state.merycle_quick_open = not st.session_state.merycle_quick_open
            st.rerun(scope="fragment")


_render_merycle_quick_widget()
