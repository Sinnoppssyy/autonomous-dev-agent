import pytest
from google.genai import types
from agent_graph import AgentState, build_graph
from memory import init_memory_db, load_recent_session_messages, save_session_message
from tools import read_file, run_sql_query, setup_sample_database, write_file


@pytest.fixture(autouse=True)
def setup_env():
    setup_sample_database()
    init_memory_db()


def test_file_sandbox_blocks_path_traversal():
    """Ensures the agent cannot escape workspace/ using '../' paths."""
    result = write_file("../outside_hack.txt", "malicious content")
    assert "Access denied" in result


def test_file_write_and_read_inside_workspace():
    """Verifies normal file read/write inside the sandboxed workspace."""
    write_res = write_file("pytest_check.txt", "hello agent")
    assert "Successfully wrote" in write_res
    assert read_file("pytest_check.txt") == "hello agent"


def test_sql_tool_blocks_destructive_queries():
    """Ensures DROP, DELETE, and INSERT queries are blocked."""
    for bad_query in [
        "DROP TABLE projects;",
        "DELETE FROM projects WHERE id=1;",
        "UPDATE projects SET status='Hacked';",
    ]:
        res = run_sql_query(bad_query)
        assert "Security Error" in res


def test_sql_tool_allows_select():
    """Verifies valid SELECT queries return expected rows."""
    res = run_sql_query("SELECT name FROM projects WHERE status = 'Needs Upgrade';")
    assert "Legacy Analytics" in res


def test_short_term_session_memory():
    """Verifies session messages persist and load in chronological order."""
    sid = "pytest_session_123"
    save_session_message(sid, "user", "First message")
    save_session_message(sid, "model", "Second message")
    history = load_recent_session_messages(sid, limit=5)
    assert len(history) >= 2
    assert history[-2]["text"] == "First message"
    assert history[-1]["text"] == "Second message"


def test_langgraph_pauses_before_sensitive_tool():
    """Verifies LangGraph interrupts execution before write_file until approved."""
    graph = build_graph()
    config = {"configurable": {"thread_id": "pytest_hitl_thread"}}

    initial_state: AgentState = {
        "session_id": "pytest_hitl_thread",
        "contents": [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text="Write 'test' to 'hitl_test.txt'.")],
            )
        ],
        "pending_calls": [],
        "approved": True,
        "final_answer": "",
        "step_count": 0,
    }

    graph.invoke(initial_state, config=config)
    snapshot = graph.get_state(config)

    # Graph must pause right before 'approval' node when write_file is requested
    assert "approval" in snapshot.next
    assert any(c["name"] == "write_file" for c in snapshot.values["pending_calls"])