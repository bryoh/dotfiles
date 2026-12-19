"""Exercise the Manjaro wallpaper cache without changing the real desktop."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


WAL_SET = Path(__file__).resolve().parents[1] / "manjaro/.local/bin/wal-set"


@unittest.skipUnless(sys.platform == "linux" and shutil.which("flock") and shutil.which("jq"),
                     "Manjaro wallpaper tools require Linux, flock and jq")
class WallpaperTests(unittest.TestCase):
    def test_only_tiled_terminals_on_the_active_workspace_use_the_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            images = home / ".local/share/backgrounds"
            images.mkdir(parents=True)
            for size in ("1920x1200", "1680x1050"):
                (images / f"i3-{size}.png").write_text(size)
            commands = {
                "xrandr": 'echo "$MODE 60.00*"',
                "i3": "exit 1",
                "pgrep": 'test "$PICOM" = on',
                "i3-msg": 'cat "$HOME/tree"',
                "magick": 'cat "$HOME/i3-wallpaper/source" > "$4"\necho blur >> "$HOME/log"',
                "feh": 'echo "$3" >> "$HOME/log"',
            }
            for name, body in commands.items():
                program = home / name
                program.write_text("#!/bin/sh\n" + body + "\n")
                program.chmod(0o755)
            env = dict(os.environ, HOME=directory, XDG_RUNTIME_DIR=directory, PICOM="on",
                       MODE="1920x1200", PATH=directory + ":" + os.environ["PATH"])
            active = home / "i3-wallpaper/active"
            terminal = {"window_properties": {"class": "URxvt"}}
            workspace = dict(type="workspace", nodes=[terminal], focused=False)
            other = dict(type="workspace", nodes=[], focused=True)

            def update(option="--refresh"):
                (home / "tree").write_text(json.dumps({"nodes": [workspace, other]}))
                subprocess.run([WAL_SET, option], env=env, check=True)
                return os.readlink(active)

            self.assertEqual(update("--restore"), "source")
            self.assertEqual(update(), "source")
            terminal["focused"] = True
            other["focused"] = False
            self.assertEqual(update(), "blur.png")
            self.assertEqual(update("--clear"), "source")
            self.assertEqual(update(), "blur.png")
            self.assertEqual((home / "log").read_text().splitlines().count("blur"), 1)
            env["MODE"] = "1680x1050"
            self.assertEqual(update("--restore"), "source")
            self.assertEqual(update(), "blur.png")
            self.assertEqual(active.read_text(), env["MODE"])
            workspace["floating_nodes"] = workspace["nodes"]
            workspace["nodes"] = []
            self.assertEqual(update(), "source")
            workspace["nodes"] = [{"window_properties": {"class": "Xfce4-terminal"}}]
            self.assertEqual(update(), "blur.png")
            env["PICOM"] = "off"
            self.assertEqual(update(), "source")
