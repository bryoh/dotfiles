"""Custom Ranger commands."""

import os
import subprocess

from ranger.api.commands import Command


class PasteAsRoot(Command):
    """:paste_as_root

    Paste the current selection into the working directory using sudo.
    """

    name = "paste_as_root"

    def execute(self):
        command = "shell sudo mv %c ." if self.fm.do_cut else "shell sudo cp -r %c ."
        self.fm.execute_console(command)


class FzfSelect(Command):
    """:fzf_select

    Jump to a file chosen with fzf. With a count prefix, show directories only.
    """

    name = "fzf_select"

    def execute(self):
        target = "-type d" if self.quantifier else ""
        header = "Jump to directory" if self.quantifier else "Jump to file"
        command = (
            "find -L . \\( -path './.*' -o -fstype dev -o -fstype proc \\) -prune "
            f"-o {target} -print 2>/dev/null | sed 1d | cut -b3- | "
            f"fzf +m --reverse --header='{header}'"
        )
        fzf = self.fm.execute_command(command, universal_newlines=True, stdout=subprocess.PIPE)
        stdout, _ = fzf.communicate()
        if fzf.returncode != 0:
            return

        selected_path = os.path.abspath(stdout.rstrip("\n"))
        if os.path.isdir(selected_path):
            self.fm.cd(selected_path)
        else:
            self.fm.select_file(selected_path)
