"""Check the actual i3bar workspace protocol without requiring an X server."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

COMMAND = Path(__file__).resolve().parents[1] / "i3/.config/i3/workspace-icons"


def window(name, instance=None):
    return {"window": 123, "window_properties": {"class": name, "instance": instance,
                                                "title": "private tab title"}}


class WorkspaceTests(unittest.TestCase):
    def render(self, workspaces, nodes):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            msg = temp / "i3-msg"
            msg.write_text('#!/bin/sh\ncat "$3"\n')
            msg.chmod(0o755)
            (temp / "get_workspaces").write_text(json.dumps(workspaces))
            tree = {"nodes": [{"nodes": [{"nodes": nodes}]}]}
            (temp / "get_tree").write_text(json.dumps(tree))
            result = subprocess.check_output([COMMAND, "--once"], cwd=temp, text=True,
                                             env=dict(os.environ, PATH=directory + ":" + os.environ["PATH"]))
            self.assertNotIn("private tab title", result)
            return json.loads(result)

    def test_button_ids_and_outputs_survive_nested_and_floating_windows(self):
        workspaces = [
            dict(id=55, name="1", num=1, output="DP-1", urgent=False, focused=True),
            dict(id=66, name="2", num=2, output="DP-2", urgent=False, focused=False),
        ]
        nodes = [
            dict(type="workspace", id=66, nodes=[window("Unknown", "chatgpt")]),
            dict(type="workspace", id=55, nodes=[{"nodes": [window("URxvt"), window("Xfce4-terminal")]}],
                 floating_nodes=[{"nodes": [window("Google-chrome")]}]),
            dict(type="workspace", id=77, nodes=[window("Slack")]),
        ]
        buttons = self.render(workspaces, nodes)
        first, second = [button["name"] for button in buttons]
        self.assertEqual(buttons, [dict(ws, name=name) for ws, name in zip(workspaces, [first, second])])
        self.assertTrue(first.startswith("<b>1</b>"))
        self.assertEqual(first.count("\uf120"), 1)
        self.assertIn("\uee62", first)
        self.assertNotIn("foreground", first)
        self.assertIn("\uf19d", second)
        self.assertIn("foreground", second)

    def test_overflow_and_empty_or_custom_workspaces(self):
        workspaces = [dict(id=i, name=name, num=num, urgent=True, focused=False)
                      for i, (name, num) in enumerate([("1", 1), ("10:", 10), ("A&B <test>", -1)])]
        apps = [window(name) for name in ["Thunar", "Zoom", "Unknown", "Slack", "Spotify"]]
        buttons = self.render(workspaces, [dict(type="workspace", id=0, nodes=apps)])
        label = buttons[0]["name"]
        self.assertEqual(label.count("<span"), 3)
        self.assertIn(">U</span>", label)
        self.assertIn("+2", label)
        self.assertNotIn("foreground", label)
        self.assertIn("", buttons[1]["name"])
        self.assertEqual(buttons[2]["name"], "A&amp;B &lt;test&gt;")
