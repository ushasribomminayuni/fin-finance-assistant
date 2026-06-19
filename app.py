import streamlit as st
import sqlite3
import chromadb
from sentence_transformers import SentenceTransformer
from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

# --- SETUP ---
client = Groq(api_key="")
model = SentenceTransformer("all-MiniLM-L6-v2")
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection("complaints")

def search_vector_db(query, n=3):
    embedding = model.encode(query).tolist()
    results = collection.query(query_embeddings=[embedding], n_results=n)
    return results["documents"][0]

def search_sql_db(query):
    conn = sqlite3.connect("complaints.db")
    cursor = conn.cursor()
    query_lower = query.lower()
    if ("most complaints" in query_lower or "top" in query_lower) and "state" not in query_lower and "location" not in query_lower and "where" not in query_lower:
        cursor.execute("""
            SELECT Company, COUNT(*) as count 
            FROM complaints 
            GROUP BY Company 
            ORDER BY count DESC 
            LIMIT 5
        """)
        rows = cursor.fetchall()
        conn.close()
        return "\n".join([f"{row[0]}: {row[1]} complaints" for row in rows])
    elif "product" in query_lower:
        cursor.execute("""
            SELECT Product, COUNT(*) as count 
            FROM complaints 
            GROUP BY Product 
            ORDER BY count DESC 
            LIMIT 5
        """)
        rows = cursor.fetchall()
        conn.close()
        return "\n".join([f"{row[0]}: {row[1]} complaints" for row in rows])
    elif "state" in query_lower or "location" in query_lower or "where" in query_lower:
        cursor.execute("""
            SELECT "State", COUNT(*) as count 
            FROM complaints 
            GROUP BY "State" 
            ORDER BY count DESC 
            LIMIT 5
        """)
        rows = cursor.fetchall()
        conn.close()
        return "\n".join([f"{row[0]}: {row[1]} complaints" for row in rows])
    elif "response" in query_lower or "resolved" in query_lower or "closed" in query_lower:
        cursor.execute("""
            SELECT "Company response to consumer", COUNT(*) as count 
            FROM complaints 
            GROUP BY "Company response to consumer" 
            ORDER BY count DESC 
            LIMIT 5
        """)
        rows = cursor.fetchall()
        conn.close()
        return "\n".join([f"{row[0]}: {row[1]}" for row in rows])
    else:
        cursor.execute("""
            SELECT Company, Product, "State" 
            FROM complaints 
            LIMIT 5
        """)
        rows = cursor.fetchall()
        conn.close()
        return "\n".join([f"{row[0]} | {row[1]} | {row[2]}" for row in rows])

def ask_llm(question, sql_context, vector_context, chat_history):
    vector_text = "\n---\n".join(vector_context)
    
    system_prompt = """You are a helpful and friendly AI assistant who specializes in financial complaints analysis. 
You can chat casually like a friend AND answer questions about financial complaints data.
When data is provided, use it to give accurate answers.
When no data is provided, just chat naturally and helpfully.
Always be warm, friendly and conversational."""

    messages = [{"role": "system", "content": system_prompt}]
    
    # Add previous conversation history
    for msg in chat_history[:-1]:  # exclude current question
        messages.append({"role": msg["role"], "content": msg["content"]})
    
    # Add current question with context
    current_prompt = f"""STRUCTURED DATA (from SQL database):
{sql_context}

SIMILAR COMPLAINT NARRATIVES (from vector search):
{vector_text}

User Question: {question}

Give a clear, helpful answer based on the data above and our conversation so far."""

    messages.append({"role": "user", "content": current_prompt})
    
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=messages
    )
    return response.choices[0].message.content

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Finance Complaints Analyzer",
    page_icon="💰",
    layout="wide"
)

