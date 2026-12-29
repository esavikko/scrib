"""The editor column: a TextArea that knows which note it holds."""
import sys

from textual import events
from textual.binding import Binding
from textual.widgets import TextArea

from scrib.core.models import NoteRef
from scrib.macos import clipboard


class NoteEditor(TextArea):
    BINDINGS = [
        Binding("escape", "app.back", "Back", priority=True),
        Binding("alt+left,alt+b", "cursor_word_left", show=False),
        Binding("alt+right,alt+f", "cursor_word_right", show=False),
        Binding("alt+shift+left", "cursor_word_left(True)", show=False),
        Binding("alt+shift+right", "cursor_word_right(True)", show=False),
    ]

    note: NoteRef | None = None
    disk = ""  # the file as last read or saved
    clean = ""  # the editor text that matches it

    @property
    def dirty(self) -> bool:
        return self.note is not None and self.text != self.clean

    def open(self, note: NoteRef | None, text: str = "") -> None:
        self.note = note
        self.read_only = note is None
        self.load_text(text)
        self.disk, self.clean = text, self.text

    def saved(self) -> None:
        self.disk = self.clean = self.text

    def on_key(self, event: events.Key) -> None:
        # Enter on the topic line finishes it. Run after the newline is in.
        row = self.cursor_location[0]
        if event.key == "enter" and self.document.get_line(row).startswith("#Topic:"):
            self.call_after_refresh(self.app.finish_topic)

    def action_paste(self) -> None:
        if sys.platform != "darwin":
            return super().action_paste()
        if not self.read_only and (text := clipboard.paste()):
            result = self.replace(text, *self.selection)
            self.move_cursor(result.end_location)
