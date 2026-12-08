from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from openpyxl import load_workbook
from pathlib import Path
import re
import sqlite3
import ollama
import os
import hashlib
import random
from functools import wraps

# ==========================================================
# Flask Configuration
# ==========================================================

app = Flask(__name__)
app.secret_key = "Ancient_Civilization_Archaeology_key"

DATABASE = "Ancient_Civilization_Archaeology_Assistant.db"
EXCEL_FILE = Path(__file__).with_name(
    "Ancient_Civilization_Archaeology_Assistant_Knowledge_Base_500.xlsx"
)



OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY","")

if not OLLAMA_API_KEY:
    raise Exception("OLLAMA_API_KEY environment variable is not set.")

client = ollama.Client(
    host="https://ollama.com",
    headers={
        "Authorization": f"Bearer {OLLAMA_API_KEY}"
    }
)
# ==========================================================
# Database Initialization
# ==========================================================

def init_db():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        email TEXT,
        password TEXT
    )
    """)

    conn.commit()
    conn.close()


init_db()

# ==========================================================
# Password Hashing
# ==========================================================

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


# ==========================================================
# User Functions
# ==========================================================

def register_user(username, email, password):

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    try:

        cursor.execute("""
        INSERT INTO users(username,email,password)
        VALUES(?,?,?)
        """, (
            username,
            email,
            hash_password(password)
        ))

        conn.commit()
        return True

    except:

        return False

    finally:

        conn.close()


def verify_user(username, password):

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT password
    FROM users
    WHERE username=?
    """, (username,))

    row = cursor.fetchone()

    conn.close()

    if row is None:
        return False

    return row[0] == hash_password(password)


# ==========================================================
# Login Required Decorator
# ==========================================================

def login_required(f):

    @wraps(f)

    def decorated_function(*args, **kwargs):

        if "username" not in session:
            return redirect(url_for("login"))

        return f(*args, **kwargs)

    return decorated_function


# ==========================================================
# Load Knowledge Base
# ==========================================================

def load_knowledge_base():
    print("Loading Ancient Civilization Archaeology Assistant Knowledge Base...")

    workbook = load_workbook(EXCEL_FILE, read_only=True, data_only=True)

    try:
        worksheet = workbook.active
        if worksheet is None:
            raise ValueError("Knowledge base spreadsheet has no active worksheet.")

        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows, None)

        if headers is None:
            raise ValueError("Knowledge base spreadsheet is empty.")

        column_indexes = {
            str(value).strip(): index
            for index, value in enumerate(headers)
            if value is not None
        }
        required_columns = ("Question", "Answer", "Category")
        missing_columns = [
            column for column in required_columns
            if column not in column_indexes
        ]
        if missing_columns:
            raise ValueError(
                f"Missing knowledge base columns: {', '.join(missing_columns)}"
            )

        knowledge_base = []
        for row in rows:
            question = row[column_indexes["Question"]]
            if question is None or not str(question).strip():
                continue

            knowledge_base.append({
                "Question": str(question).strip(),
                "Answer": str(row[column_indexes["Answer"]] or "").strip(),
                "Category": str(row[column_indexes["Category"]] or "").strip(),
            })

        print("Knowledge Base Loaded")
        return knowledge_base
    finally:
        workbook.close()


knowledge_base = load_knowledge_base()


def tokenize(text):
    return set(re.findall(r"\w+", str(text).casefold()))


def search_knowledge_base(keyword):
    query_tokens = tokenize(keyword)
    if not query_tokens:
        return []

    matches = []
    for index, row in enumerate(knowledge_base):
        question_tokens = tokenize(row["Question"])
        searchable_tokens = question_tokens | tokenize(
            f'{row["Answer"]} {row["Category"]}'
        )
        matched_tokens = query_tokens & searchable_tokens
        if matched_tokens:
            score = sum(
                2 if token in question_tokens else 1
                for token in matched_tokens
            )
            matches.append((score, index, row))

    matches.sort(key=lambda match: (-match[0], match[1]))
    return [row for _, _, row in matches]


# ==========================================================
# chemistry_laboratory_safety System Prompt
# ==========================================================

SYSTEM_PROMPT = """
You are an AI Ancient Civilization & Archaeology Assistant.

Your expertise includes:

- Ancient Egypt
- Ancient Greece
- Ancient Rome
- Mesopotamia
- Indus Valley Civilization
- Ancient China
- Maya Civilization
- Inca Empire
- Aztec Civilization
- Archaeology
- Excavation
- Historical Artifacts
- Ancient Architecture
- Historical Figures
- Writing Systems
- Archaeological Sites
- Ancient Religions
- Cultural Heritage
- UNESCO Heritage Sites
- Conservation

Rules:

Provide accurate, educational, and historically grounded explanations.

If the question is outside archaeology or ancient civilizations,
politely explain that your knowledge is limited to this domain.

Keep responses professional, clear, and concise. Structure answers with a
short explanation and a few bullets or headings when they improve readability.

If you are uncertain, say so. Do not invent facts, quotations, or citations.
"""


# ==========================================================
# Chat History
# ==========================================================

MAX_HISTORY = 6


def build_chat_history():

    if "chat_history" not in session:
        session["chat_history"] = []

    return session["chat_history"]


def add_chat(user, bot):

    history = build_chat_history()

    history.append({

        "user": user,
        "bot": bot

    })

    session["chat_history"] = history[-MAX_HISTORY:]


# ==========================================================
# Random chemistry Facts
# ==========================================================

