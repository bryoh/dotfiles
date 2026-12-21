"""Sync ranger's current working directory to a shell in the same window."""

from ranger.api.commands import Command

from . import util


class tmux_cwd_sync_now(Command):
    """Sync the other pane once, even when automatic sync is off."""

    def execute(self):
        if not util.sync_directory(self.fm.thisdir.path):
            self.fm.notify("No available Zsh pane in this tmux window")


def tmux_cwd_sync_init(fm):
    def cd_hook(signal):
        if fm.settings.tmux_cwd_sync:
            util.sync_directory(signal.new.path)

    fm.signal_bind("cd", cd_hook)
