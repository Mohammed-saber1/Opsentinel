"""
Checkpoint Store — Save and resume agent conversations.

WHY THIS EXISTS:
    If you close the terminal or the program crashes, you lose
    the entire conversation. The checkpoint store saves the state
    to a JSON file so you can pick up where you left off.

HOW IT WORKS:
    1. After each LLM turn, save state to ~/.opsto/checkpoints/<id>.json
    2. On startup, check for recent checkpoints
    3. Offer to resume if one exists

FILE FORMAT:
    JSON with: messages, config, turn count, usage stats
"""

from __future__ import annotations

import json
import os
import time
import uuid
from typing import Any


class CheckpointStore:
    """File-based checkpoint storage for conversation persistence.

    Usage:
        store = CheckpointStore()
        store.save("session-123", {"messages": [...], "turn": 5})
        data = store.load("session-123")
    """

    def __init__(self, base_dir: str = "") -> None:
        """Init with storage directory.

        Args:
            base_dir: Where to store checkpoints.
                      Default: ~/.opsto/checkpoints/
        """
        self._base_dir = base_dir or os.path.expanduser(
            "~/.opsto/checkpoints"
        )
        os.makedirs(self._base_dir, exist_ok=True)

    def save(self, session_id: str, data: dict[str, Any]) -> str:
        """Save checkpoint data for a session.

        Args:
            session_id: Unique identifier for the conversation
            data: State data to persist (must be JSON-serializable)

        Returns:
            Path to the saved checkpoint file.
        """
        data["_timestamp"] = time.time()
        data["_session_id"] = session_id

        path = os.path.join(self._base_dir, f"{session_id}.json")
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)

        return path

    def load(self, session_id: str) -> dict[str, Any] | None:
        """Load a checkpoint by session ID.

        Returns:
            The saved data, or None if not found.
        """
        path = os.path.join(self._base_dir, f"{session_id}.json")
        if not os.path.exists(path):
            return None

        with open(path) as f:
            return json.load(f)

    def list_sessions(self) -> list[dict[str, Any]]:
        """List all saved sessions (most recent first).

        Returns:
            List of {session_id, timestamp, path} dicts.
        """
        sessions = []
        for fname in os.listdir(self._base_dir):
            if not fname.endswith(".json"):
                continue

            path = os.path.join(self._base_dir, fname)
            try:
                with open(path) as f:
                    data = json.load(f)
                sessions.append({
                    "session_id": data.get("_session_id", fname[:-5]),
                    "timestamp": data.get("_timestamp", 0),
                    "path": path,
                })
            except (json.JSONDecodeError, OSError):
                continue

        return sorted(sessions, key=lambda s: s["timestamp"], reverse=True)

    def new_session_id(self) -> str:
        """Generate a new unique session ID."""
        return str(uuid.uuid4())[:8]
