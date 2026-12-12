import time
from typing import Any, TypedDict
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from memory import init_memory_db, load_recent_session_messages, save_session_message
from tools import AVAILABLE_TOOLS, TOOL_MAP, setup_sample_database

load_dotenv()
client = genai.Client()

MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
SENSITIVE_TOOLS = {"write_file"}

SYSTEM_PROMPT = """
You are an autonomous Software Engineering Agent orchestrated via a state graph.
You have tools for web search, workspace files, SQL queries, and persistent memory (`save_memory`, `recall_memory`).
- Always check memory or database records before making assumptions.
- Chain tools logically and summarize your completed work clearly at the end.
"""


# 1. Define the Graph State passed between nodes
class AgentState(TypedDict):
    session_id: str
    contents: list[Any]
    pending_calls: list[dict]
    approved: bool
    final_answer: str
    step_count: int


def call_gemini_with_retry(contents: list, config: types.GenerateContentConfig):
    """Calls Gemini with automatic retry & fallback on temporary 503 spikes."""
    for model_id in MODELS:
        for attempt in range(1, 4):
            try:
                return client.models.generate_content(
                    model=model_id,
                    contents=contents,
                    config=config,
                )
            except errors.ServerError:
                print(f"⏳ {model_id} busy (attempt {attempt}/3), retrying in 2s...")
                time.sleep(2)
    raise RuntimeError("All models are currently busy. Try again in a minute.")


# 2. Node A: The Reasoning Node (Calls Gemini)
def agent_node(state: AgentState) -> dict:
    step = state.get("step_count", 0) + 1
    print(f"\n--- Graph Step {step} (Agent Reasoning) ---")

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=AVAILABLE_TOOLS,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0.1,
    )

    response = call_gemini_with_retry(state["contents"], config)
    model_content = response.candidates[0].content
    updated_contents = list(state["contents"]) + [model_content]

    # If no tools were called, the agent has reached its final answer
    if not response.function_calls:
        final_text = response.text or "Task completed."
        save_session_message(state["session_id"], "model", final_text)
        return {
            "contents": updated_contents,
            "pending_calls": [],
            "final_answer": final_text,
            "step_count": step,
        }

    # Extract requested tool calls into serializable dicts
    calls = [
        {"name": tc.name, "args": dict(tc.args)}
        for tc in response.function_calls
    ]
    return {
        "contents": updated_contents,
        "pending_calls": calls,
        "approved": True,
        "step_count": step,
    }


# 3. Node B: Human-in-the-Loop Gate (Graph pauses right BEFORE this node)
def approval_node(state: AgentState) -> dict:
    # Execution resumes here after the human approves or rejects
    return {"approved": state.get("approved", False)}


# 4. Node C: Tool Execution Node
def tools_node(state: AgentState) -> dict:
    function_response_parts = []

    for call in state["pending_calls"]:
        func_name = call["name"]
        func_args = call["args"]

        # Block sensitive tool if human rejected it
        if func_name in SENSITIVE_TOOLS and not state.get("approved", True):
            observation = (
                f"Action '{func_name}' was REJECTED by the human operator. "
                "Do not retry writing this file; inform the user and wrap up."
            )
            print(f"🚫 Blocked Tool: {func_name} (Rejected by user)")
        else:
            print(f"🛠️  Executing Tool: {func_name}({func_args})")
            if func_name in TOOL_MAP:
                observation = TOOL_MAP[func_name](**func_args)
            else:
                observation = f"Error: Tool '{func_name}' is not registered."

            preview = observation[:160].replace("\n", " ")
            print(f"👀 Observation: {preview}{'...' if len(observation) > 160 else ''}")

        function_response_parts.append(
            types.Part.from_function_response(
                name=func_name,
                response={"result": observation},
            )
        )

    updated_contents = list(state["contents"]) + [
        types.Content(role="user", parts=function_response_parts)
    ]
    return {
        "contents": updated_contents,
        "pending_calls": [],
    }


# 5. Conditional Router: Decides next node after agent_node
def route_after_agent(state: AgentState) -> str:
    if state.get("step_count", 0) >= 8:
        return END
    pending = state.get("pending_calls", [])
    if not pending:
        return END
    if any(call["name"] in SENSITIVE_TOOLS for call in pending):
        return "approval"
    return "tools"


# 6. Build & Compile the LangGraph State Machine
def build_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("agent", agent_node)
    workflow.add_node("approval", approval_node)
    workflow.add_node("tools", tools_node)

    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {"approval": "approval", "tools": "tools", END: END},
    )
    workflow.add_edge("approval", "tools")
    workflow.add_edge("tools", "agent")

    # MemorySaver checkpoints graph state so it can pause and resume cleanly
    checkpointer = MemorySaver()
    return workflow.compile(
        checkpointer=checkpointer,
        interrupt_before=["approval"],
    )


def run_graph_agent(user_goal: str, session_id: str = "langgraph_session"):
    setup_sample_database()
    init_memory_db()
    graph = build_graph()

    print(f"\n🆔 SESSION: {session_id}")
    print(f"🎯 GOAL: {user_goal}\n" + "=" * 60)

    past_messages = load_recent_session_messages(session_id, limit=6)
    contents = [
        types.Content(role=m["role"], parts=[types.Part.from_text(text=m["text"])])
        for m in past_messages
    ]
    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=user_goal)])
    )
    save_session_message(session_id, "user", user_goal)

    config = {"configurable": {"thread_id": session_id}}
    initial_state: AgentState = {
        "session_id": session_id,
        "contents": contents,
        "pending_calls": [],
        "approved": True,
        "final_answer": "",
        "step_count": 0,
    }

    # Start graph execution (will run until END or until interrupted before 'approval')
    result = graph.invoke(initial_state, config=config)

    # Loop while the graph is paused at a Human-in-the-Loop checkpoint
    while True:
        snapshot = graph.get_state(config)
        if not snapshot.next:
            break

        if "approval" in snapshot.next:
            pending = snapshot.values.get("pending_calls", [])
            print("\n⏸️  HUMAN APPROVAL REQUIRED BEFORE EXECUTING:")
            for call in pending:
                print(f"   -> Tool: {call['name']} | Args: {call['args']}")

            choice = input("👉 Approve this action? [y/n]: ").strip().lower()
            is_approved = choice == "y"

            # Update checkpoint state with human decision and resume graph
            graph.update_state(config, {"approved": is_approved})
            result = graph.invoke(None, config=config)

    print(f"\n✅ FINAL ANSWER:\n{result.get('final_answer', 'Finished.')}")


if __name__ == "__main__":
    run_graph_agent(
        "Recall my preferred backend stack from memory, and create a matching "
        "'docker-compose.yml' file inside the workspace.",
        session_id="hitl_demo_1",
    )