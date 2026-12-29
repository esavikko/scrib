"""The two list columns."""
from textual.binding import Binding
from textual.widgets import OptionList


class Column(OptionList):
    BINDINGS = [
        Binding("right", "select", show=False),
        Binding("left,escape", "app.back", show=False),
        Binding("n", "app.new_note", "Note"),
        Binding("h", "app.history", "History"),
        Binding("space", "app.mark", "Mark"),
        Binding("r", "app.rename", "Rename"),
        Binding("d", "app.delete", "Delete"),
        Binding("x", "app.cut", "Cut"),
        Binding("p", "app.paste_notes", "Paste"),
    ]
