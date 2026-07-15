from flask import Flask, request, jsonify, render_template, redirect, session, Response, send_file
import sqlite3, datetime, json, io, requests
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

app = Flask(__name__)
app.secret_key = "secret123"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"


# ================= DB =================
def get_db():
    conn = sqlite3.connect("database.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, email TEXT UNIQUE, password_hash TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS conversations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_email TEXT, title TEXT, created_at TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER, role TEXT, content TEXT, created_at TEXT
    )""")
    conn.commit()
    conn.close()

init_db()


# ================= MODEL SELECTOR =================
def choose_model(prompt):
    coding_words = ["code","html","css","python","java","api","function","script","program"]
    return "deepseek-coder:6.7b" if any(w in prompt.lower() for w in coding_words) else "llama3:8b"


# ================= ROUTES =================
@app.route("/")
def landing():
    return render_template("landing.html")

@app.route("/login_page")
def login_page():
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/login_page")
    return render_template("dashboard.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ================= AUTH =================
@app.route("/signup", methods=["POST"])
def signup():
    name = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "").strip()

    if not name or not email or not password:
        return "<h3 style='color:red;'>All fields required</h3><a href='/login_page'>Back</a>"

    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                  (name, email, generate_password_hash(password)))
        conn.commit()
    except:
        conn.close()
        return "<h3 style='color:red;'>User already exists</h3><a href='/login_page'>Back</a>"
    conn.close()
    return redirect("/login_page")

@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "").strip()

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email=?", (email,))
    user = c.fetchone()
    conn.close()

    if user and check_password_hash(user["password_hash"], password):
        session["user"] = email
        return redirect("/dashboard")

    return "<h3 style='color:red;'>Invalid login</h3><a href='/login_page'>Back</a>"


# ================= FORGOT PASSWORD =================
@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "GET":
        return render_template("forgot.html")

    email = request.form.get("email", "").strip()
    new_password = request.form.get("new_password", "").strip()

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email=?", (email,))
    user = c.fetchone()

    if not user:
        conn.close()
        return "<h3 style='color:red;'>Email not registered</h3><a href='/forgot'>Back</a>"

    c.execute("UPDATE users SET password_hash=? WHERE email=?",
              (generate_password_hash(new_password), email))
    conn.commit()
    conn.close()
    return redirect("/login_page")


# ================= ACCOUNT DETAILS =================
@app.route("/account")
def account():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT name,email FROM users WHERE email=?", (session["user"],))
    user = c.fetchone()
    conn.close()

    return jsonify({"name": user["name"], "email": user["email"]}) if user else jsonify({"name":"Unknown","email":""})


# ================= CHAT SYSTEM =================
@app.route("/new_chat", methods=["POST"])
def new_chat():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db()
    c = conn.cursor()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    c.execute("INSERT INTO conversations(user_email,title,created_at) VALUES(?,?,?)",
              (session["user"], "New Chat", now))

    chat_id = c.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"chat_id": chat_id})

@app.route("/chats")
def list_chats():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    search = request.args.get("search", "").strip()

    conn = get_db()
    c = conn.cursor()
    if search:
        c.execute("""SELECT id,title,created_at FROM conversations
                     WHERE user_email=? AND title LIKE ?
                     ORDER BY id DESC""", (session["user"], f"%{search}%"))
    else:
        c.execute("""SELECT id,title,created_at FROM conversations
                     WHERE user_email=? ORDER BY id DESC""", (session["user"],))

    chats = [dict(row) for row in c.fetchall()]
    conn.close()
    return jsonify(chats)

@app.route("/chat/<int:chat_id>")
def load_chat(chat_id):
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db()
    c = conn.cursor()
    c.execute("""SELECT role,content,created_at FROM messages
                 WHERE conversation_id=? ORDER BY id ASC""", (chat_id,))
    msgs = [dict(row) for row in c.fetchall()]
    conn.close()
    return jsonify(msgs)

@app.route("/rename_chat", methods=["POST"])
def rename_chat():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    chat_id = data.get("chat_id")
    title = data.get("title", "").strip()

    if not chat_id or not title:
        return jsonify({"error": "Missing data"}), 400

    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE conversations SET title=? WHERE id=? AND user_email=?",
              (title, chat_id, session["user"]))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

@app.route("/delete_chat/<int:chat_id>", methods=["DELETE"])
def delete_chat(chat_id):
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM messages WHERE conversation_id=?", (chat_id,))
    c.execute("DELETE FROM conversations WHERE id=? AND user_email=?",
              (chat_id, session["user"]))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# ================= EXPORT PDF =================
@app.route("/export_pdf/<int:chat_id>")
def export_pdf(chat_id):
    if "user" not in session:
        return redirect("/login_page")

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT title FROM conversations WHERE id=? AND user_email=?",
              (chat_id, session["user"]))
    chat = c.fetchone()

    if not chat:
        conn.close()
        return "Chat not found"

    c.execute("SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id ASC", (chat_id,))
    msgs = c.fetchall()
    conn.close()

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    y = height - 60
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, y, f"Chat Export: {chat['title']}")
    y -= 30

    for m in msgs:
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(50, y, f"{m['role'].upper()}:")
        y -= 18

        pdf.setFont("Helvetica", 11)
        for line in m["content"].split("\n"):
            if y < 60:
                pdf.showPage()
                y = height - 60
                pdf.setFont("Helvetica", 11)
            pdf.drawString(70, y, line[:120])
            y -= 15
        y -= 10

    pdf.save()
    buffer.seek(0)

    return send_file(buffer, as_attachment=True,
                     download_name="chat_export.pdf",
                     mimetype="application/pdf")


# ================= STREAM GENERATE =================
@app.route("/generate_stream", methods=["POST"])
def generate_stream():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    prompt = data.get("prompt", "").strip()
    chat_id = data.get("chat_id")
    model = data.get("model") or choose_model(prompt)

    if not chat_id:
        return jsonify({"error": "chat_id missing"}), 400
    if not prompt:
        return jsonify({"error": "prompt missing"}), 400

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()
    c = conn.cursor()
    c.execute("INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)",
              (chat_id, "user", prompt, now))
    conn.commit()
    conn.close()

    def stream():
        full = ""
        try:
            r = requests.post(OLLAMA_URL, json={
                "model": model,
                "prompt": prompt,
                "stream": True,
                "options": {"temperature": 0.6, "num_predict": 800}
            }, stream=True)

            if r.status_code != 200:
                yield "\n⚠️ Ollama server error"
                return

            for line in r.iter_lines():
                if not line:
                    continue
                try:
                    chunk = json.loads(line.decode("utf-8"))
                    token = chunk.get("response", "")
                    full += token
                    yield token
                    if chunk.get("done"):
                        break
                except:
                    continue

            conn2 = get_db()
            c2 = conn2.cursor()
            c2.execute("INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)",
                       (chat_id, "assistant", full, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

            c2.execute("""UPDATE conversations SET title=?
                          WHERE id=? AND title='New Chat'""", (prompt[:40], chat_id))

            conn2.commit()
            conn2.close()

        except Exception as e:
            yield f"\n⚠️ Error: {str(e)}"

    return Response(stream(), mimetype="text/plain")


# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True)
