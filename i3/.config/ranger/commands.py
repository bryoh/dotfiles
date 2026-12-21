"""Fuzzy navigation for Ranger."""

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
