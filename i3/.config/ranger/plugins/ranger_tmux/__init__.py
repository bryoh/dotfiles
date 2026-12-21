"""Directory sync from joouha/ranger_tmux at 05ba5ddf2ce5659a90aa0ada70eb1078470d972a."""

import os

import ranger.api
from ranger.container.settings import ALLOWED_SETTINGS, SIGNAL_PRIORITY_SYNC

from .cwd_sync import tmux_cwd_sync_init, tmux_cwd_sync_now

# Plugins load after Settings is initialized, but before rc.conf is read.
ALLOWED_SETTINGS["tmux_cwd_sync"] = bool
ranger.fm.settings.signal_bind(
    "setopt.tmux_cwd_sync", ranger.fm.settings._raw_set_with_signal,
    priority=SIGNAL_PRIORITY_SYNC,
)

HOOK_INIT_OLD = ranger.api.hook_init


def hook_init(fm):
    if os.environ.get("TMUX") and os.environ.get("TMUX_PANE"):
        tmux_cwd_sync_init(fm)
        fm.execute_console("map xs set tmux_cwd_sync!")
        fm.execute_console("map xc tmux_cwd_sync_now")
    return HOOK_INIT_OLD(fm)


ranger.api.hook_init = hook_init
