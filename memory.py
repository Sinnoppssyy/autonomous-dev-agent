import json
import sqlite3
from pathlib import Path
import numpy as np
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client()

WORKSPACE_DIR = Path(__file__).parent / "workspace"
WORKSPACE_DIR.mkdir(exist_ok=True)
MEMORY_DB_PATH = WORKSPACE_DIR / "agent_memory.db"
EMBED_MODEL = "gemini-embedding-001"


def init_memory_db():
    """Creates SQLite tables for short-term sessions and long-term vector memories."""
    conn = sqlite3.connect(MEMORY_DB_PATH)
    cursor = conn.cursor()

    # Table 1: Short-term session conversation history
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS session_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Table 2: Long-term semantic memory (facts + embeddings)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS long_term_memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fact TEXT NOT NULL,
            embedding TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


# --- SHORT-TERM MEMORY (SESSION HISTORY) ---

def save_session_message(session_id: str, role: str, text: str):
    """Saves a user or assistant message to a specific session."""
    if not text or not text.strip():
        return
    conn = sqlite3.connect(MEMORY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO session_messages (session_id, role, text) VALUES (?, ?, ?)",
        (session_id, role, text.strip()),
    )
    conn.commit()
    conn.close()


def load_recent_session_messages(session_id: str, limit: int = 10) -> list[dict]:
    """Loads the last N messages for a session (sliding window)."""
    conn = sqlite3.connect(MEMORY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT role, text FROM (
            SELECT id, role, text FROM session_messages
            WHERE session_id = ?
            ORDER BY id DESC LIMIT ?
        ) ORDER BY id ASC
        """,
        (session_id, limit),
    )
    rows = cursor.fetchall()
    conn.close()
    return [{"role": role, "text": text} for role, text in rows]


# --- LONG-TERM MEMORY (VECTOR EMBEDDINGS + COSINE SIMILARITY) ---

def _get_embedding(text: str) -> list[float]:
    """Generates a vector embedding for a piece of text using Gemini."""
    result = client.models.embed_content(
        model=EMBED_MODEL,
        contents=text,
    )
    return result.embeddings[0].values


def store_long_term_fact(fact: str) -> str:
    """Embeds and saves a permanent fact/preference to long-term memory."""
    try:
        vector = _get_embedding(fact)
        conn = sqlite3.connect(MEMORY_DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO long_term_memories (fact, embedding) VALUES (?, ?)",
            (fact, json.dumps(vector)),
        )
        conn.commit()
        conn.close()
        return f"Saved to long-term memory: '{fact}'"
    except Exception as e:
        return f"Failed to save memory: {e}"


def search_long_term_facts(query: str, top_k: int = 3) -> str:
    """Finds the most semantically relevant stored facts using cosine similarity."""
    try:
        conn = sqlite3.connect(MEMORY_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT fact, embedding FROM long_term_memories")
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "No long-term memories stored yet."

        query_vec = np.array(_get_embedding(query), dtype=np.float32)
        query_norm = np.linalg.norm(query_vec)

        scored_memories = []
        for fact, emb_json in rows:
            mem_vec = np.array(json.loads(emb_json), dtype=np.float32)
            denom = query_norm * np.linalg.norm(mem_vec)
            similarity = float(np.dot(query_vec, mem_vec) / denom) if denom > 0 else 0.0
            scored_memories.append((similarity, fact))

        # Sort highest similarity first
        scored_memories.sort(key=lambda x: x[0], reverse=True)
        top_matches = [
            f"- {fact} (relevance: {score:.2f})"
            for score, fact in scored_memories[:top_k]
            if score > 0.45
        ]

        if not top_matches:
            return "No closely matching memories found."
        return "Retrieved Long-Term Memories:\n" + "\n".join(top_matches)
    except Exception as e:
        return f"Memory search error: {e}"