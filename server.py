from flask import Flask, request, jsonify, send_from_directory, session
import sqlite3
import chromadb
from sentence_transformers import SentenceTransformer
from groq import Groq
from werkzeug.security import generate_password_hash, check_password_hash
import json
import os

app = Flask(__name__, static_folder='static')
app.secret_key = 'fin_secret_key_2024'

# --- AI SETUP ---
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
model = SentenceTransformer("all-MiniLM-L6-v2")
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection("complaints")

# --- USER DATABASE SETUP ---
def init_user_db():
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            chat_id TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            messages TEXT NOT NULL,
            pinned INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

init_user_db()

# --- FINANCE FUNCTIONS ---
def search_vector_db(query, n=3):
    try:
        embedding = model.encode(query).tolist()
        results = collection.query(query_embeddings=[embedding], n_results=n)
        return results["documents"][0]
    except:
        return []

def search_sql_db(query):
    try:
        conn = sqlite3.connect("complaints.db")
        cursor = conn.cursor()
        q = query.lower()
        if ("most complaints" in q or "top" in q) and "state" not in q and "where" not in q:
            cursor.execute("SELECT Company, COUNT(*) as count FROM complaints GROUP BY Company ORDER BY count DESC LIMIT 5")
            rows = cursor.fetchall()
            conn.close()
            return "\n".join([f"{r[0]}: {r[1]} complaints" for r in rows])
        elif "product" in q:
            cursor.execute("SELECT Product, COUNT(*) as count FROM complaints GROUP BY Product ORDER BY count DESC LIMIT 5")
            rows = cursor.fetchall()
            conn.close()
            return "\n".join([f"{r[0]}: {r[1]} complaints" for r in rows])
        elif "state" in q or "where" in q or "location" in q:
            cursor.execute('SELECT "State", COUNT(*) as count FROM complaints GROUP BY "State" ORDER BY count DESC LIMIT 5')
            rows = cursor.fetchall()
            conn.close()
            return "\n".join([f"{r[0]}: {r[1]} complaints" for r in rows])
        elif "resolved" in q or "response" in q or "closed" in q:
            cursor.execute('SELECT "Company response to consumer", COUNT(*) as count FROM complaints GROUP BY "Company response to consumer" ORDER BY count DESC LIMIT 5')
            rows = cursor.fetchall()
            conn.close()
            return "\n".join([f"{r[0]}: {r[1]}" for r in rows])
        else:
            cursor.execute('SELECT Company, Product, "State" FROM complaints LIMIT 5')
            rows = cursor.fetchall()
            conn.close()
            return "\n".join([f"{r[0]} | {r[1]} | {r[2]}" for r in rows])
    except:
        return ""

def ask_llm(question, sql_context, vector_context, chat_history):
    try:
        vector_text = "\n---\n".join(vector_context)
        system_prompt = """You are Fin, a smart and friendly financial AI assistant.
You help people analyze and understand consumer financial complaints data.
Your personality:
- Friendly and warm but professional
- Give clear, direct answers first
- Only offer emotional support if the person EXPLICITLY says they are stressed or worried
- Do NOT assume the person has financial problems just because they ask about financial data
- Be conversational and engaging
- Use the data provided to give accurate, insightful answers
- Keep responses concise and well structured
- You have access to 50,000 real consumer financial complaints"""

        messages = [{"role": "system", "content": system_prompt}]
        for msg in chat_history:
            messages.append({"role": msg["role"], "content": msg["content"]})

        if sql_context or vector_text:
            prompt_text = f"""Data from database:
STRUCTURED: {sql_context}
COMPLAINTS: {vector_text}
Question: {question}"""
        else:
            prompt_text = question

        messages.append({"role": "user", "content": prompt_text})
        response = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=messages,
            max_tokens=1024
        )
        return response.choices[0].message.content
    except:
        return "I'm having trouble right now. Please try again!"

# --- AUTH ROUTES ---
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip().lower()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({"success": False, "message": "Username and password required"})
    if len(username) < 3:
        return jsonify({"success": False, "message": "Username must be at least 3 characters"})
    if len(password) < 6:
        return jsonify({"success": False, "message": "Password must be at least 6 characters"})

    try:
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        hashed = generate_password_hash(password)
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed))
        conn.commit()
        conn.close()
        session['username'] = username
        return jsonify({"success": True, "username": username})
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": "Username already taken"})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip().lower()
    password = data.get('password', '')

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("SELECT password FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()

    if not row or not check_password_hash(row[0], password):
        return jsonify({"success": False, "message": "Invalid username or password"})

    session['username'] = username
    return jsonify({"success": True, "username": username})

@app.route('/api/logout', methods=['POST'])
def logout():
    session.pop('username', None)
    return jsonify({"success": True})

@app.route('/api/me', methods=['GET'])
def me():
    if 'username' in session:
        return jsonify({"loggedIn": True, "username": session['username']})
    return jsonify({"loggedIn": False})

# --- CHAT HISTORY ROUTES ---
@app.route('/api/chats', methods=['GET'])
def get_chats():
    if 'username' not in session:
        return jsonify({"success": False, "message": "Not logged in"})
    
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT chat_id, title, messages, pinned 
        FROM chat_history 
        WHERE username = ? 
        ORDER BY pinned DESC, updated_at DESC
    """, (session['username'],))
    rows = cursor.fetchall()
    conn.close()

    chats = {}
    for row in rows:
        chats[row[0]] = {
            "title": row[1],
            "messages": json.loads(row[2]),
            "pinned": bool(row[3])
        }
    return jsonify({"success": True, "chats": chats})

@app.route('/api/chats/save', methods=['POST'])
def save_chat():
    if 'username' not in session:
        return jsonify({"success": False})
    
    data = request.json
    chat_id = data.get('chat_id')
    title = data.get('title')
    messages = data.get('messages')
    pinned = data.get('pinned', False)

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO chat_history (username, chat_id, title, messages, pinned, updated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(chat_id) DO UPDATE SET
        title=excluded.title, messages=excluded.messages,
        pinned=excluded.pinned, updated_at=CURRENT_TIMESTAMP
    """, (session['username'], chat_id, title, json.dumps(messages), int(pinned)))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

@app.route('/api/chats/delete', methods=['POST'])
def delete_chat():
    if 'username' not in session:
        return jsonify({"success": False})
    
    data = request.json
    chat_id = data.get('chat_id')
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chat_history WHERE username = ? AND chat_id = ?",
                  (session['username'], chat_id))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

@app.route('/api/chats/clear', methods=['POST'])
def clear_chats():
    if 'username' not in session:
        return jsonify({"success": False})
    
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chat_history WHERE username = ?", (session['username'],))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

# --- CHAT ROUTE ---
@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    question = data.get('message', '')
    chat_history = data.get('history', [])

    casual = ["thank", "thanks", "hi", "hello", "hey", "bye", "great",
             "awesome", "good", "nice", "cool", "okay", "ok", "how are you",
             "who are you", "lol", "haha", "i feel", "i am", "worried",
             "stressed", "help me", "i'm", "scared", "upset", "frustrated"]
    is_casual = any(w in question.lower() for w in casual)

    if is_casual:
        answer = ask_llm(question, "", [], chat_history)
    else:
        sql_result = search_sql_db(question)
        vector_results = search_vector_db(question)
        answer = ask_llm(question, sql_result, vector_results, chat_history)

    return jsonify({"answer": answer})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