# --- CUSTOM CSS ---
st.markdown("""
<style>
    .main { background-color: #0f1117; }
    .stApp { background-color: #0f1117; }
    
    .header-box {
        background: linear-gradient(135deg, #1a1f2e, #16213e);
        border: 1px solid #0d6efd33;
        border-radius: 16px;
        padding: 32px;
        margin-bottom: 24px;
        text-align: center;
    }
    .header-box h1 {
        color: #4da6ff;
        font-size: 2.2rem;
        margin: 0;
        font-weight: 700;
    }
    .header-box p {
        color: #8892a4;
        margin: 8px 0 0;
        font-size: 1rem;
    }

    .stat-box {
        background: #1a1f2e;
        border: 1px solid #0d6efd33;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
    }
    .stat-number {
        color: #4da6ff;
        font-size: 1.8rem;
        font-weight: 700;
    }
    .stat-label {
        color: #8892a4;
        font-size: 0.85rem;
        margin-top: 4px;
    }

    .suggestion-box {
        background: #1a1f2e;
        border: 1px solid #0d6efd22;
        border-radius: 10px;
        padding: 12px 16px;
        color: #8892a4;
        font-size: 0.9rem;
        margin-bottom: 8px;
        cursor: pointer;
    }

    .tech-badge {
        display: inline-block;
        background: #0d6efd22;
        color: #4da6ff;
        border: 1px solid #0d6efd44;
        border-radius: 20px;
        padding: 4px 12px;
        font-size: 0.8rem;
        margin: 4px;
    }

    .stChatMessage {
        background: #1a1f2e !important;
        border-radius: 12px !important;
        border: 1px solid #0d6efd22 !important;
        margin-bottom: 12px !important;
    }
</style>
""", unsafe_allow_html=True)

# --- HEADER ---
st.markdown("""
<div class="header-box">
    <h1>💰 Finance Complaints Analyzer</h1>
    <p>AI-powered insights from 5,000 real consumer financial complaints</p>
    <div style="margin-top: 16px;">
        <span class="tech-badge">🧠 Llama 3</span>
        <span class="tech-badge">🗄️ SQLite</span>
        <span class="tech-badge">🔍 ChromaDB</span>
        <span class="tech-badge">⚡ Groq</span>
        <span class="tech-badge">🤗 HuggingFace</span>
    </div>
</div>
""", unsafe_allow_html=True)

# --- STATS ROW ---
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown("""<div class="stat-box">
        <div class="stat-number">5,000</div>
        <div class="stat-label">Complaints Analyzed</div>
    </div>""", unsafe_allow_html=True)
with col2:
    st.markdown("""<div class="stat-box">
        <div class="stat-number">2</div>
        <div class="stat-label">Databases Connected</div>
    </div>""", unsafe_allow_html=True)
with col3:
    st.markdown("""<div class="stat-box">
        <div class="stat-number">RAG</div>
        <div class="stat-label">Architecture</div>
    </div>""", unsafe_allow_html=True)
with col4:
    st.markdown("""<div class="stat-box">
        <div class="stat-number">Rs. 0</div>
        <div class="stat-label">Total Cost</div>
    </div>""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# --- TWO COLUMN LAYOUT ---
left_col, right_col = st.columns([2, 1])

with right_col:
    st.markdown("#### 💡 Try asking...")
    suggestions = [
        "Which company has the most complaints?",
        "Which state has the most complaints?",
        "What are customers saying about credit card fees?",
        "What kind of problems do people have with loans?",
        "How are complaints usually resolved?",
        "What products have the most issues?"
    ]
    for s in suggestions:
        st.markdown(f'<div class="suggestion-box">💬 {s}</div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("#### 🏗️ How it works")
    st.markdown("""
    <div style="color: #8892a4; font-size: 0.85rem; line-height: 1.8;">
    1. Your question goes to the <b style="color:#4da6ff">MCP backend</b><br>
    2. <b style="color:#4da6ff">SQLite</b> fetches structured data<br>
    3. <b style="color:#4da6ff">ChromaDB</b> finds similar complaints<br>
    4. <b style="color:#4da6ff">Llama 3</b> generates the answer
    </div>
    """, unsafe_allow_html=True)

with left_col:
    st.markdown("#### 🤖 Chat with your data")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask anything..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Check if question is finance/data related
            finance_words = ["complaint", "company", "bank", "state", "product", 
                           "loan", "credit", "mortgage", "debt", "fee", "charge",
                           "most", "top", "which", "how many", "what kind"]
            is_finance = any(word in prompt.lower() for word in finance_words)
            
            if is_finance:
                sql_result = search_sql_db(prompt)
                vector_results = search_vector_db(prompt)
                answer = ask_llm(prompt, sql_result, vector_results, st.session_state.messages)
            else:
                # Pure casual conversation - no database needed
                answer = ask_llm(prompt, "", [], st.session_state.messages)
        
        st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})
