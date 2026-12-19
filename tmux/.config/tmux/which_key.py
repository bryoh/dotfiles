"""A delayed, client-local guide for tmux's native prefix table."""

import os
import re
import shutil
import subprocess
import sys
import time


# Short labels for the most useful next keys. The full live list stays on ?.
SECTIONS = (
    ("Panes", (
        ("hjkl", "Focus"), ("HJKL", "Resize"), ("|", "Split left/right"),
        ("-", "Split top/bottom"), ("z", "Zoom"), ("q", "Pane numbers"),
    )),
    ("Windows", (
        ("c", "New window"), ("w", "Choose window"), ("np", "Next / previous"),
        (",", "Rename"), ("0123456789", "Go to window"), ("&", "Close window"),
    )),
    ("Tools", (
        ("u", "Open link"), ("g", "Copy match"), ("G", "Git log"),
        ("[", "Copy mode · s Flash"), ("=", "Buffers"), ("F", "Find action"),
    )),
    ("Sessions", (
        ("O", "SessionX"), ("s", "Choose session"), ("d", "Detach"),
        ("$", "Rename"), ("r", "Reload config"), (":", "Command"),
    )),
)


def state(client):
    """Query the requesting client, even when another client is more active."""
    info = subprocess.run(["tmux", "display-message", "-p", "-c", client,
                           "#{client_name} #{client_key_table} #{client_width} #{client_height}"],
                          capture_output=True, text=True)
    fields = info.stdout.split()
    if len(fields) == 4 and fields[:2] == [client, "prefix"]:
        return int(fields[2]), int(fields[3])
    return None


def suggest(client):
    # The status job belongs to this client and exits on a fast key sequence.
    # Wait past tmux's 500 ms repeat window for pane moves and resizes.
    print("", flush=True)
    time.sleep(0.55)
    size = state(client)
    if not size:
        return
    width, height = size
    if width < 58 or height < 14:
        return  # The status line still shows Space and ?.
    columns = 4 if width >= 112 else 2
    rows = min(6, (height - 6) // (4 // columns) - 2)
    w = min(width - 2, columns * 30 + 6)
    h = (rows + 2) * (4 // columns) + 4
    subprocess.run([
        "tmux", "display-popup", "-E", "-c", client, "-b", "rounded",
        "-x", "C", "-y", "S", "-w", str(w), "-h", str(h),
        "-s", "bg=#1e262e,fg=#d4e4ed", "-S", "fg=#56d8bc",
        "-T", " tmux  ·  Shortcuts ", "-e", "KEYS_CLIENT=" + client,
        sys.executable, os.path.abspath(sys.argv[0]), "--popup",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def lines(width, height, active, key_name):
    """Lay out two or four columns, keeping the guide available on small panes."""
    columns = 4 if width >= 108 else 2
    cell = (width - 2) // columns
    rows = (height - 2) // (4 // columns) - 2
    teal = "\033[1;38;5;79m"
    blue = "\033[1;38;5;111m"
    reset = "\033[0m"
    for start in range(0, 4, columns):
        blocks = []
        for title, choices in SECTIONS[start:start + columns]:
            block = [blue + title.ljust(cell) + reset]
            for keys, description in choices:
                if not all(key in active for key in keys):
                    continue
                key = {"0123456789": "0-9", "np": "n/p"}.get(keys, keys)
                block.append(teal + f"{key:<6}" + reset + description.ljust(cell - 6))
            blocks.append(block)
        yield ""
        for index in range(rows + 1):
            yield "  " + "".join(b[index] if index < len(b) else " " * cell for b in blocks).rstrip()
    yield ""
    help_keys = []
    if active.get("Space", "").startswith("display-menu"):
        help_keys.append(("Space", "Groups"))
    if "?" in active:
        help_keys.append(("?", "Search"))
    literal = next((key for key, cmd in active.items() if cmd == "send-prefix"), None)
    help_keys.append(("Escape", "Cancel"))
    used = sum(len(key_name(k)) + len(text) + 3 for k, text in help_keys)
    if literal and used + len(key_name(literal)) + len("   Literal") <= width:
        help_keys.insert(-1, (literal, "Literal"))
    yield "".join(f"  {teal}{key_name(k)}{reset} {text}" for k, text in help_keys)


def key_for_tmux(key):
    """Translate a terminal key to a tmux key name, never to a shell command."""
    if isinstance(key, str):
        if key == "\x1b":
            return "Escape"
        if key == "\x7f":
            return "BSpace"
        if ord(key) < 32:
            return "C-" + chr(ord(key) + 64).lower()
        return "\\;" if key == ";" else key

    import curses
    name = curses.keyname(key).decode()
    if name.startswith("KEY_F("):
        return "F" + name[6:-1]
    if name.startswith("KEY_"):
        return {"BACKSPACE": "BSpace", "PPAGE": "PPage", "NPAGE": "NPage",
                "DC": "DC", "BTAB": "BTab", "HOME": "Home", "END": "End",
                "LEFT": "Left", "RIGHT": "Right", "UP": "Up", "DOWN": "Down",
                "SLEFT": "S-Left", "SRIGHT": "S-Right", "SR": "S-Up",
                "SF": "S-Down"}.get(name[4:], "Escape")
    match = re.fullmatch(r"k(UP|DN|LFT|RIT)([235]?)", name)
    if match:
        direction = {"UP": "Up", "DN": "Down", "LFT": "Left", "RIT": "Right"}[match[1]]
        return {"": "S-", "2": "S-", "3": "M-", "5": "C-"}[match[2]] + direction
    return "Escape"


def popup(client, bindings, key_name):
    import curses

    def read_keys(screen):
        curses.raw()
        screen.keypad(True)
        curses.curs_set(0)
        curses.set_escdelay(25)
        active = {key: command for key, command, _ in bindings("prefix")}
        width, height = shutil.get_terminal_size()
        screen.refresh()
        print("\r\n".join(lines(width, height, active, key_name)), end="", flush=True)
        # A repeatable action may have run while the timer was pending. Check
        # once when its repeat window ends, then wait without polling.
        keys = []
        screen.timeout(550)
        while True:
            try:
                key = screen.get_wch()
            except curses.error:
                if keys:
                    return keys
                if not state(client):
                    return None
                screen.timeout(-1)
                continue
            if key == curses.KEY_RESIZE:
                return keys or ["Escape"]
            if key == "\x1b":
                screen.timeout(25)
                try:
                    keys.append("M-" + key_for_tmux(screen.get_wch()))
                except curses.error:
                    return keys + ["Escape"]
            else:
                keys.append(key_for_tmux(key))
            # Preserve the rest of a sequence typed together, e.g. [ then s.
            screen.timeout(0)

    keys = curses.wrapper(read_keys)
    if keys and state(client):
        # Close and dispatch in one server request. tmux resolves the original
        # prefix binding, including plugin commands and workstation overrides.
        os.execvp("tmux", ["tmux", "display-popup", "-C", "-c", client,
                           ";", "send-keys", "-K", "-c", client, "--", *keys])
