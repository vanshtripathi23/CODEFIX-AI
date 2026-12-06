import os, sqlite3
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import requests

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-deployment")
DATABASE = os.environ.get("DATABASE_PATH", "codefix.db")

def db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, language TEXT NOT NULL, code TEXT NOT NULL, result TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id))")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "info")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def local_checks(language, code):
    notes = []
    if language == "C":
        if code.count("{") != code.count("}"): notes.append("Opening and closing braces do not match.")
        if "#include" not in code: notes.append("No #include line was found; check whether a header such as stdio.h is needed.")
        if "main(" not in code: notes.append("A main() function was not found.")
    elif language == "Python":
        if code.count("(") != code.count(")"): notes.append("Opening and closing parentheses do not match.")
        if code.count("[") != code.count("]"): notes.append("Opening and closing square brackets do not match.")
    else:
        notes.append("Local checks are limited for this language.")
    if not notes: notes.append("No obvious issue was found by these basic checks. This does not prove the program is correct.")
    return "\n".join("• " + item for item in notes)

def analyze_with_ai(language, code, goal):
    api_key = os.environ.get("GEMINI_API_KEY")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        return None, "AI is not connected yet. The project owner must add GEMINI_API_KEY in the hosting service settings."
    prompt = f"""You are CodeFix AI, a careful programming tutor for beginners.
Review this {language} code. Intended behaviour: {goal or 'Not provided'}.
Use headings: Overall result; Possible errors (separate definite errors from possible issues); Beginner-friendly explanation; Suggested corrected code; One learning tip.
Do not claim you executed the code or invent runtime output. If no issue is apparent, say so honestly.
Code:
{code}"""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        response = requests.post(url, params={"key": api_key},
            json={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.2}}, timeout=45)
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"], None
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return None, "AI service unavailable. Check the private API key, model setting, and hosting logs."

@app.route("/")
def index(): return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        if not 3 <= len(username) <= 30: flash("Username must be 3–30 characters.", "error")
        elif len(password) < 8: flash("Password must contain at least 8 characters.", "error")
        else:
            try:
                with db() as conn:
                    conn.execute("INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)",
                        (username,generate_password_hash(password),datetime.utcnow().isoformat()))
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("That username is already taken.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username=request.form.get("username","").strip()
        password=request.form.get("password","")
        with db() as conn: user=conn.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
        if user and check_password_hash(user["password_hash"],password):
            session.clear(); session["user_id"]=user["id"]; session["username"]=user["username"]
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard(): return render_template("dashboard.html")

@app.route("/analyze", methods=["POST"])
@login_required
def analyze():
    language=request.form.get("language","C")
    code=request.form.get("code","")
    goal=request.form.get("goal","").strip()
    if language not in ["C","Python","Java","JavaScript"]: language="C"
    if not code.strip(): flash("Paste some code first.", "error"); return redirect(url_for("dashboard"))
    if len(code)>12000: flash("Please keep code under 12,000 characters.", "error"); return redirect(url_for("dashboard"))
    ai_result, ai_error=analyze_with_ai(language,code,goal)
    result=ai_result or ("LOCAL PRELIMINARY CHECKS\n\n"+local_checks(language,code)+"\n\n"+ai_error+"\n\nThese checks are limited; the program was not compiled or executed.")
    with db() as conn:
        conn.execute("INSERT INTO history(user_id,language,code,result,created_at) VALUES(?,?,?,?,?)",
            (session["user_id"],language,code,result,datetime.utcnow().isoformat(timespec="seconds")))
    return render_template("result.html",language=language,result=result)

@app.route("/history")
@login_required
def history():
    with db() as conn:
        rows=conn.execute("SELECT language,code,result,created_at FROM history WHERE user_id=? ORDER BY id DESC LIMIT 30",(session["user_id"],)).fetchall()
    return render_template("history.html",rows=rows)

@app.route("/practice")
@login_required
def practice():
    exercises=[
      {"language":"C","title":"Find the missing semicolon","code":"#include <stdio.h>\nint main() {\n    printf(\"Hello, world!\")\n    return 0;\n}","hint":"Check the end of the printf statement."},
      {"language":"Python","title":"Fix the indentation","code":"age = 18\nif age >= 18:\nprint(\"Eligible\")","hint":"Indent the statement inside the if block."},
      {"language":"Java","title":"Complete the statement","code":"public class Main {\n public static void main(String[] args) {\n  System.out.println(\"Hello\")\n }\n}","hint":"Check the end of the println statement."}
    ]
    return render_template("practice.html",exercises=exercises)

@app.route("/about")
def about(): return render_template("about.html")

@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="SAMEORIGIN"
    response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
    return response

with app.app_context(): init_db()
if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=False)
