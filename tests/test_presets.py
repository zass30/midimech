import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
import pygame as pg
from src.core import Core
from src.presets import capture, Songs


class PresetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for filename in ("scales.yaml", "icon.png"):
            shutil.copy(filename, temp.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)
        self.addCleanup(pg.quit)
        self.start()

    def start(self, size=200, extra=""):
        Path("settings.ini").write_text(
            f"[general]\nsize={size}\nlaunchpad=false\nindependent_sustain=true\n"
            "left_pedal=linnstrument:1:65\nright_pedal=linnstrument:1:64\n" + extra)
        with patch("src.core.rtmidi2") as midi, patch("src.core.signal.signal"):
            midi.get_out_ports.return_value = ["midimech", "split"]
            midi.get_in_ports.return_value = []
            midi.MidiOut.side_effect = [MagicMock(), MagicMock()]
            self.c = Core()
        self.bar = self.c.presets
        self.frame()

    def frame(self, *events):
        for e in events:
            pg.event.post(e)
        self.c.logic(0.016)
        self.c.render()
        self.c.draw()

    def click(self, key):
        if key != "list" and not self.bar.popup:
            self.click("list")
        if self.bar.popup == "list" and key in ("up","down","startup","delete","save","rename"):
            self.click("manage")
        button = self.c.btn_presets if key == "list" else self.bar.buttons[key]
        pos = button.rect.center
        self.frame(*(pg.event.Event(t, button=1, pos=pos)
                     for t in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)))
        self.frame()

    def save_as(self, text):
        self.click("new")
        self.frame(pg.event.Event(pg.TEXTINPUT, text=text))
        self.click("confirm")

    def shortcut(self, n):
        self.frame(pg.event.Event(pg.KEYDOWN, key=pg.K_0+n, mod=pg.KMOD_CTRL),
                   pg.event.Event(pg.KEYUP, key=pg.K_0+n, mod=0))

    def test_order_and_recall(self):
        c = self.c
        self.assertEqual((c.octave, c.split_state), (-1, False))
        self.save_as("Practice")
        c.set_tonic(5)
        c.set_scale(0, 5)
        c.toggle_sharps_flats()
        c.toggle_split()
        c.options.octave_split = 1
        c.move_board(1)
        song = capture(c)
        self.save_as("F minor")
        self.click("up")
        self.shortcut(2)
        self.assertEqual(capture(c), self.bar.default)
        self.shortcut(1)
        self.assertEqual(capture(c), song)
        self.assertEqual(c.mode_name, "Minor")
        self.assertEqual(c.NOTES[5], "F")
        self.assertTrue(all(call.args[0] >> 4 == 11 for call in c.midi_out.send_raw.call_args_list))
        self.start(128)
        self.assertEqual(self.c.octave, -1)
        self.assertFalse(self.c.split_state)
        self.assertIsNone(self.bar.index)
        self.click("list")
        self.click(0)
        self.assertEqual(capture(self.c), song)

    def test_save_delete(self):
        self.save_as("Test")
        self.c.octave = 0
        self.click("save")
        self.click("delete")
        self.click("cancel")
        self.assertEqual(self.bar.songs.items[0]["octave"], 0)
        self.click("delete")
        self.click("confirm")
        self.assertEqual(Songs(self.c.scale_db).items, [])

    def test_shortcuts_and_typing(self):
        for i in range(11):
            self.c.tonic = i
            self.save_as(str(i))
        self.shortcut(9)
        self.assertEqual(self.c.tonic, 8)
        self.click("list")
        self.click("next")
        self.click(10)
        self.assertEqual(self.c.tonic, 10)
        self.click("new")
        self.c.midi_out.reset_mock()
        self.frame(pg.event.Event(pg.KEYDOWN, key=pg.K_a, mod=0),
                   pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0),
                   pg.event.Event(pg.KEYUP, key=pg.K_a, mod=0))
        self.c.midi_out.send_raw.assert_not_called()
        self.assertFalse(self.c.done)

    def test_split_and_sustain(self):
        self.save_as("Solo")
        self.c.toggle_split()
        self.save_as("Duo")
        self.c.handle_pedal("linnstrument", [176, 64, 127])
        self.shortcut(1)
        self.assertFalse(self.c.pedals.held)
        self.c.split_out.send_raw.assert_any_call(176, 64, 0)
        self.c.split_out = None
        self.shortcut(2)
        self.assertFalse(self.c.split_state)
        self.assertIn("split", self.bar.notice)

    def test_invalid_file_and_names(self):
        self.save_as("Test")
        self.save_as(" test ")
        self.assertEqual(len(self.bar.songs.items), 1)
        Path("presets.json").write_text("bad")
        songs = Songs(self.c.scale_db)
        with self.assertRaises(ValueError):
            songs.save("New", capture(self.c))
        self.assertEqual(Path("presets.json").read_text(), "bad")

    def test_overlay_does_not_resize_or_play_board(self):
        for size in (128, 200):
            self.start(size)
            c = self.c
            self.assertEqual(c.menu_sz, 32)
            self.assertEqual(c.btn_sharps_flats.rect.right, c.btn_presets.rect.left)
            self.assertEqual(c.btn_presets.rect.right, c.btn_quit.rect.left)
            self.assertLessEqual(c.btn_quit.rect.right, c.screen_w)
            before = pg.image.tobytes(c.screen.screen, "RGB")
            self.click("list")
            self.assertEqual(self.bar.panel.rect.top, 32)
            self.assertTrue(c.screen.screen.get_rect().contains(self.bar.panel.rect))
            self.frame(*(pg.event.Event(t, button=1, pos=(22, 99))
                         for t in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)))
            self.assertFalse(self.bar.popup)
            self.assertEqual(before, pg.image.tobytes(c.screen.screen, "RGB"))
            c.midi_out.send_raw.assert_not_called()
            self.click("list")
            self.click("new")
            self.frame(pg.event.Event(pg.TEXTINPUT, text=f"Song {size}"))
            self.frame(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0))
            self.assertFalse(self.bar.popup)
            self.assertEqual(self.bar.songs.items[-1]["name"], f"Song {size}")
            self.assertIn(f"Song {size}", pg.display.get_caption()[0])

    def test_startup_follows_saved_song(self):
        self.c.set_tonic(5)
        self.c.set_scale(0, 5)
        self.c.toggle_split()
        self.save_as("F minor")
        self.click("startup")
        self.assertEqual(self.bar.buttons["startup"].text, "CLEAR STARTUP")
        self.click("back")
        self.click(0)
        self.c.octave = 0
        self.click("save")
        expected = capture(self.c)
        self.c.set_tonic(2)
        self.save_as("Other")
        self.click("up")
        self.start()
        self.assertEqual(self.bar.index, 1)
        self.assertEqual(capture(self.c), expected)
        self.c.midi_out.send_raw.assert_not_called()
        self.shortcut(1)
        self.shortcut(0)
        self.assertEqual(capture(self.c), expected)
        self.click("startup")
        self.assertEqual(capture(self.c), expected)
        self.start()
        self.assertIsNone(self.bar.index)
        self.assertEqual(capture(self.c), self.bar.default)

    def test_unsaved_changes_and_delete_startup(self):
        self.save_as("One")
        self.c.octave = 1
        self.click("startup")
        self.assertIsNone(self.bar.songs.startup)
        self.click("save")
        self.click("startup")
        self.click("delete")
        self.click("confirm")
        self.start()
        self.assertIsNone(self.bar.songs.startup)
        self.assertEqual(self.c.octave, -1)

    def test_compact_list_and_manage_other_song(self):
        self.click("list")
        size = self.bar.panel.rect.size
        self.assertEqual(size, (320, 230))
        for i in range(8):
            self.c.tonic = i
            self.save_as("Song " + str(i))
        current = capture(self.c)
        self.click("list")
        self.assertEqual(self.bar.panel.rect.size, size)
        self.assertEqual([k for k in self.bar.buttons if type(k) is int], list(range(3,8)))
        self.frame(pg.event.Event(pg.MOUSEWHEEL, y=1, x=0))
        pos = self.bar.buttons[6].rect.center
        self.frame(*(pg.event.Event(t, button=3, pos=pos)
                     for t in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP)))
        self.assertEqual(self.bar.popup, "manage")
        self.assertEqual(self.bar.panel.rect.size, size)
        self.assertFalse(self.bar.buttons["save"].is_enabled)
        self.click("startup")
        self.click("rename")
        self.bar.entry.set_text("Renamed")
        self.click("confirm")
        self.click("down")
        self.assertEqual(self.bar.index, 6)
        self.assertEqual(self.bar.songs.startup, 7)
        self.assertEqual(self.bar.songs.items[7]["name"], "Renamed")
        self.assertEqual(self.bar.songs.items[7]["tonic"], 6)
        self.assertEqual(capture(self.c), current)
        self.click("back")
        self.click(7)
        self.assertFalse(self.bar.popup)
        self.assertEqual(self.c.tonic, 6)

    def test_override(self):
        self.start(200, "startup_octave=0")
        self.assertEqual(self.c.octave, 0)
