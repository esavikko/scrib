"""Note history in a Git repository inside the notes folder.

Renames are recorded in the commit message rather than guessed by Git,
which can confuse short, near-identical notes.
"""
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .files import atomic_write
from .models import NoteRef


@dataclass(frozen=True)
class Version:
    commit: str
    time: float
    path: str  # relative to the notes folder, at that time


class History:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.error = ""  # why the last commit failed, if it did
        try:
            if not (root / ".git").exists():
                self._git("init", "-q")
                atomic_write(root / ".gitignore", ".DS_Store\n.*.tmp\n")
        except (OSError, subprocess.CalledProcessError) as error:
            self.error = str(error)
        self.commit("Changes found at start")

    def commit(self, message: str) -> bool:
        """Commit everything. False if nothing changed or Git failed."""
        try:
            self._git("add", "-A")
            if not self._git("status", "--porcelain"):
                self.error = ""
                return False
            self._git("commit", "-q", "-m", message)
        except (OSError, subprocess.CalledProcessError) as error:
            self.error = getattr(error, "stderr", b"").decode(errors="replace") or str(error)
            return False
        self.error = ""
        return True

    def moved(self, old: Path, new: Path) -> None:
        names = [p.relative_to(self.root).as_posix() for p in (old, new)]
        self.commit(json.dumps(["move", *names], ensure_ascii=False))

    def versions(self, note: NoteRef) -> list[Version]:
        """Newest first, following renames and moves."""
        try:
            log = self._git("log", "--no-renames", "--name-status", "--format=%x01%H %ct %s")
        except (OSError, subprocess.CalledProcessError):
            return []
        name = note.path.relative_to(self.root).as_posix()
        found = []
        for block in log.decode("utf-8", errors="replace").split("\x01")[1:]:
            head, *lines = block.strip().split("\n")
            commit, time, message = head.split(" ", 2)
            if message.startswith('["move"'):
                _, old, new = json.loads(message)
                if name == new or name.startswith(new + "/"):
                    name = old + name[len(new):]
                continue
            changes = dict(line.split("\t")[::-1] for line in lines if line)
            status = changes.get(name)
            if status and status != "D":
                found.append(Version(commit, float(time), name))
            if status == "A":
                break  # the note was created here
        return found

    def show(self, version: Version) -> str:
        return self._git("show", f"{version.commit}:{version.path}").decode("utf-8", errors="replace")

    def restore(self, note: NoteRef, version: Version) -> None:
        self.commit("Before restore")
        atomic_write(note.path, self.show(version))
        self.commit("Restore an earlier version")

    def _git(self, *args: str) -> bytes:
        settings = ("user.name=Scrib", "user.email=scrib@localhost", "commit.gpgsign=false",
                    "core.hooksPath=/dev/null", "core.quotePath=false")
        command = ["git", "-C", str(self.root)]
        for setting in settings:
            command += ["-c", setting]
        return subprocess.run([*command, *args], capture_output=True, check=True).stdout
