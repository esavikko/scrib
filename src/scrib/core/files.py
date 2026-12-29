import os
from pathlib import Path


def atomic_write(path: Path, text: str) -> None:
    """Write to a temporary file, then swap it in, so no half-written files."""
    tmp = path.with_name(f".{path.name}.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
