import os
import subprocess


def _run(command: str, data: bytes | None = None) -> bytes:
    # Without a UTF-8 locale these tools garble letters such as ä and ö.
    env = {**os.environ, "LC_ALL": "en_US.UTF-8"}
    return subprocess.run([command], input=data, capture_output=True, env=env).stdout


def copy(text: str) -> None:
    _run("pbcopy", text.encode())


def paste() -> str:
    return _run("pbpaste").decode("utf-8", errors="replace")
