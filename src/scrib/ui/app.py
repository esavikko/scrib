import sys

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import Footer, OptionList, TextArea

from scrib.core.state import StateStore
from scrib.core.store import ChangedOnDisk, NoteStore
from scrib.macos import clipboard

from .browser import Column
from .dialogs import AskName, Confirm, Conflict
from .editor import NoteEditor
from .history_screen import HistoryScreen

AUTOSAVE_SECONDS = 2


class ScribApp(App):
    CSS = """
    Column { height: 1fr; border: round $panel; }
    Column:focus, NoteEditor:focus { border: round $accent; }
    #projects { width: 1fr; }
    #notes { width: 2fr; }
    NoteEditor { width: 4fr; border: round $panel; }
    ModalScreen { align: center middle; }
    ModalScreen > * { width: 60; background: $surface; }
    ModalScreen > Label { padding: 1; }
    HistoryScreen > Horizontal { width: 100%; height: 1fr; }
    HistoryScreen OptionList { width: 26; height: 1fr; }
    HistoryScreen > Footer { width: 100%; }
    """
    BINDINGS = [
        Binding("ctrl+n", "new_project", "New project", priority=True),
        Binding("ctrl+q", "quit", "Quit", priority=True),
    ]

    def __init__(self, store: NoteStore, state: StateStore) -> None:
        super().__init__()
        self.store, self.state = store, state
        self.project_list, self.note_list = [], []
        self.shown = None  # path of the project whose notes are listed
        self.timer = None
        self.marked, self.cut_paths = set(), set()

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Column(id="projects")
            yield Column(id="notes")
            yield NoteEditor(id="editor")
        yield Footer()

    def on_mount(self) -> None:
        self.projects, self.notes = self.query_one("#projects"), self.query_one("#notes")
        self.editor = self.query_one(NoteEditor)
        self.projects.border_title, self.notes.border_title = "Projects", "Notes"
        self.editor.open(None)
        self.reload_lists()
        self.projects.focus()
        self.commit()
        if not self.project_list:
            self.notify("Press Ctrl+N to create your first project.")

    # Lists

    def current(self, column: OptionList, items: list):
        index = column.highlighted
        return items[index] if index is not None and index < len(items) else None

    def fill(self, column: OptionList, items: list, labels: list, selected) -> None:
        column.clear_options()
        column.add_options([self.label(item.path, text) for item, text in zip(items, labels)])
        if items:
            paths = [item.path for item in items]
            column.highlighted = paths.index(selected) if selected in paths else 0

    def label(self, path, text: str) -> Text:
        mark = "✂ " if path in self.cut_paths else "● " if path in self.marked else ""
        return Text(mark + text)

    def reload_lists(self, project=None, note=None) -> None:
        """Read the disk again, keeping the selection where possible."""
        self.project_list = self.store.projects()
        self.fill(self.projects, self.project_list,
                  [p.name for p in self.project_list], project or self.shown)
        chosen = self.current(self.projects, self.project_list)
        self.shown = chosen.path if chosen else None
        self.note_list = self.store.notes(chosen) if chosen else []
        note = note or (self.editor.note.path if self.editor.note else None)
        self.fill(self.notes, self.note_list, [n.title for n in self.note_list], note)
        self.show_note(reread=True)

    def show_note(self, reread: bool = False) -> None:
        """Put the highlighted note in the editor."""
        note = self.current(self.notes, self.note_list)
        editor = self.editor
        same = note and editor.note and note.path == editor.note.path
        if same and (not reread or editor.dirty or self.store.read(note) == editor.disk):
            return  # keep the cursor and undo history
        if not same and not self.leave():
            return
        note = self.current(self.notes, self.note_list)
        editor.open(note, self.store.read(note) if note else "")

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_list is self.notes:
            return self.show_note()
        chosen = self.current(self.projects, self.project_list)
        if chosen and chosen.path != self.shown and self.leave():
            self.shown = chosen.path
            self.note_list = self.store.notes(chosen)
            self.fill(self.notes, self.note_list, [n.title for n in self.note_list], None)
            self.show_note()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list is self.projects:
            if chosen := self.current(self.projects, self.project_list):
                self.state.mark_opened(chosen.name)
                self.notes.focus()
        elif self.editor.note:
            self.editor.focus()

    def action_back(self) -> None:
        if self.focused is self.editor:
            if self.leave():
                self.reload_lists()
                self.notes.focus()
        else:
            self.projects.focus()

    # Saving

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if self.timer:
            self.timer.stop()
        if self.editor.dirty:
            self.timer = self.set_timer(AUTOSAVE_SECONDS, self.save)

    def save(self) -> bool:
        """True when nothing is left unsaved."""
        editor = self.editor
        if not editor.dirty:
            return True
        if len(self.screen_stack) > 1:
            return False  # a dialog is already asking
        try:
            self.store.write(editor.note, editor.text, expected=editor.disk)
        except ChangedOnDisk:
            self.push_screen(Conflict(), self.resolve)
            return False
        except OSError as error:
            self.notify(f"Not saved: {error}", severity="error")
            return False
        editor.saved()
        return True

    def resolve(self, choice: str) -> None:
        editor, note = self.editor, self.editor.note
        if choice == "copy":
            project = self.current(self.projects, self.project_list)
            note = self.store.create_note(project)
        self.commit()  # keeps the outside version if we overwrite it
        self.store.write(note, editor.text)
        editor.note = note
        editor.saved()
        self.reload_lists(note=note.path)

    def rename(self) -> None:
        """Add the topic to the file name and refresh this note's list entry."""
        old = self.editor.note
        if not old or not old.path.exists():
            return
        new = self.store.add_topic_suffix(old)
        for paths in (self.marked, self.cut_paths):
            if old.path in paths:
                paths.remove(old.path)
                paths.add(new.path)
        self.editor.note = new
        for index, item in enumerate(self.note_list):
            if item.path == old.path:
                self.note_list[index] = new
                self.notes.replace_option_prompt_at_index(index, self.label(new.path, new.title))

    def leave(self) -> bool:
        """Save and name the open note before moving away from it."""
        if not self.save():
            return False
        self.rename()
        self.commit()
        return True

    def commit(self) -> None:
        self.store.history.commit("Edit notes")
        if self.store.history.error:
            self.notify(f"History not saved: {self.store.history.error}",
                        severity="error", markup=False)

    def finish_topic(self) -> None:
        if self.save():
            self.rename()

    def on_app_blur(self) -> None:
        if self.save():
            self.commit()

    def on_app_focus(self) -> None:
        if len(self.screen_stack) == 1 and self.save():
            self.reload_lists()

    # Commands

    def action_new_project(self) -> None:
        if len(self.screen_stack) > 1:
            return
        def create(name: str) -> None:
            if not name or not self.leave():
                return
            try:
                project = self.store.create_project(name)
            except (ValueError, OSError) as error:
                self.notify(str(error), severity="error")
                return
            self.reload_lists(project=project.path)
            self.notes.focus()

        self.push_screen(AskName("New project name"), create)

    # Marking and file operations

    def focused_column(self):
        column = self.focused
        return column, self.project_list if column is self.projects else self.note_list

    def targets(self) -> list:
        """The marked items in this column, or else the highlighted one."""
        column, items = self.focused_column()
        marked = [item for item in items if item.path in self.marked]
        current = self.current(column, items)
        return marked or ([current] if current else [])

    def done(self, **select) -> None:
        """Reopen the editor and lists after files have moved."""
        self.editor.open(None)
        self.reload_lists(**select)

    def action_mark(self) -> None:
        column, items = self.focused_column()
        if item := self.current(column, items):
            index = column.highlighted
            self.marked ^= {item.path}
            self.reload_lists()
            column.highlighted = min(index + 1, column.option_count - 1)

    def action_rename(self) -> None:
        if not self.leave():
            return
        column, items = self.focused_column()
        item = self.current(column, items)
        if not item:
            return
        is_project = column is self.projects
        old = item.name if is_project else item.title

        def rename(name: str) -> None:
            if not name or name == old:
                return
            try:
                if is_project:
                    self.done(project=self.store.rename_project(item, name))
                else:
                    self.done(note=self.store.rename_note(item, name).path)
                self.marked.discard(item.path)
            except (ValueError, OSError) as error:
                self.notify(str(error), severity="error")

        self.push_screen(AskName("Rename to", old), rename)

    def action_delete(self) -> None:
        if not self.leave() or not (items := self.targets()):
            return
        is_project = self.focused is self.projects
        kind = "project(s), with all their notes," if is_project else "note(s)"

        def delete(yes: bool) -> None:
            if not yes:
                return
            for item in items:
                (self.store.trash_project if is_project else self.store.trash_note)(item)
                self.marked.discard(item.path)
                self.cut_paths.discard(item.path)
            self.done()

        names = ", ".join(i.name if is_project else i.title for i in items[:3])
        self.push_screen(Confirm(f"Move {len(items)} {kind} to the trash?\n{names}"), delete)

    def action_cut(self) -> None:
        if self.focused is self.projects:
            self.notify("Cut and paste move notes between projects.")
        elif self.leave():
            self.cut_paths = {item.path for item in self.targets()}
            self.marked -= self.cut_paths
            self.reload_lists()

    def action_paste_notes(self) -> None:
        project = self.current(self.projects, self.project_list)
        if not project or not self.cut_paths:
            self.notify("Nothing to paste. Cut notes with x first.")
        elif self.leave():
            for source in self.store.projects():
                for note in self.store.notes(source):
                    if note.path in self.cut_paths:
                        self.store.move_note(note, project)
            self.cut_paths.clear()
            self.done()

    def action_new_note(self) -> None:
        if len(self.screen_stack) > 1:
            return
        project = self.current(self.projects, self.project_list)
        if not project:
            self.notify("Create a project first with Ctrl+N.")
            return
        if not self.leave():
            return
        self.state.mark_opened(project.name)
        note = self.store.create_note(project)
        self.reload_lists(project=project.path, note=note.path)
        self.editor.focus()
        self.editor.move_cursor(self.editor.document.end)

    def action_history(self) -> None:
        if self.focused is not self.notes or not self.editor.note or not self.leave():
            return
        history, note = self.store.history, self.editor.note
        versions = history.versions(note)
        if not versions:
            self.notify("No history for this note yet.")
            return

        def restore(version) -> None:
            if version:
                history.restore(note, version)
                self.done(note=note.path)

        self.push_screen(HistoryScreen(history, versions), restore)

    async def action_quit(self) -> None:
        if len(self.screen_stack) == 1 and self.leave():
            self.exit()

    def copy_to_clipboard(self, text: str) -> None:
        super().copy_to_clipboard(text)
        if sys.platform == "darwin":
            clipboard.copy(text)
