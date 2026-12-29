"""Install an iTerm2 dynamic profile that opens Scrib from a global hotkey."""
import json
import shlex
import sys
from pathlib import Path

PROFILE_DIR = Path.home() / "Library/Application Support/iTerm2/DynamicProfiles"
MODIFIERS = {"shift": 1 << 17, "ctrl": 1 << 18, "option": 1 << 19, "cmd": 1 << 20}
# macOS virtual key codes, by key position
KEY_CODES = dict(zip("asdfhgzxcv", range(10))) | dict(zip("bqweryt", range(11, 18)))
KEY_CODES |= dict(zip("123465", range(18, 24))) | {
    "9": 25, "7": 26, "8": 28, "0": 29, "o": 31, "u": 32, "i": 34, "p": 35,
    "l": 37, "j": 38, "k": 40, "n": 45, "m": 46, "space": 49}


COMMAND = 0x100000
# iTerm2 keeps Cmd shortcuts, so translate them into keys Scrib receives.
# Action 11 means "send hex code". Cmd+V already pastes, so it is not mapped.
CMD_KEYS = {
    "c": "0x03",  # copy (Ctrl+C)
    "x": "0x18",  # cut (Ctrl+X)
    "z": "0x1a",  # undo (Ctrl+Z)
    "a": "0x1b 0x5b 0x31 0x38 0x7e",  # select all (F7)
}


def parse_hotkey(hotkey: str) -> dict:
    """Turn a text such as ctrl+option+n into iTerm2 profile settings."""
    *names, key = hotkey.lower().replace(" ", "").split("+")
    if key not in KEY_CODES or not set(names) <= set(MODIFIERS) or not set(names) - {"shift"}:
        raise ValueError(
            f"Cannot use hotkey {hotkey!r}. Join ctrl, option or cmd (shift optional) "
            "to a letter, digit or space with +."
        )
    plain = " " if key == "space" else key
    typed = chr(ord(key) - 96) if "ctrl" in names and len(key) == 1 and key.isalpha() else plain
    return {
        "Has Hotkey": True,
        "HotKey Key Code": KEY_CODES[key],
        "HotKey Characters": typed,
        "HotKey Characters Ignoring Modifiers": plain,
        "HotKey Modifier Flags": sum(MODIFIERS[name] for name in set(names)),
    }


def profile(hotkey: str) -> dict:
    return parse_hotkey(hotkey) | {
        "Name": "Scrib",
        "Guid": "scrib-hotkey-window",
        "Custom Command": "Yes",
        # Absolute path: iTerm2 does not load your shell's PATH here.
        "Command": f"{shlex.quote(sys.executable)} -m scrib.cli",
        "Columns": 100,
        "Rows": 30,
        "HotKey Window AutoHides": False,
        "HotKey Window Floats": True,
        "HotKey Window Animates": False,
        "Space": -1,  # all Spaces
        "Option Key Sends": 2,  # Esc+
        "Keyboard Map": {
            f"{ord(key):#x}-{COMMAND:#x}": {"Action": 11, "Text": code}
            for key, code in CMD_KEYS.items()
        },
    }


def install(hotkey: str) -> Path:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    path = PROFILE_DIR / "scrib.json"
    path.write_text(json.dumps({"Profiles": [profile(hotkey)]}, indent=2))
    return path
