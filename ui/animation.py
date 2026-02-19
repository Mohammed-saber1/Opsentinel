import asyncio
import time
from rich.console import Console
from rich.align import Align
from rich.panel import Panel
from rich.text import Text
from rich.live import Live
from rich.style import Style
from rich.layout import Layout
from rich.padding import Padding

console = Console()

# Improved "Standard" figlet font for Opsentinel
OPSENTINEL_BANNER = """
   ___                         _   _             _ 
  / _ \ _ __  ___  ___ _ __  | |_(_)_ __   ___| |
 | | | | '_ \/ __|/ _ \ '_ \ | __| | '_ \ / _ \ |
 | |_| | |_) \__ \  __/ | | || |_| | | | |  __/ |
  \___/| .__/|___/\___|_| |_| \__|_|_| |_|\___|_|
       |_|                                        
"""

# Multi-line description
DESCRIPTION_LINES = [
    "Security-Hardened DevOps AI Agent with Multi-Provider Support.",
    "Automate infrastructure, manage secrets, and control execution with confidence."
]

CREATOR = "Created by Mohammed Saber"

async def show_startup_animation():
    """Displays a professional startup animation for Opsentinel."""
    
    console.clear() 
    
    # 1. Banner Animation (Gradient)
    lines = OPSENTINEL_BANNER.strip('\n').split('\n')
    colors = ["#00B4DB", "#0083B0", "#005C97", "#363795", "#4A00E0"]
    
    banner_text = Text()
    
    # Use a single Live context to avoid flickering/multiple renders if possible
    # We will animate the banner building up
    with Live(Align.center(banner_text), refresh_per_second=20, console=console, transient=True) as live:
        for i, line in enumerate(lines):
            color = colors[i % len(colors)]
            for char in line:
                banner_text.append(char, style=f"bold {color}")
                live.update(Align.center(banner_text))
                await asyncio.sleep(0.002) 
            banner_text.append("\n")
            live.update(Align.center(banner_text))
        
        # Hold banner for a moment before clearing for final layout
        await asyncio.sleep(0.5)

    # 2. Final Static Layout (Banner + Description + Creator)
    # We assemble the final look and just print it once to avoid "3 times" effect of Live reloading
    # or separate print statements causing issues.
    
    final_layout = Text()
    
    # Re-construct banner (static)
    for i, line in enumerate(lines):
        color = colors[i % len(colors)]
        final_layout.append(line + "\n", style=f"bold {color}")
    
    # Add Description
    final_layout.append("\n")
    for line in DESCRIPTION_LINES:
        final_layout.append(line + "\n", style="italic cyan")
    
    # Print the centered content (Banner + Description)
    console.print(Align.center(final_layout))
    
    # 3. Creator Name (Strict Left Corner)
    # We use a simple left-aligned print for the creator, ensuring it's at the start of the line
    console.print(Padding(Text(CREATOR, style="bold gold1"), (1, 0, 1, 0))) # top, right, bottom, left=0

    
    # 4. Initialization Spinner
    with console.status("[bold green]Initializing System...[/]", spinner="dots2"):
        await asyncio.sleep(1.0)
    
    console.clear()
