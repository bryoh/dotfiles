"""Exercise the dot commands with local repositories and private home directories."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class DotTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / ".local/share/dotfiles"
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], WSL_DISTRO_NAME="test",
                        XDG_CACHE_HOME=str(self.home / ".cache"), TERM="xterm-256color",
                        GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                        GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_EMAIL="test@example.org")
        self.repo = REPO

    def command(self, *args, cwd=None, success=True):
        result = subprocess.run(args, cwd=cwd or self.home, env=self.env, text=True,
                                capture_output=True, timeout=30)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, success, output)
        return output

    def dot(self, *args, success=True):
        return self.command(self.repo / "dot", *args, success=success)

    def copy_cli(self, destination):
        for directory in ("tools", "development"):
            shutil.copytree(REPO / directory, destination / directory,
                            ignore=shutil.ignore_patterns(".pixi", "__pycache__"))
        shutil.copy(REPO / "dot", destination)


class CommandTests(DotTestCase):
    def release(self, char, root=None, name=""):
        folder = (root or self.root) / (name + char * 12 + "-12345678")
        folder.mkdir(parents=True)
        (folder / ".verified").write_text(char * 64 + "\n" + hashlib.sha256(b"").hexdigest() + "\n")
        return folder

    def test_search_and_edit_are_non_executing_by_default(self):
        self.env["DOT_ALIASES"] = "my-workstation\nanother"
        rows = self.dot("keys", "--list")
        self.assertIn("my-workstation  alias", rows)
        self.assertIn("Search and replace sidebar", rows)
        self.assertIn("Scroll the diff", rows)
        self.assertIn("tmux", rows)
        self.assertNotIn("i3       ", rows)
        self.assertIn("zsh/.zshrc", self.dot("edit", "--list", "zshrc"))
        self.env["EDITOR"] = "echo EDIT"
        self.assertIn("EDIT " + str(REPO / "zsh/.zshrc"), self.dot("edit", "zsh/.zshrc"))
        self.assertNotIn("EDIT", self.dot("edit", "../outside"))

    def test_preview_and_uninstalled_diagnostics(self):
        self.assertIn("pyright", self.dot("install", "--dry-run", "python", "go"))
        self.assertIn("Unknown profile", self.dot("install", "invalid", success=False))
        self.assertIn("locked runtime", self.dot("doctor", success=False))
        self.assertFalse(self.root.exists())

    def test_profile_selection_is_additive_and_missing_commands_are_reported(self):
        prefix = self.root / "development/first"
        prefix.mkdir(parents=True)
        (prefix / "profiles.json").write_text('["lua"]')
        (prefix.parent / "current").symlink_to(prefix)
        preview = self.dot("install", "go", "--dry-run")
        self.assertIn("stylua", preview)
        self.assertIn("gopls", preview)
        self.assertNotIn("pyright", preview)
        self.assertIn("lua is missing stylua", self.dot("doctor", success=False))
        self.assertEqual((prefix / "profiles.json").read_text(), '["lua"]')

    def test_clean_keeps_current_previous_checkpoint_and_shared_packages(self):
        old, current, prev, saved = [self.release(c) for c in "abcd"]
        (self.root / "current").symlink_to(current)
        (self.root / "previous").symlink_to(prev)
        (self.root / "last-update.json").write_text(json.dumps({"runtime": str(saved)}))
        packages = self.root / "packages"
        used = self.release("e", packages, "zsh-")
        unused = self.release("f", packages, "vim-")
        (prev / "packages").mkdir()
        (prev / "packages/zsh").symlink_to(used)
        unknown = self.root / "abcde1234567-12345678"
        unknown.mkdir()
        outside = self.root / "123456789abc-87654321"
        outside.symlink_to(self.home)
        cache = self.home / ".cache/dotfiles"
        cache.mkdir(parents=True)
        obsolete = cache / hashlib.sha256(b"test").hexdigest()
        obsolete.write_bytes(b"test")
        foreign = cache / ("f" * 64)
        foreign.write_text("unrelated")
        self.assertIn(str(old), self.dot("clean", "--cache"))
        self.assertTrue(all(p.exists() for p in (old, unused, obsolete)))
        self.dot("clean", "--apply", "--cache")
        self.assertFalse(any(p.exists() for p in (old, unused, obsolete)))
        self.assertTrue(all(p.exists() for p in (current, prev, saved, used, unknown, outside, foreign)))

    def test_runtime_rollback_rejects_changed_files(self):
        current, previous = self.release("1"), self.release("2")
        (self.root / "current").symlink_to(current)
        (self.root / "previous").symlink_to(previous)
        self.dot("rollback", "--runtime-only")
        self.assertEqual((self.root / "current").resolve(), previous)
        (current / "unexpected").write_text("corrupt")
        self.dot("rollback", "--runtime-only", success=False)
        self.assertEqual((self.root / "current").resolve(), previous)

    def setup_upstream(self):
        self.upstream = self.home / "upstream"
        self.repo = self.home / "checkout"
        self.command("git", "init", "-b", "main", self.upstream)
        self.copy_cli(self.upstream)
        (self.upstream / "profiles").mkdir()
        (self.upstream / "profiles/common.json").write_text("[]")
        # The installer has separate integration tests. Avoid downloads here.
        installer = self.upstream / "stow-dotfiles"
        installer.write_text("#!/bin/sh\nexit 0\n")
        installer.chmod(0o755)
        self.seed("first")
        self.command("git", "clone", self.upstream, self.repo)
        (self.root / "current").symlink_to(self.release("a"))
        self.original = self.rev()

    def seed(self, message):
        (self.upstream / "revision").write_text(message)
        self.command("git", "add", ".", cwd=self.upstream)
        self.command("git", "commit", "-m", message, cwd=self.upstream)

    def rev(self, branch="HEAD"):
        return self.command("git", "rev-parse", branch, cwd=self.repo).strip()

    def test_update_then_rollback_keeps_the_new_branch_tip(self):
        self.setup_upstream()
        self.seed("second")
        change = self.repo / "untracked"
        change.touch()
        self.assertIn("Save your local changes", self.dot("update", success=False))
        change.unlink()
        self.dot("update")
        updated = self.rev()
        self.assertNotEqual(self.original, updated)
        self.dot("update")
        self.dot("rollback")
        self.assertEqual(self.rev(), self.original)
        self.assertEqual(self.rev("main"), updated)
        self.assertFalse((self.root / "last-update.json").exists())

    def test_update_failure_restores_the_checkout_and_removes_new_links(self):
        self.setup_upstream()
        (self.upstream / "profiles/common.json").write_text(
            json.dumps([dict(package="new", files=[".new"])]))
        (self.upstream / "new").mkdir()
        (self.upstream / "new/.new").touch()
        (self.upstream / "stow-dotfiles").write_text(
            '#!/bin/sh\nln -s "$PWD/new/.new" "$HOME/.new"\nexit 1\n')
        self.seed("failed install")
        self.assertIn("Restored", self.dot("update", success=False))
        self.assertEqual(self.rev(), self.original)
        self.assertFalse((self.home / ".new").is_symlink())

    def test_diverged_history_is_never_reset(self):
        self.setup_upstream()
        self.seed("remote change")
        self.command("git", "commit", "--allow-empty", "-m", "local change", cwd=self.repo)
        before = self.rev()
        self.assertIn("fast-forward", self.dot("update", success=False))
        self.assertEqual(self.rev(), before)


class PluginTests(DotTestCase):
    plugin = "example/tmux-test"
    commit = "a" * 40

    def setUp(self):
        super().setUp()
        self.repo = self.home / "checkout"
        self.copy_cli(self.repo)
        self.config = self.repo / "tmux/.tmux.conf"
        self.config.parent.mkdir()
        shutil.copy(REPO / "tmux/.tmux.conf", self.config)
        self.lock = self.repo / "tools/plugins.lock.json"
        self.before = self.config.read_text(), self.lock.read_text()
        self.env["PATH"] = f"{self.home}:{self.env['PATH']}"
        self.calls = self.home / "calls"
        self.archive = self.home / "plugin.tar.gz"
        with tarfile.open(self.archive, "w:gz") as archive:
            entry = tarfile.TarInfo(f"tmux-test-{self.commit}/test.tmux")
            entry.mode = 0o755
            archive.addfile(entry)
        for path, command in (
            (self.home / "git", f'echo "{self.commit} HEAD"'),
            (self.home / "curl", 'while [ "$1" != -o ]; do shift; done\ncp "$HOME/plugin.tar.gz" "$2"'),
            (self.repo / "stow-dotfiles", 'test "$PWD" = "$HOME/checkout"'),
        ):
            path.write_text(f'#!/bin/sh -e\necho "{path.name} $*" >> "$HOME/calls"\n{command}\n')
            path.chmod(0o755)

    def add(self, *options, repo=None, success=True):
        return self.dot("plugin", "add", "tmux", repo or self.plugin, *options, success=success)

    def test_preview_and_invalid_names_never_download_or_write(self):
        self.assertIn(self.plugin, self.add("--dry-run"))
        self.assertFalse(self.root.exists())
        for repo in ("../bad", "a/b/c", "bad/repo'", "user/..", "user/example.git", "other/tmux-yank"):
            self.add(repo=repo, success=False)
        self.assertEqual((self.config.read_text(), self.lock.read_text()), self.before)
        self.assertFalse(self.calls.exists())

    def test_add_pins_the_download_and_install_reuses_it(self):
        comment = "# set -g @plugin 'tmux-plugins/tmux-continuum'\n"
        self.config.write_text(comment + self.before[0])
        self.add()
        expected = json.loads(self.before[1])
        sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        expected["tmux"][self.plugin] = {"commit": self.commit, "sha256": sha}
        self.assertEqual(json.loads(self.lock.read_text()), expected)
        self.assertEqual((self.home / ".cache/dotfiles" / sha).read_bytes(), self.archive.read_bytes())
        anchor = "set -g @plugin 'tmux-plugins/tmux-continuum'"
        config = comment + self.before[0].replace(anchor, f"set -g @plugin '{self.plugin}'\n{anchor}")
        self.assertEqual(self.config.read_text(), config)
        calls = self.calls.read_text().splitlines()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], f"git ls-remote https://github.com/{self.plugin}.git HEAD")
        self.assertIn(f"https://codeload.github.com/{self.plugin}/tar.gz/{self.commit}", calls[1])
        self.assertIn("already pinned", self.add("--install", repo=self.plugin.upper()))
        self.assertEqual(self.calls.read_text().splitlines(), calls + ["stow-dotfiles ", "stow-dotfiles --check"])
        self.assertEqual(self.config.read_text(), config)
        self.assertEqual(json.loads(self.lock.read_text()), expected)

    def test_existing_declaration_or_pin_is_preserved(self):
        config = f"set -g @plugin '{self.plugin}'\n" + self.before[0]
        self.config.write_text(config)
        self.add()
        self.assertEqual(self.config.read_text(), config)
        calls = self.calls.read_text()
        lock = self.lock.read_text()
        self.config.write_text(self.before[0])
        self.add()
        self.assertIn(self.plugin, self.config.read_text())
        self.assertEqual(self.lock.read_text(), lock)
        self.assertEqual(self.calls.read_text(), calls)

    def test_missing_head_does_not_download_or_edit(self):
        (self.home / "git").write_text("#!/bin/sh\necho 'abc HEAD'\n")
        self.assertIn("full commit", self.add(success=False))
        self.assertFalse(self.calls.exists())
        self.assertEqual((self.config.read_text(), self.lock.read_text()), self.before)

    def test_failed_download_or_invalid_plugin_leaves_both_files_untouched(self):
        for failure in ("missing archive", "bad archive", "no plugin"):
            with self.subTest(failure=failure):
                if failure == "missing archive":
                    self.archive.unlink()
                elif failure == "bad archive":
                    self.archive.write_bytes(b"invalid")
                else:
                    with tarfile.open(self.archive, "w:gz") as archive:
                        archive.addfile(tarfile.TarInfo("plugin/non-executable.tmux"))
                self.add("--install", success=False)
                self.assertEqual((self.config.read_text(), self.lock.read_text()), self.before)
                self.assertNotIn("stow-dotfiles", self.calls.read_text())
