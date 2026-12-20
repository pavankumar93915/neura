"""NEURA CLI - Terminal interface for the AI assistant."""

import sys
import os
import time
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt, Confirm

from .runtime import create_session, ask_model
from .config import MODELS

console = Console()

HELP = """Commands:
  /help    - Show this help
  /models  - List available models
  /clear   - Clear conversation history
  quit     - Exit NEURA
"""

def main():
    console.print(Panel("NEURA AI Assistant - Terminal Brain v5.0", style="cyan"))

    try:
        client, session = create_session()
    except Exception as e:
        console.print(f"[red]Failed to initialize NEURA: {e}[/red]")
        sys.exit(1)

    console.print(f"Connected to {session['model']}. Access: user folder.")
    console.print("Type '/help' for commands or 'quit' to exit.\n")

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
                _, session = create_session()
                console.print("[yellow]History cleared.[/yellow]")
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
