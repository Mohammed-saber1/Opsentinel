# Opsentinel — Security-Hardened DevOps AI Agent

> **Multi-provider AI agent for DevOps automation with built-in secret protection, tool approval, and context management.**

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-Apache_2.0-green.svg)](LICENSE)

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🔐 **Secret Protection** | API keys & credentials are automatically redacted before reaching the LLM |
| 🛡️ **Tool Approval** | Mutating operations (write, command) require user approval; reads are auto-approved |
| 🤖 **Multi-Provider** | Gemini (free!), OpenAI, Groq (free!), Ollama (local), Anthropic |
| 🧠 **Context Management** | Auto-trims conversation history, deduplicates, merges messages |
| 💾 **Session Persistence** | Save and resume conversations with checkpoint files |
| 🎨 **Rich CLI** | Beautiful terminal interface with syntax highlighting |

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────┐
│                      CLI (core/cli.py)                   │
│              Rich REPL + Tool Approval UI                │
├──────────────────────────────────────────────────────────┤
│                   CORE (core/)                           │
│                                                          │
│  ┌─────────┐    ┌──────────┐    ┌──────────┐             │
│  │  Agent   │───→│ Context  │───→│ Approval │            │
│  │  Loop    │    │ Pipeline │    │ FSM      │            │
│  └────┬─────┘    └──────────┘    └──────────┘            │
│       │                                                  │
├───────┼──────────────────────────────────────────────────┤
│       ▼                                                  │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐            │
│  │Providers │    │  Tools   │    │ Security │            │
│  │          │    │          │    │          │            │
│  │• Gemini  │    │• read    │    │• Secret  │            │
│  │• OpenAI  │    │• write   │    │  Manager │            │
│  │• Groq    │    │• command │    │          │            │
│  │• Ollama  │    │• search  │    │          │            │
│  │• Claude  │    │• list    │    │          │            │
│  └──────────┘    └──────────┘    └──────────┘            │
└──────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
Opsentinel/
├── pyproject.toml               # Dependencies & project config
├── README.md                    # This file
├── run_agent.sh                 # CLI launcher
├── helpers/                     # Shared helpers
├── utils/                       # Generic utilities
├── core/                        # 🧠 Agent brain
│   ├── agent.py                 # Multi-turn loop (infer→approve→execute)
    │   ├── state.py             # All data types (AgentState, Config, enums)
    │   ├── context.py           # Message cleanup pipeline (dedup, trim)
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
    ├── security/                # 🔐 Credential protection
    │   └── secrets.py           # Secret detection & redaction
    │
    ├── storage/                 # 💾 Session persistence
    │   └── checkpoint.py        # JSON-based conversation saving
    │
    └── config/                  # ⚙️ Configuration
        └── settings.py          # Env vars + TOML config loading
```

## 🚀 Quick Start

### 1. Install

```bash
cd Opsentinel
pip install -e .
```

### 2. Set API Key (choose one — FREE options first!)

```bash
# Option A: Google Gemini (FREE) — recommended
export GEMINI_API_KEY="your-key-from-aistudio.google.com"

# Option B: Groq (FREE)
export GROQ_API_KEY="your-key-from-console.groq.com"

# Option C: Ollama (FREE, 100% local)
export OPSENTINEL_PROVIDER="custom"
export OPSENTINEL_MODEL="llama3"

# Option D: OpenAI (paid)
export OPENAI_API_KEY="sk-..."
```

### 3. Run

```bash
./run_agent.sh
```

### 4. Chat!

```
You> List the Python files in the current directory
🔧 Tool: list_directory (auto-approved ✅)

Opsentinel> Here are the Python files I found:
  📄 main.py (5.2 KB)
  📄 agent.py (8.1 KB)
  ...

You> Create a hello.py script
🔧 Tool Approval Required ⚠️
  Tool: write_file
  Args: {"path": "hello.py", "content": "print('Hello!')"}
  Approve? [y/n]: y

Opsentinel> Created hello.py successfully!
```

## 📖 Module Explanations

### `core/agent.py` — The Brain
The multi-turn agent loop. Each turn: reduce context → call LLM → route response → approve tools → execute tools → loop back. This is where all the magic happens.

### `core/state.py` — The Vocabulary
Every data type the agent uses: `AgentState` (mutable state during execution), `AgentConfig` (settings), `StopReason` (why the loop ended), `ProposedToolCall` (what the LLM wants to do), etc.

### `core/context.py` — The Memory Manager
Cleans messages before each LLM call: removes orphaned tool results, deduplicates, merges consecutive same-role messages, and trims old messages if over the token budget.

### `core/approval.py` — The Security Gate
Decides which tool calls need user permission. Read-only tools (read_file, grep_search) are auto-approved. Mutating tools (write_file, run_command) ask the user first.

### `providers/` — The LLM Connections
Each provider wraps a different LLM API behind the same interface. Gemini and OpenAI use the OpenAI-compatible API format. Switch providers with just an env var.

### `tools/` — The Hands
Each tool is an independent Python class in its own file. Tools are registered in a `ToolRegistry` and their definitions are sent to the LLM. The LLM calls tools by name with JSON arguments.

### `security/secrets.py` — The Vault
Auto-detects API keys and tokens using regex patterns. Replaces them with `{{SECRET_1}}` placeholders before sending to the LLM. Restores real values when executing tools.

### `storage/checkpoint.py` — The Memory
Saves conversation state to JSON files in `~/.opsentinel/checkpoints/`. Enables resuming conversations after crashes or restarts.

### `config/settings.py` — The Settings
Loads configuration from environment variables, TOML files, and defaults. Auto-detects the best available provider (prioritizes free tiers).

## 🔒 Security Model

```
User Input               LLM sees:
"key is AIzaSyDLs..."  →  "key is {{SECRET_1}}"
                          ↓
                    LLM generates response
                          ↓
Tool execution:          Secrets restored
"export KEY={{SECRET_1}}" → "export KEY=AIzaSyDLs..."
```

## 📄 License

Apache-2.0
