from rich.console import Console
from rich.status import Status
from typing import Optional

# Rich console for formatted output
console = Console()

# Shared status object to allow prompts to interrupt spinner
current_status: Optional[Status] = None
