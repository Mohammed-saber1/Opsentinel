# Opsentinel — Dev Record

## 1. What is Opsentinel?

**Opsentinel** is a security-hardened, multi-provider AI agent designed for **DevOps automation**, built on **LangGraph**. It's an intelligent CLI assistant that can execute system commands, manage files, and perform complex tasks with a strong emphasis on **safety** and **control**.

Unlike a standard chatbot, Opsentinel handles real-world side effects (like writing files or running shell commands) while ensuring:
-   **Secrets are protected**: Automatically detects and redacts sensitive API keys/passwords before sending them to the AI.
-   **User is in control**: Dangerous actions (like `rm -rf` or overwriting files) require explicit user approval.
-   **Flexibility**: Supports multiple LLM providers, including free options like Google Gemini and Groq, as well as local models via Ollama.
-   **Graph-based execution**: Uses LangGraph `StateGraph` for structured, debuggable agent loops.

### Core Capabilities
-   **System Interaction**: Read/write files, list directories, search code (grep), and execute shell commands.
-   **Intelligent Context**: Manages conversation history to stay within token limits while retaining key information.
-   **Session Persistence**: Saves chat history so you can pick up where you left off.
-   **Provider Agnostic**: Switch between Gemini, OpenAI, Claude, Groq, or local Llama3 models easily.

---

## 2. Inputs & Configuration

### A. Environment Variables (Configuration)

| Variable | Description | Required? |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Key for Google Gemini (Free tier available). | **Yes** (or others below) |
| `GROQ_API_KEY` | Key for Groq (Fast & Free). | Alternative to Gemini |
| `OPENAI_API_KEY` | Key for OpenAI (GPT-4/3.5). | Alternative |
| `ANTHROPIC_API_KEY`| Key for Claude models. | Alternative |
| `OPSENTINEL_PROVIDER` | Explicitly set provider (e.g., `custom` for Ollama). | Optional |
| `OPSENTINEL_MODEL` | Explicitly set model name (e.g., `llama3`). | Optional |

### B. User Inputs (Runtime)
1.  **Natural Language Commands**: e.g., "Check the logs in /var/log and summarize the errors."
2.  **Tool Approvals**: When the agent wants to modify a file or run a shell command, it asks: `Approve? [y/n]`.
3.  **CLI Commands**:
    -   `exit` / `quit`: Stop the application.
    -   `clear`: Reset the current conversation context.
    -   `help`: Show available commands and tips.
    -   `tools`: List the capabilities currently available to the agent.

---

## 3. How to Run

### Step 1: Installation
Ensure you have Python 3.11+ installed.

```bash
git clone <repo_url>
cd Opsentinel

# Install the package in editable mode
pip install -e .
```

### Step 2: Configure Keys
Export your chosen API key. All keys are pre-configured in `run_agent.sh`.

```bash
export GROQ_API_KEY="your-groq-api-key"
```

### Step 3: Execute

```bash
./run_agent.sh
```

You will see the Opsentinel CLI interface. Type your request and press Enter.

---

## 4. Project Structure

