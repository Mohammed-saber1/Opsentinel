from rich.panel import Panel
from rich.prompt import Prompt
from core.state import ProposedToolCall, ToolApprovalAction
from helpers.formatting_helper import console
import helpers.formatting_helper as ui_helper

async def ask_approval(tool_call: ProposedToolCall) -> ToolApprovalAction:
    """Show a tool call to the user and ask for approval.

    Displays:
    - Tool name
    - Arguments (formatted)
    - Approve / Deny prompt
    """
    # Stop the spinner if it's running so we can ask for input
    if ui_helper.current_status:
        ui_helper.current_status.stop()

    try:
        console.print()
        console.print(
            Panel(
                f"[bold yellow]Tool:[/] {tool_call.name}\n"
                f"[bold yellow]Args:[/] {tool_call.arguments}",
                title="🔧 Tool Approval Required",
                border_style="yellow",
            )
        )

        choice = Prompt.ask(
            "[yellow]Approve?[/]",
            choices=["y", "n", "yes", "no"],
            default="y",
        )

        if choice.lower() in ("y", "yes"):
            return ToolApprovalAction.APPROVE
        return ToolApprovalAction.DENY

    finally:
        # Resume the spinner
        if ui_helper.current_status:
            ui_helper.current_status.start()
