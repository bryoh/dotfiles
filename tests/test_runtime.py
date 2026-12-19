"""Offline smoke tests against a provisioned runtime, with a private tmux socket."""

import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

REPO = Path(__file__).resolve().parents[1]
RUNTIME = Path.home() / ".local/share/dotfiles/current"


@unittest.skipUnless((RUNTIME / ".verified").is_file(), "run ./stow-dotfiles to test installed tools")
class RuntimeTests(unittest.TestCase):
    def setUp(self):
        # Keep the tmux socket below the macOS Unix socket path limit.
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.current = self.home / ".local/share/dotfiles/current"
        self.current.parent.mkdir(parents=True)
        self.current.symlink_to(RUNTIME.resolve())
        self.env = {
            "HOME": str(self.home), "USER": os.environ.get("USER", "test"),
            "PATH": f"{self.current}/bin:{self.home}/.local/bin:{os.environ['PATH']}",
            "SHELL": "/bin/sh", "TERM": "xterm-256color", "LANG": "en_US.UTF-8",
            "TMUX_TMPDIR": str(self.home),
        }
        self.command(REPO / "stow-dotfiles", "--links-only", "--profile", "linux")

    def command(self, *args):
        result = subprocess.run(args, env=self.env, cwd=self.home, timeout=20,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_check_works_without_a_terminal(self):
        del self.env["TERM"]
        output = self.command(REPO / "stow-dotfiles", "--profile", "linux", "--check")
        self.assertIn("Verified locked tools and plugins.", output)

    def test_shell_and_editors(self):
        self.env["PATH"] = os.environ["PATH"]
        output = self.command(self.current / "bin/zsh", "-ic",
                              "whence -p tmux fzf nvim vim ranger lazygit delta; whence -w p10k")
        for tool in ("tmux", "fzf", "nvim", "vim", "ranger", "lazygit", "delta"):
            self.assertIn(str(self.current / "bin" / tool), output)
        self.assertIn("p10k: function", output)
        self.assertNotIn("can't change option", output)
        output = self.command(self.current / "bin/zsh", "-ic",
                              "alias testdot=whoami; dot keys --list testdot")
        self.assertEqual(output.strip(), "Zsh       testdot  alias")
        output = self.command(self.current / "bin/nvim", "--headless", "-i", "NONE",
                              '+lua vim.api.nvim_exec_autocmds("User", {pattern="VeryLazy"})',
                              "+doautocmd InsertEnter",
                              '+lua local p = require("lazy.core.config").plugins; '
                              'assert(p["blink.cmp"] and p["snacks.nvim"] and not p["nvim-cmp"]); '
                              'assert(vim.fn.maparg("<C-/>", "n") ~= ""); '
                              'for _, spec in pairs(p) do assert(vim.uv.fs_stat(spec.dir), spec.dir) end; '
                              'print("plugins loaded")', "+qa!")
        self.assertIn("plugins loaded", output)
        self.assertNotIn("Error", output)
        self.command(self.current / "bin/vim", "-Nu", self.home / ".vimrc", "-i", "NONE", "-n", "-es",
                     '+if exists(":G") != 2 | cquit | endif', "+qa!")

    def test_copilot_starts_with_its_own_node(self):
        # Neovim can start outside Zsh, or in a project with a different Node.
        self.env["PATH"] = "/usr/bin:/bin"
        output = self.command(
            self.current / "bin/nvim", "--headless", "-i", "NONE", "-n", "example.lua",
            '+lua vim.api.nvim_exec_autocmds("User", {pattern="VeryLazy"})',
            '+lua local c = require("copilot.client"); '
            'assert(vim.wait(10000, function() return c.initialized and c.buf_is_attached(0) end), '
            'c.startup_error or "Copilot failed to attach"); print(c.get().config.cmd[1])',
            "+qa!",
        )
        self.assertIn(str(self.current / "bin/copilot-node"), output)
        self.assertNotIn("Error", output)

    def test_vim_and_neovim_share_the_windows_clipboard(self):
        self.env["WSL_DISTRO_NAME"] = "Ubuntu"
        self.env["PATH"] = f"{self.home}:{self.env['PATH']}"
        for name, script in {
            "uname": "echo Linux",
            "powershell.exe": """case "$*" in
              *Get-Clipboard*) cat "$HOME/clipboard" ;;
              *Set-Clipboard*) cat > "$HOME/clipboard" ;;
              *) exit 1 ;;
            esac""",
        }.items():
            mock = self.home / name
            mock.write_text("#!/bin/sh\n" + script + "\n")
            mock.chmod(0o755)
        self.command("vim", "-Nu", self.home / ".vimrc", "-i", "NONE", "-n", "-es",
                     '+call setline(1, "copied from Vim")', r"+normal \Y", "+qa!")
        output = self.command("nvim", "--headless", "-i", "NONE", '+lua print(vim.fn.getreg("+"))', "+qa!")
        self.assertIn("copied from Vim", output)

    def test_tmux_plugins_and_shortcut_menu(self):
        self.command("tmux", "-f", "/dev/null", "new-session", "-ds", "smoke", "sleep 30")
        self.addCleanup(self.command, "tmux", "kill-server")
        self.command("tmux", "source-file", self.home / ".tmux.conf")
        self.assertEqual(self.command("tmux", "show", "-gv", "prefix").strip(), "]")
        status = self.command("tmux", "show", "-gv", "status-left")
        self.assertIn("client_key_table", status)
        self.assertIn("--which-key #{q:client_name}", status)
        self.assertEqual(self.command("tmux", "show", "-gv", "default-shell").strip(),
                         str(self.current / "bin/zsh"))
        for _ in range(80):
            if "flash.sh" in self.command("tmux", "list-keys", "-T", "copy-mode-vi"):
                break
            time.sleep(0.1)
        else:
            self.fail("Flash did not load")
        self.assertIn("tmux-fingers", self.command("tmux", "show", "-gqv", "@fingers-cli"))
        rows = self.command(self.home / ".config/tmux/keys")
        for shortcut in ("] u ", "] g ", "] [ s ", "] G ", "] ? "):
            self.assertIn(shortcut, rows)
