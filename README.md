# Scrib

Quick personal notes in a terminal window, opened with a global hotkey.

## Install (macOS)

    brew install python pipx git
    brew install --cask iterm2
    pipx ensurepath        # then open a new terminal
    pipx install .         # inside this folder
    scrib setup

Add iTerm2 to System Settings > General > Login Items, because the hotkey
only works while iTerm2 is running.

Update: quit Scrib (Ctrl+Q), `pipx install --force .`, then `scrib setup`.

Uninstall: `pipx uninstall scrib` and delete
`~/Library/Application Support/iTerm2/DynamicProfiles/scrib.json`.
Your notes stay.

## Keys

| Key | Action | Where |
|---|---|---|
| Ctrl+Option+N | Show or hide | Anywhere |
| Arrows, Enter, Esc | Move, open, back | Lists and editor |
| Ctrl+N | New project | Main screen |
| n / h | New note / history | Lists / note list |
| Space, r, d | Mark, rename, delete | Lists |
| x, p | Cut notes, paste into project | Lists |
| Cmd+C, X, V, Z, A | Copy, cut, paste, undo, select all | Editor |
| Ctrl+Q | Quit | Main screen |

## Settings

`~/.config/scrib/config.toml` sets `notes_dir` and `hotkey`.
After changing the hotkey run `scrib setup`.

Deleted items go to `.trash` inside the notes folder.

## Tests

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

    uv sync
    uv run python -m unittest discover tests -v

The `.python-version` file selects Python 3.13 for uv; `pyproject.toml`
allows Python 3.11 or newer.
