from datetime import datetime

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import ModalScreen
from textual.widgets import Footer, OptionList, TextArea

from scrib.core.history import History, Version


class HistoryScreen(ModalScreen):
    BINDINGS = [Binding("escape,left", "dismiss(None)", "Close")]

    def __init__(self, history: History, versions: list[Version]) -> None:
        super().__init__()
        self.history, self.versions = history, versions

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield OptionList(*(f"{datetime.fromtimestamp(v.time):%d.%m.%Y %H:%M:%S}"
                               for v in self.versions))
            yield TextArea(read_only=True)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one(OptionList).border_title = "Enter restores"
        self.query_one(OptionList).highlighted = 0
        self.query_one(OptionList).focus()

    def on_option_list_option_highlighted(self, event) -> None:
        event.stop()  # keep the main screen's list handlers out of it
        version = self.versions[event.option_index]
        self.query_one(TextArea).load_text(self.history.show(version))

    def on_option_list_option_selected(self, event) -> None:
        event.stop()
        self.dismiss(self.versions[event.option_index])

    def on_text_area_changed(self, event) -> None:
        event.stop()  # the preview must not trigger autosave
