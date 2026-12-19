"""Exercise the prefix popup without requiring a terminal or a running tmux."""

from pathlib import Path
import re
import runpy
import unittest


TMUX = Path(__file__).resolve().parents[1] / "tmux/.config/tmux"
GUIDE = runpy.run_path(str(TMUX / "which_key.py"))
KEYS = runpy.run_path(str(TMUX / "keys"))


class TmuxWhichKeyTests(unittest.TestCase):
    def render(self, width, height, active):
        rows = GUIDE["lines"](width, height, active, KEYS["key_name"])
        return [re.sub(r"\x1b\[[0-9;]*m", "", row) for row in rows]

    def test_layout_and_local_prefix(self):
        active = {key: "action" for _, group in GUIDE["SECTIONS"]
                  for sequence, _ in group for key in sequence}
        active.update({"C-a": "send-prefix", "Space": "display-menu -T tmux", "?": "search"})
        for width, height in [(54, 10), (54, 18), (64, 18), (108, 10), (124, 10)]:
            with self.subTest(size=(width, height)):
                rows = self.render(width, height, active)
                self.assertEqual(len(rows), height)
                self.assertLessEqual(max(map(len, rows)), width)
                for title, _ in GUIDE["SECTIONS"]:
                    self.assertIn(title, "\n".join(rows))
                self.assertIn("Space Groups  ? Search  Ctrl+A Literal  Esc Cancel", rows[-1])

    def test_only_active_shortcuts_are_suggested(self):
        rows = self.render(124, 10, {"u": "open", "Space": "next-layout", "]": "send-prefix"})
        self.assertIn("Open link", "\n".join(rows))
        self.assertNotIn("Copy match", "\n".join(rows))
        self.assertEqual(rows[-1].strip(), "] Literal  Esc Cancel")

    def test_forwarding_control_keys_and_command_separator(self):
        for key, expected in [("\x1b", "Escape"), ("\x7f", "BSpace"), ("\x03", "C-c"),
                              (";", r"\;"), ("]", "]"), ("G", "G"), (" ", " ")]:
            with self.subTest(key=key):
                self.assertEqual(GUIDE["key_for_tmux"](key), expected)
