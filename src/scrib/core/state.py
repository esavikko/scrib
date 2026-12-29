import json
import time
from pathlib import Path

from .files import atomic_write


class StateStore:
    """Remembers when each project was last opened."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def opened(self) -> dict[str, float]:
        try:
            return json.loads(self.path.read_text("utf-8"))
        except (FileNotFoundError, ValueError):
            return {}  # losing this only affects the sort order

    def mark_opened(self, project_name: str) -> None:
        data = self.opened() | {project_name: time.time()}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(self.path, json.dumps(data))
