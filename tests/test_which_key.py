"""Check the popup against the i3 menu definitions without starting GTK."""

from pathlib import Path
import runpy
import unittest


HELPER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "i3/.config/i3/which-key"))
SOURCE = HELPER["MODES"].read_text()


class WhichKeyTests(unittest.TestCase):
    def setUp(self):
        self.pages = HELPER["menus"](SOURCE)

    def page(self, title):
        return next(page for page in self.pages.values() if page[0] == title)

    def test_every_menu_key_is_shown_with_a_short_description(self):
        self.assertEqual(len(self.pages), sum(line.startswith('mode "') for line in SOURCE.splitlines()))
        for name, (_, _, items, controls) in self.pages.items():
            with self.subTest(menu=name):
                self.assertTrue(items)
                for _, _, label in items:
                    self.assertLess(len(label), 24)
                    self.assertNotIn("mode ", label)
                self.assertIn("Esc", [key for keys, _ in controls for key in keys])
        total = sum(len(row[0]) for _, _, items, controls in self.pages.values()
                    for row in items + controls)
        self.assertEqual(total, sum(line.startswith("    bindsym ") for line in SOURCE.splitlines()))

    def test_aliases_and_release_bindings(self):
        self.assertIn((["F1", "?"], "Guide"), self.page("Shortcuts")[3])
        self.assertIn((["H", "←"], "", "Narrower"), self.page("Resize")[2])
        self.assertIn((["P"], "", "Snip region"), self.page("Clipboard")[2])
        self.assertIn((["Shift+S"], "", "Shut down"), self.page("Session")[2])
        self.assertIn((["Shift+0"], "", "Clear · all"), self.page("Inner gaps")[2])

    def test_only_bound_keys_are_listed(self):
        source = SOURCE.replace('bindsym b mode "default", $launch_browser', "")
        page = next(page for page in HELPER["menus"](source).values() if page[0] == "Applications")
        self.assertNotIn("Browser", [item[2] for item in page[2]])

    def test_position_accounts_for_bar_and_negative_outer_gaps(self):
        position = HELPER["position"]
        rect = dict(x=0, y=0, width=1920, height=1164)
        self.assertEqual(position(rect, 620, 201), (650, 947))
        rect = dict(x=2**32 - 2, y=2**32 - 2, width=1924, height=1168)
        self.assertEqual(position(rect, 620, 201), (650, 949))
