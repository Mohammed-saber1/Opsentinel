import logging
from rich.logging import RichHandler

def setup_logging(level: str = "INFO") -> None:
    """Configure logging with Rich."""
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True)]
    )
