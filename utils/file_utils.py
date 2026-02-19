import os

def ensure_directory(path: str) -> None:
    """Ensure a directory exists."""
    os.makedirs(path, exist_ok=True)

def read_text(path: str) -> str:
    """Read text from a file."""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def write_text(path: str, content: str) -> None:
    """Write text to a file."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
