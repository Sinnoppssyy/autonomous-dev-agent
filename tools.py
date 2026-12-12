import sqlite3
from pathlib import Path
# Replace: from duckduckgo_search import DDGS
from ddgs import DDGS
from memory import search_long_term_facts, store_long_term_fact

# Create a sandboxed workspace directory so the agent cannot touch system files
WORKSPACE_DIR = Path(__file__).parent / "workspace"
WORKSPACE_DIR.mkdir(exist_ok=True)
DB_PATH = WORKSPACE_DIR / "company.db"


def setup_sample_database():
    """Creates a sample SQLite database inside workspace/ if it doesn't exist."""
    if DB_PATH.exists():
        return
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE projects (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            tech_stack TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)
    cursor.executemany(
        "INSERT INTO projects (name, tech_stack, status) VALUES (?, ?, ?)",
        [
            ("Payment Gateway", "Python, FastAPI, PostgreSQL", "Production"),
            ("Realtime Chat", "Node.js, WebSockets, Redis", "Staging"),
            ("Legacy Analytics", "Python 3.8, Flask, MySQL", "Needs Upgrade"),
        ],
    )
    conn.commit()
    conn.close()


def _safe_path(filename: str) -> Path:
    """Prevents directory traversal attacks (e.g., '../../secret.txt')."""
    target = (WORKSPACE_DIR / filename).resolve()
    if not str(target).startswith(str(WORKSPACE_DIR.resolve())):
        raise ValueError("Access denied: Path escapes the workspace directory.")
    return target


def web_search(query: str) -> str:
    """Searches the web using DuckDuckGo and returns the top 3 relevant results.

    Args:
        query: The search query string.
    """
    try:
        results = DDGS().text(query, max_results=3)
        if not results:
            return "No search results found."
        formatted = [
            f"- {r['title']}: {r['body']} (URL: {r['href']})" for r in results
        ]
        return "\n".join(formatted)
    except Exception as e:
        return f"Web search error: {e}"


def write_file(filename: str, content: str) -> str:
    """Writes text content to a file inside the agent's workspace directory.

    Args:
        filename: Name of the file (e.g., 'report.md').
        content: The full text content to write into the file.
    """
    try:
        filepath = _safe_path(filename)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(content, encoding="utf-8")
        return f"Successfully wrote {len(content)} characters to workspace/{filename}."
    except Exception as e:
        return f"Write error: {e}"


def read_file(filename: str) -> str:
    """Reads and returns the content of a file inside the agent's workspace directory.

    Args:
        filename: Name of the file inside workspace (e.g., 'report.md').
    """
    try:
        filepath = _safe_path(filename)
        if not filepath.exists():
            return f"Error: File '{filename}' does not exist in workspace."
        return filepath.read_text(encoding="utf-8")
    except Exception as e:
        return f"Read error: {e}"


def run_sql_query(query: str) -> str:
    """Executes a read-only SQL SELECT query against the company SQLite database.

    Database Schema:
    - projects (id INTEGER PRIMARY KEY, name TEXT, tech_stack TEXT, status TEXT)

    Args:
        query: A valid SQL SELECT query (e.g., "SELECT * FROM projects WHERE status = 'Production'").
    """
    cleaned = query.strip().upper()
    if not cleaned.startswith("SELECT"):
        return "Security Error: Only read-only SELECT queries are permitted."

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return "Query executed successfully, 0 rows returned."
        return f"Columns: {columns}\nRows: {rows}"
    except Exception as e:
        return f"SQL error: {e}"


def save_memory(fact: str) -> str:
    """Stores an important user preference, project rule, or fact into long-term memory.

    Args:
        fact: A clear, standalone sentence describing the fact to remember.
    """
    return store_long_term_fact(fact)


def recall_memory(query: str) -> str:
    """Searches long-term memory for past user preferences, architecture decisions, or notes.

    Args:
        query: What you are trying to remember or look up.
    """
    return search_long_term_facts(query)


# Export tools list and lookup dictionary for the agent loop
AVAILABLE_TOOLS = [
    web_search,
    write_file,
    read_file,
    run_sql_query,
    save_memory,
    recall_memory,
]
TOOL_MAP = {func.__name__: func for func in AVAILABLE_TOOLS}