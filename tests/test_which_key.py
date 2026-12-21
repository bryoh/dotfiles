"""Check the popup against the i3 menu definitions without starting GTK."""

from pathlib import Path
import runpy
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET


HELPER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "i3/.config/i3/which-key"))
SOURCE = HELPER["MODES"].read_text()
FONTS = runpy.run_path(str(HELPER["MODES"].with_name("font_picker.py")))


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

    def test_font_mode_controls(self):
        self.assertIn((["F"], HELPER["ICONS"]["$font_menu"], "Fonts"), self.page("Shortcuts")[2])
        _, _, items, controls = self.page("Fonts")
        self.assertEqual(items[:3], [(["D"], "", "Desktop"), (["T"], "", "Terminal"), (["S"], "", "System")])
        self.assertIn((["K", "←"], "", "Previous"), items)
        self.assertIn((["J", "→", "Tab"], "", "Next"), items)
        self.assertIn((["0"], "", "Default"), items)
        self.assertIn((["Enter"], "Apply"), controls)
        self.assertIn((["Esc"], "Cancel"), controls)

    def test_independent_font_previews(self):
        with tempfile.TemporaryDirectory() as folder:
            local = Path(folder) / "dotfiles"
            families = ["Noto Sans", "Cantarell", "SFNS Display", "Noto Sans", 'Bad";', "Bad\nexec"]
            picker = FONTS["FontPicker"](families, ["Adwaita Mono"], local)
            fonts = picker.desktop
            self.assertEqual(fonts.choices, ["SFNS Display", "Cantarell", "Noto Sans"])
            fonts.cycle(-1)
            self.assertEqual(fonts.preview, "Noto Sans")
            self.assertEqual(fonts.current, "SFNS Display")
            fonts.cycle(1)
            self.assertEqual(fonts.preview, "SFNS Display")
            fonts.cycle(-1)
            picker.select(picker.terminal)
            self.assertEqual(picker.active.choices, ["MesloLGS Nerd Font Mono", "Adwaita Mono"])
            picker.active.cycle(1)
            self.assertEqual(picker.active.preview, "Adwaita Mono")
            picker.select(picker.system)
            self.assertEqual(picker.active.choices, fonts.choices)
            picker.active.cycle(1)
            self.assertEqual(picker.system.preview, "Cantarell")
            picker.select(picker.desktop)
            self.assertEqual(picker.active.preview, "SFNS Display")
            self.assertFalse(local.exists())

    @patch("subprocess.check_output", return_value="URxvt.font:\txft:Old:size=11.5\n")
    @patch("subprocess.run")
    def test_font_apply_preserves_sizes_and_other_category(self, run, query):
        with tempfile.TemporaryDirectory() as folder:
            local = Path(folder)
            args = (["Noto Sans"], ["Adwaita Mono"], local)
            picker = FONTS["FontPicker"](*args)
            picker.active.cycle(1)
            picker.apply()
            self.assertEqual(picker.i3.read_text(), "set $ui_font Noto Sans\n")
            self.assertIn('font: "Noto Sans 10"', (local / "rofi-font.rasi").read_text())
            self.assertFalse(picker.urxvt.exists())
            run.assert_called_with(["i3-msg", "-q", "reload"], check=True)
            run.reset_mock()
            run.return_value.stdout = "Custom Mono 13\n"
            picker.select(picker.terminal)
            picker.active.cycle(1)
            picker.apply()
            commands = [call.args[0] for call in run.call_args_list]
            self.assertFalse(any(cmd[0] == "i3-msg" for cmd in commands))
            self.assertTrue(any(cmd[-1] == "Adwaita Mono 13" for cmd in commands))
            self.assertIn(["xrdb", "-merge", picker.urxvt], commands)
            self.assertIn("xft:Adwaita Mono:size=11.5,xft:MesloLGS Nerd Font Mono:size=11.5",
                          picker.urxvt.read_text())
            config = ET.parse(local / "fonts.conf")
            self.assertEqual(config.findtext(".//alias[family='i3 Desktop']/prefer/family"), "Noto Sans")
            self.assertEqual(config.findtext(".//alias[family='sans-serif']/prefer/family"), "SFNS Display")
            self.assertEqual(config.findtext(".//alias[family='monospace']/prefer/family"), "Adwaita Mono")
            restored = FONTS["FontPicker"](*args)
            self.assertEqual(restored.desktop.current, "Noto Sans")
            self.assertEqual(restored.system.current, "SFNS Display")
            self.assertEqual(restored.terminal.current, "Adwaita Mono")
            run.reset_mock()
            restored.restore()
            run.assert_called_once_with(["xrdb", "-merge", restored.urxvt], check=True)
            fallback = FONTS["FontPicker"]([], [], local)
            self.assertEqual(fallback.desktop.current, "SFNS Display")
            self.assertEqual(fallback.terminal.current, "MesloLGS Nerd Font Mono")

    @patch("shutil.which", return_value="/usr/bin/gsettings")
    @patch("subprocess.run")
    def test_system_font_migrates_and_updates_only_application_defaults(self, run, which):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder)
            local = config / "dotfiles"
            local.mkdir()
            i3 = local / "i3-font.conf"
            i3.write_text("set $ui_font Noto Sans\n")
            qt = config / "qt5ct/qt5ct.conf"
            qt.parent.mkdir()
            original = b"[Fonts]\r\nfixed=Mono\r\ngeneral=@Variant(old)\r\n[Other]\r\ngeneral=keep\r\n"
            qt.write_bytes(original)
            args = (["Noto Sans", "Cantarell"], [], local)
            picker = FONTS["FontPicker"](*args)
            picker.restore()
            run.assert_not_called()
            self.assertEqual(picker.system.current, "Noto Sans")
            self.assertEqual(qt.read_bytes(), original)
            picker.select(picker.system)
            picker.active.cycle(-1)
            def result(cmd, **kwargs):
                previous = "'Document 11.5'\n" if cmd[0] == "gsettings" else "Old Font 10\n"
                return CompletedProcess(cmd, 0, stdout=previous)
            run.side_effect = result
            picker.apply()
            commands = [call.args[0] for call in run.call_args_list]
            self.assertEqual({cmd[0] for cmd in commands}, {"xfconf-query", "gsettings"})
            self.assertTrue(any("/Gtk/FontName" in cmd and cmd[-1] == "Cantarell 10" for cmd in commands))
            self.assertEqual([cmd[3:] for cmd in commands if cmd[:2] == ["gsettings", "set"]],
                             [["font-name", "Cantarell 11.5"], ["document-font-name", "Cantarell 11.5"]])
            self.assertEqual(qt.read_bytes(), original.replace(b"@Variant(old)", b'"Cantarell,10,-1,5,50,0,0,0,0,0"'))
            self.assertEqual(i3.read_text(), "set $ui_font Noto Sans\n")
            self.assertFalse(picker.urxvt.exists())
            self.assertFalse((local / "rofi-font.rasi").exists())
            saved = FONTS["FontPicker"](*args)
            self.assertEqual(saved.system.current, "Cantarell")
            self.assertEqual(saved.desktop.current, "Noto Sans")
            saved.desktop.cycle(1)
            saved.apply()
            aliases = ET.parse(local / "fonts.conf")
            for name in ("sans-serif", "system-ui", "ui-sans-serif"):
                self.assertEqual(aliases.findtext(f".//alias[family='{name}']/prefer/family"), "Cantarell")

    @patch("shutil.which", return_value=None)
    @patch("subprocess.run")
    def test_system_font_reset_without_gsettings_or_qt(self, run, which):
        with tempfile.TemporaryDirectory() as folder:
            local = Path(folder) / "dotfiles"
            local.mkdir()
            (local / "system-font").write_text("Noto Sans\n")
            picker = FONTS["FontPicker"](["Noto Sans"], [], local)
            picker.select(picker.system)
            picker.active.preview = picker.system.default
            run.return_value.stdout = "Noto Sans 12\n"
            picker.apply()
            self.assertEqual(picker.system_file.read_text(), "SFNS Display\n")
            self.assertEqual(run.call_args.args[0][-1], "SFNS Display 12")
            self.assertFalse((local.parent / "qt5ct").exists())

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
