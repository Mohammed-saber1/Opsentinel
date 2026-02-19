"""
Main — CLI entry point for Opsentinel.
"""
from __future__ import annotations

import asyncio
import os
import sys

from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt
from rich.markdown import Markdown
from langchain_core.messages import AIMessage, BaseMessage

# Adjust path to include root for imports if running directly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import load_config
from core.agent import create_agent
from security import SecretManager
from tools import create_default_registry

from helpers.formatting_helper import console
import helpers.formatting_helper as ui_helper
from helpers.approval_helper import ask_approval
from helpers.logging_helper import setup_logging

def _show_help() -> None:
    """Display help information."""
    console.print(
        Panel(
            "[bold]Commands:[/]\n"
            "  exit   — Quit the agent\n"
            "  clear  — Clear conversation history\n"
            "  help   — Show this help\n"
            "  tools  — List available tools\n"
            "\n[bold]Tips:[/]\n"
            "  • Ask the agent to read files, run commands, or search\n"
            "  • Read-only tools are auto-approved\n"
            "  • Write/command tools will ask for approval\n",
            title="Help",
            border_style="blue",
        )
    )

def _show_tools(registry) -> None:
    """Display available tools in a table."""
    table = Table(title="Available Tools")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="yellow")

    read_only = {"read_file", "list_directory", "grep_search"}
    for name in registry.list_tools():
        tool_type = "📖 Read-only" if name in read_only else "⚠️ Mutating"
        table.add_row(name, tool_type)

    console.print(table)

def cli() -> None:
    """Main CLI entry point."""
    # Run startup animation if available
    try:
        from ui.animation import show_startup_animation
        asyncio.run(show_startup_animation())
    except ImportError:
        pass

    console.print(
        Panel(
            "[bold cyan]Opsentinel[/] — Security-Hardened DevOps AI Agent\n"
            "[dim]Type your message and press Enter. "
            "Commands: exit, clear, help, tools[/]",
            border_style="cyan",
        )
    )

    # Load configuration
    try:
        config = load_config()
    except Exception as e:
         console.print(f"[red]Error loading config: {e}[/]")
         sys.exit(1)

    if not config.api_key:
        console.print(
            "[red]❌ No API key found![/]\n\n"
            "Set one of these environment variables:\n"
            "  export GEMINI_API_KEY='...'   (free at aistudio.google.com)\n"
            "  export GROQ_API_KEY='...'     (free at console.groq.com)\n"
            "  export OPENAI_API_KEY='...'   (paid)\n"
        )
        sys.exit(1)

    console.print(
        f"[green]✓[/] Provider: [bold]{config.provider}[/] | "
        f"Model: [bold]{config.model}[/]\n"
    )

    # Create tools and agent
    tools = create_default_registry()
    secrets = SecretManager()

    # Register the API key as a secret
    secrets.add_secret(config.api_key)

    agent = create_agent(
        config=config,
        tool_registry=tools,
        secret_manager=secrets,
        approval_callback=ask_approval,
    )

    # Conversation history
    history: list[BaseMessage] = []

    # Main loop
    while True:
        try:
            user_input = Prompt.ask("\n[bold cyan]You[/]")
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/]")
            break

        cmd = user_input.strip().lower()
        if cmd in ("exit", "quit", "q"):
            console.print("[dim]Goodbye![/]")
            break
        elif cmd == "clear":
            history.clear()
            console.print("[dim]Conversation cleared.[/]")
            continue
        elif cmd == "help":
            _show_help()
            continue
        elif cmd == "tools":
            _show_tools(tools)
            continue
        elif not user_input.strip():
            continue

        console.print()
        
        with console.status("[cyan]Thinking...[/]", spinner="dots") as status:
            ui_helper.current_status = status
            try:
                result = asyncio.run(
                    agent.run(user_input, history=history)
                )
            finally:
                ui_helper.current_status = None

        history = result.messages

        for msg in reversed(result.messages):
            if isinstance(msg, AIMessage) and msg.content:
                console.print(
                    Panel(
                        Markdown(msg.content),
                        title="[bold green]Opsentinel[/]",
                        border_style="green",
                    )
                )
                break

        if result.total_usage.total_tokens > 0:
            console.print(
                f"[dim]Tokens: {result.total_usage.input_tokens} in, "
                f"{result.total_usage.output_tokens} out | "
                f"Turns: {result.turns_completed}[/]"
            )

        if result.error:
            console.print(f"[red]Error: {result.error}[/]")

if __name__ == "__main__":
    cli()
