"""Offline smoke tests against a provisioned runtime, with a private tmux socket."""

import os
from pathlib import Path
import select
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
        output = self.command(self.current / "bin/zsh", "-ic",
                              "hash dot=/bin/false; dot plugin add tmux example/test-plugin --dry-run")
        self.assertIn("example/test-plugin", output)
        output = self.command(self.current / "bin/nvim", "--headless", "-i", "NONE",
                              '+lua vim.api.nvim_exec_autocmds("User", {pattern="VeryLazy"})',
                              "+doautocmd InsertEnter",
                              '+lua local p = require("lazy.core.config").plugins; '
                              'assert(p["blink.cmp"] and p["snacks.nvim"] and not p["nvim-cmp"]); '
                              'assert(package.loaded["noice"] and vim.fn.maparg("<leader>sna", "n") ~= ""); '
                              'for _, key in ipairs({"<C-f>", "<C-b>"}) do '
                              'assert(vim.fn.maparg(key, "n", false, true).expr == 1, key) end; '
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
            '''+lua
            local c = assert(package.loaded["copilot.client"], "Copilot did not load at startup")
            assert(not c.is_disabled(), "Copilot client is disabled at startup")
            local function check_buffer()
              assert(vim.wait(10000, function() return c.initialized and c.buf_is_attached(0) end),
                c.startup_error or "Copilot failed to attach to " .. vim.bo.filetype)
            end
            check_buffer()
            vim.cmd("edit example.md")
            check_buffer()
            vim.cmd("edit example.yaml")
            check_buffer()
            local settings = require("copilot.config").suggestion
            assert(not settings.enabled and not settings.auto_trigger)
            assert(vim.fn.exists("#copilot.suggestion#InsertEnter") == 0)
            vim.api.nvim_exec_autocmds("User", { pattern = "VeryLazy" })
            local function press(keys)
              vim.api.nvim_feedkeys(keys, "xt", false)
            end
            press(" aa")
            assert(vim.bo.filetype == "copilot-chat", "Copilot Chat did not open")
            require("CopilotChat").close()
            assert(not settings.enabled and not settings.auto_trigger)
            press([[\\ae]])
            assert(settings.enabled and settings.auto_trigger)
            assert(vim.fn.exists("#copilot.suggestion#InsertEnter") == 1)
            local suggestion = require("copilot.suggestion")
            local tab = require("blink.cmp.config").keymap["<Tab>"]
            assert(not tab[1]() and tab[2] == "fallback")
            local accepted = false
            suggestion.is_visible = function() return true end
            suggestion.accept = function() accepted = true end
            assert(tab[1]() and accepted, "Tab did not accept the Copilot suggestion")
            press([[\\ad]])
            assert(not settings.enabled and not settings.auto_trigger and not tab[1]())
            assert(vim.fn.exists("#copilot.suggestion#InsertEnter") == 0)
            vim.cmd("CopilotChat")
            assert(vim.bo.filetype == "copilot-chat")
            require("CopilotChat").close()
            print(c.get().config.cmd[1])''',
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

    def test_ranger_filter_and_tmux_directory_sync(self):
        start = self.home / "browse"
        selected = start / "target $(false) 'quotes';"
        selected.mkdir(parents=True)
        (start / "unrelated").mkdir()
        self.env["SHELL"] = str(self.current / "bin/zsh")
        shell = self.command("tmux", "-f", "/dev/null", "new-session", "-ds", "ranger",
                             "-x", "140", "-y", "48", "-c", start, "-P", "-F", "#{pane_id}").strip()
        self.addCleanup(self.command, "tmux", "kill-server")

        def wait_for(predicate, *args):
            for _ in range(100):
                value = self.command("tmux", *args).strip()
                if predicate(value):
                    return
                time.sleep(0.05)
            panes = self.command("tmux", "list-panes", "-F",
                                 "#{pane_id} #{pane_pid} #{@ranger-zsh} #{pane_current_command} #{@ranger-directory}")
            self.fail(f"Timed out waiting for {args}: {value!r}\n{panes}")

        wait_for(str.isdigit, "show-options", "-pqv", "-t", shell, "@ranger-zsh")
        # Allow the test to queue a sequence of keystrokes in one send-keys call.
        pane = self.command("tmux", "split-window", "-bv", "-l", "60%", "-c", start,
                            "-P", "-F", "#{pane_id}", "ranger", "--cmd", "set flushinput false").strip()
        screen = ("capture-pane", "-pt", pane)
        cwd = ("display-message", "-pt", shell, "#{pane_current_path}")
        wait_for(lambda s: "unrelated" in s, *screen)
        self.command("tmux", "send-keys", "-t", pane, "ftrgt")
        wait_for(lambda s: "target" in s and "unrelated" not in s, *screen)
        self.command("tmux", "send-keys", "-t", pane, "Enter", "l")
        wait_for(lambda s: s == str(selected), *cwd)
        self.command("tmux", "send-keys", "-t", pane, "xsh")
        wait_for(lambda s: s == str(start), "display-message", "-pt", pane, "#{pane_current_path}")
        self.assertEqual(self.command("tmux", *cwd).strip(), str(selected))
        self.command("tmux", "send-keys", "-t", pane, "xc")
        wait_for(lambda s: s == str(start), *cwd)

        # Don't replace, execute or change the context of a partially typed command.
        self.command("tmux", "send-keys", "-t", shell, "-l", 'pwd > "$HOME/pending"')
        wait_for(lambda s: "pending" in s, "capture-pane", "-pt", shell)
        self.command("tmux", "send-keys", "-t", pane, "xsl")
        wait_for(lambda s: s == str(selected) + "/", "show-options", "-pqv", "-t",
                 shell, "@ranger-directory")
        self.assertFalse((self.home / "pending").exists())
        self.command("tmux", "send-keys", "-t", shell, "Enter")
        wait_for(lambda s: s == str(start) and (self.home / "pending").exists(), *cwd)
        self.assertEqual((self.home / "pending").read_text().strip(), str(start))

        # A marked pane should take precedence over the previous one.
        other = self.command("tmux", "split-window", "-dh", "-t", shell, "-c", start,
                             "-P", "-F", "#{pane_id}").strip()
        wait_for(str.isdigit, "show-options", "-pqv", "-t", other, "@ranger-zsh")
        self.command("tmux", "select-pane", "-m", "-t", other)
        self.command("tmux", "send-keys", "-t", pane, "xc")
        wait_for(lambda s: s == str(selected), "display-message", "-pt", other, "#{pane_current_path}")
        self.assertEqual(self.command("tmux", *cwd).strip(), str(start))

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

        # Exercise the actual fzf selection in an attached, isolated client.
        # Flash is a copy-mode binding and isn't the first row before filtering.
        self.command("tmux", "set", "-g", "assume-paste-time", "0")
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)

        def wait_for(marker):
            screen = b""
            deadline = time.monotonic() + 5
            while marker not in screen:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([master], [], [], remaining)[0]:
                    self.fail(f"tmux did not display {marker!r}: {screen[-300:]!r}")
                screen += os.read(master, 65536)

        with subprocess.Popen(["tmux", "attach", "-t", "smoke"], cwd=self.home, env=self.env,
                              stdin=slave, stdout=slave, stderr=slave) as client:
            try:
                wait_for(b"smoke")
                os.write(master, b"]")
                wait_for(b"Space groups")
                os.write(master, b"?")
                wait_for(b"Reminder")
                os.write(master, b"flash\r")
                wait_for(b"flash>")
                os.write(master, b"\x1b")
            finally:
                client.terminate()