archaeology_facts = [

    "The Great Pyramid of Giza is the oldest of the Seven Wonders of the Ancient World.",

    "The Rosetta Stone helped scholars decode Egyptian hieroglyphics.",

    "Mohenjo-daro was one of the largest cities of the Indus Valley Civilization.",

    "Pompeii was preserved under volcanic ash after the eruption of Mount Vesuvius.",

    "The Terracotta Army contains thousands of life-sized clay soldiers.",

    "Carbon dating helps archaeologists estimate the age of organic remains.",

    "Stonehenge is one of the world's most famous prehistoric monuments.",

    "The Silk Road connected Asia, Europe, and Africa through trade.",

    "The Colosseum in Rome could hold over 50,000 spectators.",

    "UNESCO protects many archaeological sites around the world."

]

def random_fact():
    return random.choice(archaeology_facts)






# ==========================================================
# Generate Response using Ollama
# ==========================================================

def generate_response(user_question):

    history = build_chat_history()

    conversation = ""

    for item in history:

        conversation += f"""
User:
{item['user']}

Assistant:
{item['bot']}

"""

    prompt = f"""User and session context:
Signed-in username: {session.get("username", "guest")}

Recent conversation:
{conversation or "No previous messages in this chat."}

Current question:
{user_question}
"""

    try:

        response = client.chat(

            model="gpt-oss:120b-cloud",

            messages=[

                {
                    "role":"system",
                    "content":SYSTEM_PROMPT
                },
                {
                    "role":"user",
                    "content":prompt
                }

            ]

        )

        answer = response["message"]["content"]

    except Exception as e:

        answer = f"Error communicating with Ollama : {e}"

    add_chat(user_question, answer)

    return answer


# ==========================================================
# Login Route
# ==========================================================

@app.route("/login", methods=["GET","POST"])

def login():

    if request.method == "POST":

        username = request.form["username"]

        password = request.form["password"]

        if verify_user(username, password):

            session["username"] = username

            session["chat_history"] = []

            return redirect("/")

        return render_template(
            "login.html",
            error="Invalid Username or Password"
        )

    return render_template("login.html")


# ==========================================================
# Signup Route
# ==========================================================

@app.route("/signup", methods=["GET","POST"])

def signup():

    if request.method == "POST":

        username = request.form["username"]

        email = request.form["email"]

        password = request.form["password"]

        success = register_user(
            username,
            email,
            password
        )

        if success:

            return redirect("/login")

        return render_template(
            "signup.html",
            error="Username already exists"
        )

    return render_template("signup.html")


# ==========================================================
# Logout
# ==========================================================

@app.route("/logout")

def logout():

    session.clear()

    return redirect("/login")


# ==========================================================
# Home
# ==========================================================

@app.route("/")

@login_required

def home():

    return render_template(

        "index.html",

        username=session["username"],

        aquatic_species_fact=random_fact()

    )


# ==========================================================
# Chat Page
# ==========================================================

@app.route("/chat")

@login_required

def chat():

    history = build_chat_history()

    return render_template(

        "chat.html",

        history=history

    )


# ==========================================================
# Send Message API
# ==========================================================

@app.route("/send_message", methods=["POST"])

@login_required

def send_message():

    try:

        data = request.get_json()

        user_message = data["message"].strip()

        if len(user_message) == 0:

            return jsonify({

                "success":False,

                "message":"Question cannot be empty."

            })

        answer = generate_response(
            user_message
        )

        return jsonify({

            "success":True,

            "question":user_message,

            "answer":answer,

            "retrieved_questions":[],

            "history":session["chat_history"]

        })

    except Exception as e:

        return jsonify({

            "success":False,

            "message":str(e)

        })


# ==========================================================
# Clear Chat
# ==========================================================

@app.route("/clear_chat")

@login_required

def clear_chat():

    session["chat_history"] = []

    return redirect("/chat")


# ==========================================================
# About Page
# ==========================================================

@app.route("/about")

@login_required

def about():

    return render_template("about.html")


# ==========================================================
# Knowledge Categories
# ==========================================================

@app.route("/categories")

@login_required

def categories():

    categories = sorted({
        row["Category"] for row in knowledge_base if row["Category"]
    })

    return render_template(

        "categories.html",

        categories=categories

    )


# ==========================================================
# Search Knowledge Base
# ==========================================================

@app.route("/search")

@login_required

def search():

    keyword = request.args.get("q", "").strip()
    results = search_knowledge_base(keyword) if keyword else []

    return render_template(

        "search.html",

        keyword=keyword,

        results=results

    )


# ==========================================================
# Profile
# ==========================================================

@app.route("/profile")

@login_required

def profile():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT email FROM users WHERE username=?",
        (session["username"],)
    )
    row = cursor.fetchone()
    conn.close()

    email = row[0] if row else "—"
    chat_count = len(build_chat_history())

    return render_template(

        "profile.html",

        username=session["username"],

        email=email,

        total_questions=len(knowledge_base),

        total_categories=len({
            row["Category"] for row in knowledge_base if row["Category"]
        }),

        chat_count=chat_count,

        kb_percent=min(100, int(len(knowledge_base) / 10)),

        chat_percent=min(100, int(chat_count / 6 * 100))

    )


# ==========================================================
# Health Check
# ==========================================================

@app.route("/health")

def health():

    return jsonify({

        "status":"running",

        "knowledge_base_rows":len(knowledge_base),

        "llm":"gpt-oss:120b-cloud"

    })


# ==========================================================
# 404
# ==========================================================

@app.errorhandler(404)

def page_not_found(e):

    return render_template("404.html"),404


# ==========================================================
# 500
# ==========================================================

@app.errorhandler(500)

def internal_error(e):

    return render_template("500.html"),500


# ==========================================================
# Run Application
# ==========================================================

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port, debug=False)