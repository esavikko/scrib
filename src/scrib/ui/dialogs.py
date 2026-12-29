from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Input, Label


class AskName(ModalScreen[str]):
    BINDINGS = [Binding("escape", "dismiss('')")]

    def __init__(self, question: str, value: str = "") -> None:
        super().__init__()
        self.question, self.value = question, value

    def compose(self) -> ComposeResult:
        yield Label(Text(f"{self.question}\nEnter to confirm, Esc to cancel"))
        yield Input(self.value)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value)


class Confirm(ModalScreen[bool]):
    BINDINGS = [Binding("y", "dismiss(True)"), Binding("n,escape", "dismiss(False)")]

    def __init__(self, question: str) -> None:
        super().__init__()
        self.question = question

    def compose(self) -> ComposeResult:
        yield Label(Text(f"{self.question}\n\ny  yes    n  no"))


class Conflict(ModalScreen[str]):
    BINDINGS = [Binding("o", "dismiss('overwrite')"), Binding("c", "dismiss('copy')")]

    def compose(self) -> ComposeResult:
        yield Label(
            "This note changed on disk.\n\n"
            "c  keep both: save your text as a new note\n"
            "o  overwrite the file with your text"
        )
