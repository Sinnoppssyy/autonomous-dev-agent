import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from google.genai import types
from pydantic import BaseModel
from agent_graph import AgentState, build_graph
from memory import init_memory_db, load_recent_session_messages, save_session_message
from tools import setup_sample_database

app = FastAPI(title="Autonomous Dev Agent API")

# Initialize database & compile a single shared graph instance with persistent checkpointer
setup_sample_database()
init_memory_db()
graph = build_graph()


class ChatRequest(BaseModel):
    session_id: str = "web_session_1"
    message: str


class ApprovalRequest(BaseModel):
    session_id: str = "web_session_1"
    approved: bool


def _sse_event(event_type: str, data: dict) -> str:
    """Formats a dictionary as a Server-Sent Event (SSE) frame."""
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


def _stream_graph_execution(input_state: AgentState | None, session_id: str):
    """Generator that runs the LangGraph state machine and yields live SSE events."""
    config = {"configurable": {"thread_id": session_id}}

    # Stream updates as each node ('agent', 'tools', 'approval') completes
    for update in graph.stream(input_state, config=config, stream_mode="updates"):
        for node_name, node_output in update.items():
            if node_name == "agent":
                pending = node_output.get("pending_calls", [])
                if pending:
                    yield _sse_event(
                        "step",
                        {
                            "node": "agent",
                            "status": f"Decided to call tool(s): {[c['name'] for c in pending]}",
                        },
                    )
                elif node_output.get("final_answer"):
                    yield _sse_event(
                        "done",
                        {"final_answer": node_output["final_answer"]},
                    )

            elif node_name == "tools":
                yield _sse_event(
                    "step",
                    {
                        "node": "tools",
                        "status": "Finished executing tools. Feeding observations back to agent...",
                    },
                )

    # After streaming stops, check if the graph paused at a Human-in-the-Loop breakpoint
    snapshot = graph.get_state(config)
    if snapshot.next and "approval" in snapshot.next:
        pending_calls = snapshot.values.get("pending_calls", [])
        yield _sse_event(
            "approval_required",
            {
                "session_id": session_id,
                "pending_calls": pending_calls,
            },
        )


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    """Serves the lightweight browser UI for testing SSE streaming & HITL approval."""
    html_path = Path(__file__).parent / "index.html"
    return html_path.read_text(encoding="utf-8")


@app.post("/agent/stream")
def start_agent_stream(req: ChatRequest):
    """Starts a new agent goal and streams live execution steps via SSE."""
    past_messages = load_recent_session_messages(req.session_id, limit=6)
    contents = [
        types.Content(role=m["role"], parts=[types.Part.from_text(text=m["text"])])
        for m in past_messages
    ]
    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=req.message)])
    )
    save_session_message(req.session_id, "user", req.message)

    initial_state: AgentState = {
        "session_id": req.session_id,
        "contents": contents,
        "pending_calls": [],
        "approved": True,
        "final_answer": "",
        "step_count": 0,
    }

    return StreamingResponse(
        _stream_graph_execution(initial_state, req.session_id),
        media_type="text/event-stream",
    )


@app.post("/agent/approve")
def approve_agent_action(req: ApprovalRequest):
    """Resumes a paused graph after human approval/rejection and streams remaining steps."""
    config = {"configurable": {"thread_id": req.session_id}}
    graph.update_state(config, {"approved": req.approved})

    return StreamingResponse(
        _stream_graph_execution(None, req.session_id),
        media_type="text/event-stream",
    )