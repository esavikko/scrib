import shutil
import sys


def main() -> None:
    if sys.argv[1:] == ["setup"]:
        setup()
    elif not sys.argv[1:]:
        run()
    else:
        sys.exit("usage: scrib [setup]")


def setup() -> None:
    from scrib import config
    from scrib.macos.iterm import install

    print(f"Settings: {config.write_default()}")
    hotkey = config.load().hotkey
    try:
        print(f"iTerm2 profile: {install(hotkey)}")
    except ValueError as error:
        sys.exit(str(error))
    print(f"Hotkey: {hotkey} (iTerm2 must be running)")
    if not shutil.which("git"):
        print("Git not found, so note history will not work: xcode-select --install")


def run() -> None:
    from scrib import config
    from scrib.core import lock
    from scrib.core.state import StateStore
    from scrib.core.store import NoteStore
    from scrib.ui.app import ScribApp

    held = lock.acquire(config.CONFIG_DIR / "lock")
    if held is None:
        sys.exit("Scrib is already running. Use the hotkey, or quit it with Ctrl+Q.")
    settings = config.load()
    state = StateStore(settings.state_file)
    ScribApp(NoteStore(settings.notes_dir, state), state).run()


if __name__ == "__main__":
    main()
