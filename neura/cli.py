"""NEURA CLI - Terminal interface for the AI assistant."""

import sys
import os
import time
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt, Confirm

from .runtime import create_session, ask_model, NEURABrain
from .config import MODELS

console = Console()

HELP = """Commands:
  /help    - Show this help
  /models  - List available models
  /clear   - Clear conversation history
  /tools   - List available tools
  quit     - Exit NEURA
"""

def main():
    console.print(Panel("NEURA AI Assistant - Terminal Brain v5.0", style="cyan"))

    # Check for API key first
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        console.print("[yellow]Warning: No GEMINI_API_KEY set. Running in demo mode.[/yellow]")
        console.print("[yellow]Get a free key at https://aistudio.google.com[/yellow]")
        console.print()

    brain = NEURABrain.get_instance()

    try:
        brain.initialize()
    except Exception as e:
        console.print(f"[red]Failed to initialize NEURA: {e}[/red]")
        sys.exit(1)

    client = brain.client.client if brain.client else None
    session = brain.session

    model_name = session.get("model", MODELS[0] if MODELS else "unknown")
    console.print(f"Connected to {model_name}. Access: user folder.")
    console.print("Type '/help' for commands, '/tools' for tool list, or 'quit' to exit.\n")

    while True:
        try:
            text = Prompt.ask("[bold cyan]You[/bold cyan]").strip()

            if not text:
                continue
            if text.lower() in ("quit", "exit", "/quit"):
                break
            if text == "/help":
                console.print(HELP)
                continue
            if text == "/models":
                console.print(f"Available: {', '.join(MODELS)}")
                continue
            if text == "/clear":
                # Reset chat
                brain.initialize()
                session = brain.session
                console.print("[yellow]History cleared.[/yellow]")
                continue
            if text == "/tools":
                from .tools import ALL_TOOLS
                console.print(f"Available tools: {len(ALL_TOOLS)}")
                for t in ALL_TOOLS:
                    console.print(f"  - {t.__name__}: {t.__doc__.split(chr(10))[0] if t.__doc__ else 'No description'}")
                continue

            with console.status("[cyan]NEURA is thinking..."):
                reply = ask_model(session, text)

            console.print(Panel(Markdown(reply), title="NEURA", border_style="green"))

        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    console.print("\nGoodbye!")

if __name__ == "__main__":
    main()