"""Settings from ~/.config/scrib/config.toml. A missing file means defaults."""
import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".config/scrib"
DEFAULT_HOTKEY = "ctrl+option+n"
DEFAULT_FILE = f"""# Folder that holds your notes
notes_dir = "~/scrib/notes"
# Global hotkey. Run `scrib setup` after changing it.
hotkey = "{DEFAULT_HOTKEY}"
"""


@dataclass(frozen=True)
class Config:
    notes_dir: Path
    state_file: Path
    hotkey: str


def write_default(config_dir: Path = CONFIG_DIR) -> Path:
    """Create the config file if there is none. Never overwrites."""
    path = config_dir / "config.toml"
    if not path.exists():
        config_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(DEFAULT_FILE, "utf-8")
    return path


def load(config_dir: Path = CONFIG_DIR) -> Config:
    try:
        data = tomllib.loads((config_dir / "config.toml").read_text("utf-8"))
    except FileNotFoundError:
        data = {}
    notes = Path(data.get("notes_dir", "~/scrib/notes")).expanduser()
    return Config(notes, config_dir / "state.json", data.get("hotkey", DEFAULT_HOTKEY))