```
Opsentinel/
├── main.py                  # Entry point (imports core/cli.py)
├── run_agent.sh             # CLI launcher (sets env vars & runs main.py)
├── pyproject.toml           # Dependencies & project config
├── README.md                # Public documentation
├── DEV_RECORD.md            # This file — dev notes & roadmap
├── .gitignore
│
├── core/                    # 🧠 Agent brain
│   ├── agent.py             # LangGraph StateGraph (inference→route→execute)
│   ├── cli.py               # Rich CLI / REPL interface
│   ├── state.py             # GraphState TypedDict, enums, config types
│   ├── context.py           # Message history cleanup pipeline
│   └── approval.py          # Tool approval FSM (read=auto, write=ask)
│
├── providers/               # 🤖 LLM integrations
│   ├── base.py              # Abstract LLMProvider interface
│   ├── gemini_provider.py   # Google Gemini (FREE tier!)
│   ├── openai_provider.py   # OpenAI + compatible (Ollama, Groq)
│   └── anthropic_provider.py# Claude (optional dependency)
│
├── tools/                   # 🔧 Agent tools (each in own file)
│   ├── base.py              # Abstract Tool class + ToolRegistry
│   ├── read_file.py         # 📖 Read file contents
│   ├── write_file.py        # ✏️ Write/create files
│   ├── list_directory.py    # 📖 List directory contents
│   ├── run_command.py       # ⚠️ Execute shell commands
│   └── grep_search.py       # 📖 Search patterns in files
│
├── helpers/                 # 🛠️ Project-specific helper functions
│   ├── approval_helper.py   # Tool approval UI (Rich prompts)
│   ├── formatting_helper.py # Shared Rich console & status
│   └── logging_helper.py    # Logging setup with Rich
│
├── utils/                   # 🔩 Generic utility functions
│   ├── file_utils.py        # File read/write/mkdir helpers
│   ├── json_utils.py        # JSON load/dump helpers
│   ├── time_utils.py        # Timestamp formatting
│   └── string_utils.py      # String manipulation helpers
│
├── security/                # 🔐 Credential protection
│   └── secrets.py           # Secret detection & redaction
│
├── storage/                 # 💾 Session persistence
│   └── checkpoint.py        # JSON-based conversation saving
│
├── config/                  # ⚙️ Configuration
│   └── settings.py          # Env vars + TOML config loading
│
├── ui/                      # 🎨 User interface
│   └── animation.py         # Startup animation (ASCII banner)
│
└── tests/                   # 🧪 Unit / integration tests
```

---

## 5. Detailed Module Explanations

### `main.py` — Entry Point
Sets up `sys.path` and calls `core.cli:cli()`. This is what `run_agent.sh` invokes.

### `core/cli.py` — The CLI
Sets up the Rich console, loads config, initializes agent/tools/secrets, and runs the interactive REPL loop.

### `core/agent.py` — The Brain
LangGraph `StateGraph` with two nodes: `inference` (call the LLM) and `execute_tools` (approve & run tools). Conditional edges route between them: text-only responses end the graph, tool calls route to execution, and execution loops back to inference. Context reduction runs before graph invocation.

### `core/state.py` — The Vocabulary
Every data type the agent uses: `GraphState` (LangGraph TypedDict with `add_messages` reducer), `AgentConfig`, `StopReason`, `ProposedToolCall`, etc.

### `core/context.py` — The Memory Manager
Cleans messages before each LLM call: removes orphaned tool results, deduplicates, merges consecutive same-role messages, trims old messages.

### `core/approval.py` — The Security Gate
Decides which tools need user permission. Read-only tools are auto-approved. Mutating tools ask the user.

### `providers/` — LLM Connections
Each provider wraps a different LLM API behind the same interface. Switch providers with just an env var.

### `tools/` — The Hands
Each tool is an independent class in its own file, registered in a `ToolRegistry`. The LLM calls tools by name with JSON arguments.

### `helpers/` — Project Helpers
- **`approval_helper.py`**: Rich-formatted tool approval prompt.
- **`formatting_helper.py`**: Shared `Console` instance and status management.
- **`logging_helper.py`**: Logging setup with Rich handler.

### `utils/` — Generic Utilities
- **`file_utils.py`**: `read_text()`, `write_text()`, `ensure_directory()`.
- **`json_utils.py`**: `read_json()`, `write_json()`.
- **`time_utils.py`**: `current_timestamp()`, `format_time()`.
- **`string_utils.py`**: `truncate()`, `snake_to_camel()`.

### `security/secrets.py` — The Vault
Auto-detects API keys using regex patterns. Replaces with `{{SECRET_1}}` placeholders before sending to the LLM.

### `storage/checkpoint.py` — The Memory
Saves conversation state to JSON in `~/.opsentinel/checkpoints/`.

### `config/settings.py` — The Settings
Loads config from env vars, TOML files (`~/.opsentinel/config.toml`), and defaults. Auto-detects the best available provider.

### `ui/animation.py` — The Startup
Displays animated ASCII banner with gradient colors on launch.
