import tempfile
import unittest
from pathlib import Path

from scrib.core.state import StateStore
from scrib.core.store import NoteStore
from scrib.ui.app import ScribApp
from scrib.ui.dialogs import Conflict


class UiTest(unittest.IsolatedAsyncioTestCase):
    async def test_write_rename_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = StateStore(Path(tmp) / "state.json")
            store = NoteStore(Path(tmp) / "notes", state)
            app = ScribApp(store, state)
            async with app.run_test() as pilot:
                await pilot.press("ctrl+n", "w", "enter")
                await pilot.press("n", "h", "i", "enter", "x")
                await pilot.pause()
                first = app.editor.note.path
                self.assertTrue(first.name.endswith("-hi.md"))
                await pilot.press("escape")
                self.assertEqual(first.read_text(), "#Topic: hi\nx")
                await pilot.press("n", "y", "o", "escape")
                self.assertEqual(len(store.notes(store.projects()[0])), 2)
                await pilot.press("down", "enter", "z")
                await pilot.pause()
                app.editor.note.path.write_text("outside")
                await pilot.press("escape")
                await pilot.pause()
                self.assertIsInstance(app.screen, Conflict)
                await pilot.press("c")
                await pilot.pause()
                self.assertEqual(len(store.notes(store.projects()[0])), 3)
                await pilot.press("ctrl+q")

    async def test_mark_rename_move_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = StateStore(Path(tmp) / "state.json")
            store = NoteStore(Path(tmp) / "notes", state)
            app = ScribApp(store, state)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.press("ctrl+n", "a")
                self.assertGreater(app.screen.query_one("Input").content_region.height, 0)
                await pilot.press("enter", "n", "h", "i", "escape")
                refined = store.root / "a/refined"
                refined.mkdir()
                (refined / app.editor.note.path.name).write_text("r")
                await pilot.press("r", "2", "enter")  # typing replaces the old name
                await pilot.pause()
                self.assertEqual(app.editor.text, "#Topic: 2")
                self.assertTrue((refined / app.editor.note.path.name).exists())
                await pilot.press("enter", "end", "z", "escape", "h", "down", "enter")
                await pilot.pause()
                self.assertEqual(app.editor.text, "#Topic: 2")
                await pilot.press("space", "x", "left", "ctrl+n", "b", "enter", "p")
                await pilot.pause()
                self.assertEqual(len(list((store.root / "b").glob("*-2.md"))), 1)
                self.assertEqual(len(list((store.root / "b/refined").glob("*.md"))), 1)
                await pilot.press("d", "y")
                await pilot.pause()
                self.assertEqual(len(list((store.root / ".trash/b").glob("*.md"))), 1)
                await pilot.press("left", "r", "c", "enter", "d", "y")
                await pilot.pause()
                self.assertEqual(len(store.projects()), 1)


if __name__ == "__main__":
    unittest.main()
