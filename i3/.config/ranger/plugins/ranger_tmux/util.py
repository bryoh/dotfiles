"""Select a pane using tmux metadata and signal the Zsh directory widget."""

import os
import subprocess


def tmux(*args):
    try:
        return subprocess.check_output(
            ["tmux", *args], stderr=subprocess.DEVNULL, timeout=1,
        ).decode("utf-8", "replace").rstrip("\n")
    except (OSError, subprocess.SubprocessError):
        return None


def select_shell_pane(ranger_pane):
    # Refresh the list on each change because panes can move between windows.
    panes = tmux(
        "list-panes", "-t", ranger_pane, "-F",
        "#{pane_id} #{pane_marked}#{pane_active}#{pane_last} "
        "#{pane_in_mode}#{pane_input_off}#{?synchronize-panes,1,0} "
        "#{pane_pid} #{@ranger-zsh} #{pane_current_command}",
    )
    if not panes:
        return None

    rows = [line.split(" ", 5) for line in panes.splitlines()]
    if len(rows) < 2 or any(len(row) != 6 for row in rows):
        return None
    source = next((i for i, row in enumerate(rows) if row[0] == ranger_pane), None)
    if source is None:
        return None
    # Rank marked, active, then last. Ties go to the next pane in window order.
    others = rows[source + 1:] + rows[:source]
    pane, _, blocked, pid, registered, command = max(others, key=lambda row: row[1])
    # Never redirect from a busy target to an unrelated shell.
    if blocked == "000" and pid == registered and command.lstrip("-") == "zsh":
        return pane
    return None


def sync_directory(path):
    source = os.environ.get("TMUX_PANE")
    target = select_shell_pane(source) if source else None
    if not target:
        return False
    # The trailing slash protects final semicolons in tmux and newlines in Zsh.
    # Only the widget sequence travels through the terminal, never a command.
    return tmux(
        "set-option", "-p", "-t", target, "@ranger-directory", os.path.join(path, ""),
        ";", "send-keys", "-t", target, "-l", "\x1b[99~",
    ) is not None
