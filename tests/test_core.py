import os
import tempfile
import unittest
from pathlib import Path

from scrib import config
from scrib.core import template
from scrib.core.models import Project
from scrib.core.state import StateStore
from scrib.core.store import ChangedOnDisk, NoteStore
from scrib.macos import iterm


class CoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.store = NoteStore(self.tmp / "notes", StateStore(self.tmp / "state.json"))
        self.project = self.store.create_project("work")

    def test_new_note_and_clash(self):
        first = self.store.create_note(self.project)
        second = self.store.create_note(self.project)
        self.assertEqual(self.store.read(first), "#Topic: ")
        self.assertNotEqual(first.path, second.path)

    def test_rename_once(self):
        note = self.store.create_note(self.project)
        self.assertEqual(self.store.add_topic_suffix(note), note)  # no topic yet
        self.store.write(note, "#Topic: Budjetti ja sää!\r\nbody")
        named = self.store.add_topic_suffix(note)
        self.assertTrue(named.path.name.endswith("-budjetti-ja-sää.md"))
        self.assertEqual(named.title, "Budjetti ja sää!")
        self.assertEqual(self.store.read(named), "#Topic: Budjetti ja sää!\r\nbody")
        self.store.write(named, "#Topic: other")
        self.assertEqual(self.store.add_topic_suffix(named).path, named.path)

    def test_slug_length(self):
        self.assertEqual(template.slug("abcde " * 20), "-".join(["abcde"] * 8))
        self.assertEqual(len(template.slug("x" * 80)), 50)

    def test_outside_change_is_not_overwritten(self):
        note = self.store.create_note(self.project)
        note.path.write_text("changed elsewhere", "utf-8")
        with self.assertRaises(ChangedOnDisk):
            self.store.write(note, "mine", expected="#Topic: ")
        self.assertEqual(self.store.read(note), "changed elsewhere")

    def test_projects_sorted_by_last_used(self):
        other = self.store.create_project("home")
        self.assertEqual(self.store.projects()[0].name, "home")
        note = self.store.create_note(self.project)
        later = other.last_used + 100
        os.utime(note.path, (later, later))
        self.assertEqual(self.store.projects()[0].name, "work")

    def test_listing_skips_refined_and_hidden(self):
        (self.project.path / "refined").mkdir()
        (self.project.path / "refined/a.md").write_text("x")
        (self.project.path / ".hidden.md").write_text("x")
        self.assertEqual(self.store.notes(self.project), [])

    def test_bad_names_and_bad_state(self):
        for name in ("", ".git", "a/b"):
            with self.assertRaises(ValueError):
                self.store.create_project(name)
        (self.tmp / "state.json").write_text("{broken")
        self.assertEqual(len(self.store.projects()), 1)

    def test_history_follows_moves_and_restores(self):
        history = self.store.history
        other = self.store.create_note(self.project)  # identical new text
        history.commit("x")
        note = self.store.create_note(self.project)
        history.commit("x")
        self.store.write(note, "#Topic: ää\nfirst")
        history.commit("x")
        note = self.store.add_topic_suffix(note)
        note = self.store.rename_note(note, "New name")
        home = self.store.create_project("home")
        note = self.store.move_note(note, home)
        path = self.store.rename_project(home, "hömma")
        note = self.store.notes(Project("hömma", path, 0))[0]
        self.store.write(note, "second")
        history.commit("x")
        texts = [history.show(v) for v in history.versions(note)]
        self.assertEqual(texts, ["second", "#Topic: New name\nfirst", "#Topic: ää\nfirst", "#Topic: "])
        history.restore(note, history.versions(note)[2])
        self.assertEqual(self.store.read(note), "#Topic: ää\nfirst")
        self.assertEqual(history.show(history.versions(note)[1]), "second")
        self.assertEqual(len(history.versions(other)), 1)
        self.assertEqual(history.error, "")

    def test_hotkey(self):
        default = iterm.parse_hotkey("ctrl+option+n")
        self.assertEqual(default["HotKey Key Code"], 45)
        self.assertEqual(default["HotKey Modifier Flags"], 786432)
        self.assertEqual(default["HotKey Characters"], "\x0e")
        self.assertEqual(iterm.parse_hotkey("Cmd+Shift+5")["HotKey Key Code"], 23)
        for bad in ("n", "shift+n", "hyper+n", "ctrl+f1", ""):
            with self.assertRaises(ValueError):
                iterm.parse_hotkey(bad)
        config.write_default(self.tmp)
        self.assertEqual(config.load(self.tmp).hotkey, "ctrl+option+n")

    def test_config(self):
        self.assertEqual(config.load(self.tmp).notes_dir, Path.home() / "scrib/notes")
        (self.tmp / "config.toml").write_text('notes_dir = "/x/y"')
        self.assertEqual(config.load(self.tmp).notes_dir, Path("/x/y"))


if __name__ == "__main__":
    unittest.main()
