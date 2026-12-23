"""Run with python -m unittest discover -s tests (no MIDI devices needed)."""
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
import unittest

from src.core import Core
from src.settings import Settings


class Port:
    def __init__(self):
        self.events = []

    def send_raw(self, *message):
        self.events.append(message)


class PedalTests(unittest.TestCase):
    def setUp(self):
        self.core = c = Core.__new__(Core)
        c.options = Settings(foot_in="controller")
        c.split_state = True
        c.midi_out, c.split_out = Port(), Port()
        self.config = dict(independent_sustain="true", left_pedal="foot:2:64",
                           right_pedal="foot:3:64")
        c.configure_pedals(self.config)

    def check(self, left, right, status=0xB0):
        for port, values in ((self.core.midi_out, left), (self.core.split_out, right)):
            self.assertEqual(port.events, [(status, 64, v) for v in values])
            port.events.clear()

    def test_all_switch_transitions(self):
        c = self.core
        # Check every two-pedal state in each mode against every next action.
        for split, left, right in product((False, True), repeat=3):
            for action in ("left", "right", "split"):
                with self.subTest(split=split, left=left, right=right, action=action):
                    self.setUp()
                    c = self.core
                    c.split_state = split
                    c.cb_foot([0xB1, 64, 64 if left else 63], 0)
                    c.cb_foot([0xB2, 64, 127 if right else 0], 0)
                    main = left or (right and not split)
                    secondary = right and split
                    self.check([127] if main else [], [127] if secondary else [])
                    if action == "split":
                        c.toggle_split()
                    elif action == "left":
                        c.cb_foot([0xB1, 64, 0 if left else 127], 0)
                    else:
                        c.cb_foot([0xB2, 64, 0 if right else 127], 0)
                    new_left = left ^ (action == "left")
                    new_right = right ^ (action == "right")
                    new_split = split ^ (action == "split")
                    def change(old, new):
                        return [] if old == new else [127 if new else 0]
                    self.check(change(main, new_left or (new_right and not new_split)),
                               change(secondary, new_right and new_split))

    def test_instrument_and_monitor_before_channel_rewrite(self):
        c = self.core
        c.options.one_channel = 5
        c.configure_pedals(dict(self.config, left_pedal="linnstrument:9:67",
                                 right_pedal="linnstrument:9:64", pedal_monitor="true"))
        with redirect_stdout(StringIO()) as log:
            for cc in (67, 64, 64):
                c.cb_midi_in([0xB8, cc, 127], 0)
            c.cb_midi_in([0xB0, 64, 0], 0)
            c.cb_foot([0xB8, 64, 0], 0)
            self.check([127], [127], 0xB4)
            c.toggle_mpe()
            for cc in (64, 67):
                c.cb_midi_in([0xB8, cc, 0], 0)
        self.assertIn("linnstrument:9:67 value=127", log.getvalue())
        self.assertIn("foot:9:64 value=0", log.getvalue())
        for port in (c.midi_out, c.split_out):
            self.assertEqual(port.events, [(0xB4, 64, 0), (0xB0, 64, 127), (0xB0, 64, 0)])

    def test_shared_output_and_repeated_toggles(self):
        c = self.core
        c.split_state = False
        for status in (0xB1, 0xB2):
            c.cb_foot([status, 64, 127], 0)
        c.cb_foot([0xB1, 64, 0], 0)
        self.check([127], [])
        for _ in range(4):
            c.toggle_split()
        c.cb_foot([0xB2, 64, 0], 0)
        self.check([0, 127, 0, 127, 0], [127, 0, 127, 0])

    def test_disabled_legacy_controls(self):
        c = self.core
        c.configure_pedals(None)
        for mode in ("left", "right", "both"):
            c.options.sustain_split = mode
            for v in (98, 0):
                c.cb_midi_in([0xB2, 64, v], 0)
            self.check([] if mode == "right" else [98, 0],
                       [] if mode == "left" else [98, 0], 0xB2)
        c.cb_foot([0xB1, 64, 127], 0)
        c.cb_foot([0xB1, 27, 80], 0)
        c.cb_foot([0xB1, 7, 127], 0)
        self.assertEqual(c.midi_out.events, [(0xB1, 27, 80)])
        self.assertEqual(c.split_out.events, [(0xB1, 67, 80)])
        self.assertEqual(c.velocity_curve_, c.options.velocity_curve_low)

    def test_assigned_expression_controls_and_shutdown(self):
        c = self.core
        c.configure_pedals(dict(self.config, left_pedal="foot:1:27", right_pedal="foot:1:7"))
        for cc in (27, 7):
            c.cb_foot([0xB0, cc, 127], 0)
        c.pedals.reset(c, closing=True)
        c.cb_foot([0xB0, 7, 127], 0)
        self.check([127, 0], [127, 0])

    def test_invalid_assignments(self):
        for value in ("foot:3:64", "foot:0:1", "foot:17:1", "foot:1:128", "", "bad:1:1"):
            with self.assertRaises(ValueError):
                self.core.configure_pedals(dict(self.config, left_pedal=value))
