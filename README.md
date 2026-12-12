# Autonomous Dev & Research Agent

A stateful, multi-step AI agent built with **Python, FastAPI, LangGraph, Gemini SDK, and SQLite Vector Memory**, featuring real-time **Server-Sent Events (SSE)** streaming and **Human-in-the-Loop (HITL)** approval gates.

## Architecture
- **State Machine (`agent_graph.py`):** Orchestrates reasoning, tool routing, checkpoint persistence, and HITL interrupts before sensitive file mutations.
- **Sandboxed Tools (`tools.py`):** Native function calling for DuckDuckGo web search, path-traversal-protected file I/O (`workspace/`), and read-only SQL querying.
- **Dual Memory (`memory.py`):** SQLite-backed sliding-window session history + semantic long-term RAG using `gemini-embedding-001` and cosine similarity.
- **Streaming API (`api.py` + `index.html`):** FastAPI backend streaming live execution steps via SSE with interactive Approve/Reject controls.

## Quick Start
```bash
# 1. Add GEMINI_API_KEY=your_key to .env
# 2. Run locally
pip install -r requirements.txt
uvicorn api:app --reload

# Or run via Docker
docker-compose up --build