"""Exercise the public installer in throwaway home directories. No downloads."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "test home"
        self.home.mkdir()
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "WSL_DISTRO_NAME": "Ubuntu"}

    def install(self, *args, success=True, tool="stow-dotfiles", links_only=True):
        command = [REPO / tool, *args]
        if links_only:
            command.append("--links-only")
        result = subprocess.run(command, env=self.env, cwd=self.home, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout if success else result.stderr

    def test_profiles_share_every_tool_and_only_manjaro_links_the_desktop(self):
        for profile in ("linux", "macos", "wsl", "manjaro"):
            with self.subTest(profile=profile):
                self.env["HOME"] = str(home := self.home / profile)
                home.mkdir()
                self.install("--profile", profile)
                self.install("--profile", profile)
                self.install("--profile", profile, "--check")
                for group in json.loads((REPO / "profiles/common.json").read_text()):
                    for name in group["files"]:
                        link = home / group.get("target", ".") / name
                        self.assertEqual(link.resolve(strict=True), REPO / group["package"] / name)
                for name in (".config/i3", ".xprofile", ".Xresources", ".local/share/backgrounds"):
                    self.assertEqual((home / name).exists(), profile == "manjaro", name)

    def test_preview_and_check_do_not_write_and_missing_runtime_fails_check(self):
        self.assertIn("wsl", self.install("--dry-run", links_only=False))
        self.install("--check", links_only=False, success=False)
        self.assertEqual(list(self.home.iterdir()), [])
        self.install()
        self.assertIn("locked runtime", self.install("--check", links_only=False, success=False))
        self.assertFalse((self.home / ".local/share/dotfiles").exists())

    def test_wsl_legacy_stow_directories_and_selected_prompt(self):
        (self.home / ".config").mkdir()
        subprocess.run(["stow", "-d", REPO, "-t", self.home, "zsh", "tmux", "nvim", "urxvt"],
                       env=self.env, check=True, cwd=self.home)
        (self.home / ".config/ranger").symlink_to(REPO / "i3/.config/ranger")
        prompt = self.home / ".p10k.zsh"
        prompt.unlink()
        prompt.symlink_to(REPO / "zsh/p10k_profiles/lean.p10k.zsh")
        original = {p: os.readlink(p) for p in self.home.rglob("*") if p.is_symlink()}
        self.install()
        self.install("--check")
        self.assertEqual({p: os.readlink(p) for p in original}, original)
        self.assertTrue((self.home / ".config/nvim").is_symlink())
        self.assertTrue((self.home / ".config/ranger").is_symlink())

    def test_mac_auto_detection_and_old_individual_neovim_links(self):
        del self.env["WSL_DISTRO_NAME"]
        config = self.home / ".config/nvim"
        source = REPO / "nvim/.config/nvim"
        (config / "lua/plugins").mkdir(parents=True)
        (config / "init.lua").symlink_to(source / "init.lua")
        plugin = config / "lua/plugins/copilot-cmp.lua"
        plugin.symlink_to(source / "lua/plugins/copilot-cmp.lua")
        other = plugin.with_name("custom.lua")
        other.symlink_to(self.home / "other-checkout/custom.lua")
        (config / "lazy-lock.json").write_text("old lock")
        result = subprocess.run(
            [sys.executable, "-c", "import sys, runpy; sys.platform = 'darwin'; "
             "runpy.run_path(sys.argv.pop(1), run_name='__main__')", REPO / "stow-dotfiles", "--links-only"],
            env=self.env, cwd=self.home, capture_output=True, text=True, check=True,
        )
        self.assertIn("macos", result.stdout)
        self.assertFalse(plugin.is_symlink())
        self.assertEqual(os.readlink(other), str(self.home / "other-checkout/custom.lua"))
        self.assertEqual((config / "lazy-lock.json").read_text(), "old lock")
        self.install("--profile", "macos", "--check")

    def test_foreign_copilot_link_blocks_install(self):
        link = self.home / ".config/nvim/lua/plugins/copilot.lua"
        link.parent.mkdir(parents=True)
        target = self.home / "other-checkout/copilot.lua"
        link.symlink_to(target)
        self.assertIn("copilot.lua", self.install("--profile", "macos", success=False))
        self.assertEqual(os.readlink(link), str(target))
        self.assertFalse((self.home / ".zshrc").exists())

    def test_independent_mac_neovim_config_blocks_changes(self):
        config = self.home / ".config/nvim"
        config.mkdir(parents=True)
        (config / "init.lua").write_text("-- local")
        self.assertIn("init.lua", self.install("--profile", "macos", links_only=False, success=False))
        self.assertEqual((config / "init.lua").read_text(), "-- local")
        self.assertFalse((self.home / ".local").exists())

    def test_desktop_upgrade_migrates_only_managed_links(self):
        (self.home / ".xprofile").symlink_to(REPO / "manjaro/.xprofile")
        git = self.home / ".config/git-browse/browser.yml"
        git.parent.mkdir(parents=True)
        git.symlink_to(REPO / "manjaro/.config/git-browse/browser.yml")
        self.assertIn("relink", self.install("--dry-run", tool="stow-manjaro"))
        self.install(tool="stow-manjaro")
        self.install("--profile", "manjaro", "--check")
        self.assertEqual(git.resolve(), REPO / "common/.config/git-browse/browser.yml")

    def test_conflicts_stop_the_entire_install(self):
        tmux = self.home / ".tmux.conf"
        tmux.write_text("keep me")
        shell = self.home / ".zshrc"
        shell.symlink_to(self.home / "other-checkout")
        errors = self.install(success=False, links_only=False)
        self.assertIn(".tmux.conf", errors)
        self.assertIn(".zshrc", errors)
        self.assertEqual(tmux.read_text(), "keep me")
        self.assertEqual(os.readlink(shell), str(self.home / "other-checkout"))
        self.assertFalse((self.home / ".config").exists())

    def test_foreign_config_directory_is_never_written_through(self):
        outside = self.home.parent / "outside"
        outside.mkdir()
        (self.home / ".config").symlink_to(outside)
        self.install(success=False)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse((self.home / ".zshrc").exists())

    def test_failed_download_leaves_previous_runtime_and_links_untouched(self):
        root = self.home / ".local/share/dotfiles"
        (root / "old").mkdir(parents=True)
        (root / "current").symlink_to("old")
        curl = self.home / "curl"
        curl.write_text("#!/bin/sh\nwhile [ \"$1\" != -o ]; do shift; done\necho corrupt > \"$2\"\n")
        curl.chmod(0o755)
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        self.assertIn("Checksum mismatch", self.install(links_only=False, success=False))
        self.assertEqual((root / "current").resolve(), root / "old")
        self.assertFalse((self.home / ".zshrc").exists())

    def test_host_actions_pass_urls_as_one_argument(self):
        self.install()
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        url = "https://example.test/?a=one&b=$(false)"
        for platform, wsl, opener, clipboard in [
            ("Darwin", False, "open", "pbcopy"),
            ("Linux", True, "wslview", "powershell.exe"),
            ("Linux", False, "xdg-open", "xclip"),
        ]:
            with self.subTest(platform=platform, wsl=wsl):
                self.env["WSL_DISTRO_NAME"] = "Ubuntu" if wsl else ""
                for name in ("uname", opener, clipboard, "grep"):
                    file = self.home / name
                    cmd = {"uname": "echo " + platform, "grep": "exit 1"}.get(
                        name, 'echo "${0##*/} $# $1"')
                    file.write_text("#!/bin/sh\n" + cmd + "\n")
                    file.chmod(0o755)
                cmds = self.home / ".local/bin"
                opened = subprocess.check_output([cmds / "dot-open-url"], env=self.env, input=url, text=True)
                self.assertEqual(opened.strip(), f"{opener} 1 {url}")
                copied = subprocess.check_output([cmds / "dot-clipboard", "copy"], env=self.env, input="x", text=True)
                self.assertEqual(copied.split()[0], clipboard)

    def test_tmux_plugins_and_release_coverage(self):
        pins = json.loads((REPO / "tools/plugins.lock.json").read_text())
        tmux = (REPO / "tmux/.tmux.conf").read_text()
        loaded = {line.split("'")[1] for line in tmux.splitlines() if line.startswith("set -g @plugin '")}
        self.assertEqual(loaded, set(pins["tmux"]))
        for group in pins.values():
            for pin in group.values():
                self.assertRegex(pin["commit"], r"^[a-f0-9]{40}$")
                self.assertRegex(pin["sha256"], r"^[a-f0-9]{64}$")
        tools = json.loads((REPO / "tools/versions.json").read_text())
        for name, tool in tools.items():
            for asset in tool["assets"].values():
                self.assertRegex(asset["sha256"], r"^[a-f0-9]{64}$")
            if name != "tmux-fingers" and "source" not in tool["assets"]:
                self.assertEqual(set(tool["assets"]), {"darwin-arm64", "darwin-x86_64",
                                                       "linux-aarch64", "linux-x86_64"})


if __name__ == "__main__":
    unittest.main()
