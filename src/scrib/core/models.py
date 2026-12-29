from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Project:
    name: str
    path: Path
    last_used: float  # newest of last opened and last edited


@dataclass(frozen=True)
class NoteRef:
    path: Path
    title: str  # from the #Topic line, else file name
    modified: float
