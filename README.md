# 🤖 Autonomous Dev & Research Agent

An intelligent, stateful, multi-step AI agent designed to autonomously perform research and development tasks using LLM-powered reasoning, tool calling, persistent memory, and human-in-the-loop approval workflows.

Built with **Python, FastAPI, LangGraph, Google Gemini SDK, and SQLite Vector Memory**.

## 🚀 Overview

The Autonomous Dev & Research Agent is an AI-powered system that can understand user instructions, plan multi-step tasks, use external tools, retrieve relevant memories, and execute approved operations.

It combines agentic workflows, semantic memory, real-time streaming, and secure tool execution to create an interactive AI development and research assistant.

## 🌐 Live Demo
https://autonomous-dev-agent.onrender.com

## ✨ Key Features

- **Agent Orchestration:** LangGraph-based state machine for reasoning, task planning, and tool routing.
- **Autonomous Research:** DuckDuckGo-powered web search for gathering relevant information.
- **Sandboxed File Operations:** Secure file reading and writing within the designated `workspace/` directory.
- **Dual Memory System:** SQLite-backed conversation history and semantic long-term memory.
- **Retrieval-Augmented Generation (RAG):** Uses Gemini embeddings and cosine similarity to retrieve relevant information.
- **Human-in-the-Loop (HITL):** Approval and rejection gates before sensitive file modifications.
- **Real-Time Streaming:** Server-Sent Events (SSE) for live execution updates.
- **SQL Querying:** Read-only SQL query execution for safe database exploration.

## 🏗️ Architecture

```text
             User Request
                  |
                  v
           FastAPI Backend
                  |
                  v
          LangGraph Agent
                  |
          +-------+-------+
          |               |
          v               v
       Reasoning       Memory
          |          (SQLite + RAG)
          |
          v
       Tool Router
          |
    +-----+------+------+
    |            |      |
    v            v      v
 Web Search   File I/O  SQL Query
    |            |      |
    +------------+------+
                  |
                  v
          Human Approval
                  |
                  v
           Task Execution
                  |
                  v
          SSE Live Updates
                  |
                  v
             User Interface
```

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| FastAPI | Backend API framework |
| LangGraph | Agent workflow orchestration |
| Google Gemini SDK | LLM-powered reasoning |
| Gemini Embeddings | Semantic vector representations |
| SQLite | Persistent conversation and vector memory |
| DuckDuckGo | Web search integration |
| Server-Sent Events | Real-time response streaming |
| HTML, CSS, JavaScript | Frontend interface |
| Docker | Containerized deployment |

## 📂 Project Structure

```text
autonomous-dev-research-agent/
│
├── agent_graph.py          # LangGraph agent orchestration
├── tools.py                # External tools and sandboxed operations
├── memory.py               # Session and semantic memory
├── api.py                  # FastAPI application and SSE endpoints
├── index.html              # Frontend interface
│
├── workspace/              # Sandboxed working directory
│
├── requirements.txt        # Python dependencies
├── .env.example            # Environment configuration template
├── .gitignore              # Git ignore rules
├── Dockerfile              # Docker configuration
├── docker-compose.yml      # Container orchestration
│
└── README.md               # Project documentation
```

## ⚙️ Installation & Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL

cd autonomous-dev-research-agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

**Windows:**
```bash
venv\Scripts\activate
```

**Linux / macOS:**
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Get your API key from [Google AI Studio](https://aistudio.google.com/).

Never commit your `.env` file or expose your API key publicly.

### 5. Run the application

```bash
uvicorn api:app --reload
```

Open your browser:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

## 🐳 Run with Docker

Make sure Docker Desktop is installed and running.

```bash
docker-compose up --build
```

To stop the containers:

```bash
docker-compose down
```

## 🧠 Memory Architecture

The project implements a dual-memory architecture:

**1. Short-Term Memory**
- Stores recent conversation history.
- Uses SQLite for persistent session storage.
- Maintains a sliding-window context.

**2. Long-Term Semantic Memory**
- Generates vector embeddings using `gemini-embedding-001`.
- Stores embedding data in SQLite.
- Retrieves relevant historical information using cosine similarity.

## 🔐 Security & Human Approval

Security is an important part of the agent architecture.

- Restricts file operations to the designated workspace.
- Protects against path traversal attacks.
- Requires human approval before sensitive file mutations.
- Restricts SQL operations to read-only queries.
- Keeps API credentials in environment variables.

## 📡 Real-Time Streaming

The application uses Server-Sent Events (SSE) to stream agent execution updates to the frontend.

Users can observe:
- Agent reasoning and execution progress.
- Tool invocation updates.
- Research results.
- Human approval requests.
- Task completion notifications.

## 🖥️ Application Preview

Add your application screenshots here after implementation.

```markdown
![Application Dashboard](screenshots/dashboard.png)

![Agent Execution](screenshots/agent-execution.png)

![Human Approval](screenshots/human-approval.png)
```

## 🔮 Future Improvements

- Multi-agent collaboration.
- Support for additional LLM providers.
- Advanced planning and task decomposition.
- More external tool integrations.
- Improved semantic search and memory management.
- User authentication and role-based access.
- Cloud deployment and monitoring.

## 👨‍💻 Author

**Your Name**

- GitHub: [Your GitHub Profile](YOUR_GITHUB_PROFILE_URL)

⭐ If you find this project interesting, consider giving it a star!
