from datetime import datetime

def current_timestamp() -> str:
    """Get current ISO timestamp."""
    return datetime.now().isoformat()

def format_time(dt: datetime, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """Format a datetime object."""
    return dt.strftime(fmt)
