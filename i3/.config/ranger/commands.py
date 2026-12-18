"""Fuzzy navigation for Ranger on Manjaro."""

import os
import subprocess

from ranger.api.commands import Command


def _fzf_env():
    # Use fzf's own walker. Shell integrations can supply a different command,
    # preview, or output format that would break Ranger's filename handling.
    return {k: v for k, v in os.environ.items() if not k.startswith("FZF_DEFAULT_")}


class fzf_select(Command):
    """Jump to a file or directory. A numeric prefix selects directories only."""

    def execute(self):
        directory = self.fm.thisdir.path
        targets = "dir" if self.quantifier else "file,dir"
        if self.fm.settings.show_hidden:
            targets += ",hidden"
        args = [
            "fzf", "--reverse", "--no-multi", "--print0",
            "--walker=" + targets, "--walker-skip=.git,node_modules,proc,sys,dev",
            "--header=Jump to directory" if self.quantifier else "--header=Jump to file or directory",
        ]
        proc = self.fm.execute_command(
            args, cwd=directory, env=_fzf_env(), stdout=subprocess.PIPE
        )
        if not proc:
            return
        data, _ = proc.communicate()
        if proc.returncode or not data:
            return
        path = os.path.normpath(os.path.join(directory, os.fsdecode(data.rstrip(b"\0"))))
        if os.path.isdir(path):
            self.fm.cd(path)
        elif os.path.lexists(path):
            self.fm.select_file(path)


class _Matches:
    """Ranger uses search for filtering and pattern in the status bar."""

    def __init__(self, query, files):
        self.pattern = query
        names = b"".join(os.fsencode(item.basename) + b"\0" for item in files)
        result = subprocess.run(
            ["fzf", "--read0", "--print0", "--no-sort", "--filter=" + query],
            input=names, capture_output=True, env=_fzf_env(), check=False,
        )
        if result.returncode not in (0, 1):
            raise OSError("fzf could not filter these names")
        self.matches = {os.fsdecode(n) for n in result.stdout.split(b"\0") if n}

    def search(self, name):
        return name in self.matches


class fzf_filter(Command):
    """Filter this directory as you type. Enter accepts and Esc cancels."""

    resolve_macros = False

    def _apply(self, temporary):
        directory = self.fm.thisdir
        query = self.rest(1)
        try:
            matches = _Matches(query, directory.files_all or []) if query else None
        except OSError as error:
            self.fm.notify(str(error), bad=True)
            self.cancel()
            return
        if temporary:
            directory.temporary_filter = matches
        else:
            directory.filter = matches
            directory.temporary_filter = None
        directory.refilter()

    def quick(self):
        self._apply(True)
        return False

    def execute(self):
        self._apply(False)

    def cancel(self):
        self.fm.thisdir.temporary_filter = None
        self.fm.thisdir.refilter()
