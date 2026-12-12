import time
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from memory import (
    init_memory_db,
    load_recent_session_messages,
    save_session_message,
)
from tools import AVAILABLE_TOOLS, TOOL_MAP, setup_sample_database

load_dotenv()
client = genai.Client()

MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]

SYSTEM_PROMPT = """
You are an autonomous Software Engineering & Research Agent with persistent memory.
You have tools for web search, workspace files, SQL queries, and long-term memory (`save_memory`, `recall_memory`).
- Whenever the user states a personal preference, coding standard, or project constraint, call `save_memory` to store it permanently.
- Before answering questions about user preferences or past decisions, call `recall_memory` first.
- Chain tools together when needed, and summarize your completed actions clearly at the end.
"""


def call_gemini_with_retry(contents: list, config: types.GenerateContentConfig):
    """Calls Gemini with automatic retry & model fallback on 503 high-demand spikes."""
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


def run_agent(user_goal: str, session_id: str = "default_session", max_steps: int = 8):
    setup_sample_database()
    init_memory_db()

    print(f"\n🆔 SESSION: {session_id}")
    print(f"🎯 GOAL: {user_goal}\n" + "=" * 60)

    # 1. Load past short-term messages from SQLite for this session
    past_messages = load_recent_session_messages(session_id, limit=8)
    contents = [
        types.Content(
            role=msg["role"],
            parts=[types.Part.from_text(text=msg["text"])],
        )
        for msg in past_messages
    ]

    # 2. Append current user message
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_goal)],
        )
    )
    save_session_message(session_id, "user", user_goal)

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=AVAILABLE_TOOLS,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0.1,
    )

    for step in range(1, max_steps + 1):
        print(f"\n--- Step {step} ---")
        response = call_gemini_with_retry(contents, config)

        model_content = response.candidates[0].content
        contents.append(model_content)

        # Agent finished reasoning and returned final text
        if not response.function_calls:
            final_text = response.text or "Task completed."
            save_session_message(session_id, "model", final_text)
            print(f"\n✅ FINAL ANSWER:\n{final_text}")
            return final_text

        # Execute requested tool calls
        function_response_parts = []
        for tool_call in response.function_calls:
            func_name = tool_call.name
            func_args = dict(tool_call.args)
            print(f"🛠️  Calling Tool: {func_name}({func_args})")

            if func_name in TOOL_MAP:
                observation = TOOL_MAP[func_name](**func_args)
            else:
                observation = f"Error: Tool '{func_name}' is not registered."

            preview = observation[:180].replace("\n", " ")
            print(f"👀 Observation: {preview}{'...' if len(observation) > 180 else ''}")

            function_response_parts.append(
                types.Part.from_function_response(
                    name=func_name,
                    response={"result": observation},
                )
            )

        contents.append(types.Content(role="user", parts=function_response_parts))

    print("\n⚠️ Reached max_steps without finishing.")


if __name__ == "__main__":
    # Run 1: Teach the agent your stack preference in session_1
    run_agent(
        "Remember that for all backend microservices, I always prefer FastAPI, PostgreSQL, and Docker.",
        session_id="session_1",
    )

    # Run 2: Switch to a completely fresh session_2 and test long-term vector recall!
    run_agent(
        "Based on my preferred backend stack, write a starter Dockerfile to 'backend.Dockerfile'.",
        session_id="session_2",
    )