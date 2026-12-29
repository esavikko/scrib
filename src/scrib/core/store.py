import itertools
import re
from datetime import datetime
from pathlib import Path

from . import template
from .files import atomic_write
from .history import History
from .models import NoteRef, Project
from .state import StateStore

# A name that still has no topic: date and time, plus _2 etc. on a clash.
UNNAMED = re.compile(r"\d{4}-\d{2}-\d{2}-\d{4}(_\d+)?")


class ChangedOnDisk(Exception):
    """The file is not what the editor last read or saved."""


def free_path(folder: Path, stem: str) -> Path:
    path = folder / f"{stem}.md"
    for n in itertools.count(2):
        if not path.exists() and not (folder / "refined" / path.name).exists():
            return path
        path = folder / f"{stem}_{n}.md"


class NoteStore:
    def __init__(self, root: Path, state: StateStore) -> None:
        self.root = root
        self.state = state
        root.mkdir(parents=True, exist_ok=True)
        self.history = History(root)

    def projects(self) -> list[Project]:
        opened = self.state.opened()
        found = []
        for path in self.root.iterdir():
            if path.is_dir() and not path.name.startswith("."):
                edited = max((p.stat().st_mtime for p in self._files(path)), default=0)
                last = max(opened.get(path.name, 0), edited)
                found.append(Project(path.name, path, last))
        return sorted(found, key=lambda p: p.last_used, reverse=True)

    def notes(self, project: Project) -> list[NoteRef]:
        refs = [self._ref(p) for p in self._files(project.path)]
        return sorted(refs, key=lambda n: n.modified, reverse=True)

    def create_project(self, name: str) -> Project:
        name = self._valid(name)
        path = self.root / name
        path.mkdir()  # FileExistsError if the project is already there
        self.state.mark_opened(name)
        return Project(name, path, self.state.opened()[name])

    def create_note(self, project: Project) -> NoteRef:
        path = free_path(project.path, f"{datetime.now():%Y-%m-%d-%H%M}")
        atomic_write(path, template.NEW_NOTE)
        return self._ref(path)

    def read(self, note: NoteRef) -> str:
        # newline="" keeps line endings exactly as they are on disk
        with note.path.open(encoding="utf-8", newline="") as f:
            return f.read()

    def write(self, note: NoteRef, text: str, expected: str | None = None) -> None:
        """Save. With `expected`, refuse if someone else changed or removed the file."""
        if expected is not None:
            if not note.path.exists() or self.read(note) != expected:
                raise ChangedOnDisk(note.path)
        atomic_write(note.path, text)

    def add_topic_suffix(self, note: NoteRef) -> NoteRef:
        """Rename once, from date-time to date-time-topic."""
        slug = template.slug(template.topic(self.read(note)))
        if not slug or not UNNAMED.fullmatch(note.path.stem):
            return note
        stamp = note.path.stem.split("_")[0]
        return self._move(note.path, note.path.parent, f"{stamp}-{slug}")

    def rename_project(self, project: Project, name: str) -> Path:
        target = self.root / self._valid(name)
        # samefile allows a change of letter case on a Mac
        if target.exists() and not target.samefile(project.path):
            raise FileExistsError(f"{target.name} already exists")
        self._rename(project.path, target)
        self.state.mark_opened(target.name)
        return target

    def trash_project(self, project: Project) -> None:
        trash = self.root / ".trash"
        trash.mkdir(exist_ok=True)
        self._rename(project.path, trash / f"{project.name}-{datetime.now():%Y%m%d-%H%M%S%f}")

    def rename_note(self, note: NoteRef, title: str) -> NoteRef:
        """Set the topic line and the topic part of the file name."""
        title = title.strip()
        slug = template.slug(title)
        if not slug:
            raise ValueError("A note name needs at least one letter or number")
        text = self.read(note)
        changed = re.sub(r"(?m)^#Topic:[^\r\n]*", lambda m: f"#Topic: {title}", text, count=1)
        if changed != text:
            self.write(note, changed)
        stamp = re.match(r"\d{4}-\d{2}-\d{2}-\d{4}", note.path.stem)
        stem = f"{stamp[0]}-{slug}" if stamp else slug
        if stem == note.path.stem:
            return self._ref(note.path)
        return self._move(note.path, note.path.parent, stem)

    def move_note(self, note: NoteRef, project: Project) -> NoteRef:
        if note.path.parent == project.path:
            return note
        return self._move(note.path, project.path, note.path.stem)

    def trash_note(self, note: NoteRef) -> None:
        folder = self.root / ".trash" / note.path.parent.name
        folder.mkdir(parents=True, exist_ok=True)
        self._move(note.path, folder, note.path.stem)

    def _rename(self, source: Path, target: Path) -> None:
        self.history.commit("Before move")
        source.rename(target)
        self.history.moved(source, target)

    def _move(self, source: Path, folder: Path, stem: str) -> NoteRef:
        """Move a note, and its refined copy if it has one."""
        target = free_path(folder, stem)
        refined = source.parent / "refined" / source.name
        self.history.commit("Before move")
        source.rename(target)
        if refined.exists():
            (folder / "refined").mkdir(exist_ok=True)
            refined.rename(folder / "refined" / target.name)
        self.history.moved(source, target)
        return self._ref(target)

    def _valid(self, name: str) -> str:
        name = name.strip()
        if not name or name.startswith(".") or "/" in name:
            raise ValueError("A project name cannot be empty, start with . or contain /")
        return name

    def _files(self, folder: Path) -> list[Path]:
        return [p for p in folder.glob("*.md") if p.is_file() and not p.name.startswith(".")]

    def _ref(self, path: Path) -> NoteRef:
        text = path.read_text("utf-8", errors="replace")
        return NoteRef(path, template.topic(text) or path.stem, path.stat().st_mtime)
