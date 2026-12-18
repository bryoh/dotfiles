"""Search shortcuts and edit tracked configuration without evaluating a selection."""

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

from . import links, runtime

REPO = links.REPO


def capture(command):
    # Avoid loading per-project editor settings from the caller's working tree.
    with tempfile.TemporaryDirectory() as temp:
        try:
            return subprocess.check_output(command, cwd=temp, text=True, stdin=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL, timeout=6,
                                           env=dict(os.environ, DOT_MAPS_LUA=str(runtime.HERE / "shortcuts.lua")))
        except (OSError, subprocess.SubprocessError):
            return ""


def neovim():
    if (runtime.CURRENT / "bin/nvim").is_file():
        rows = capture([runtime.CURRENT / "bin/nvim", "--headless", "-i", "NONE", "-n",
                        "+lua dofile(vim.env.DOT_MAPS_LUA)", "+qa!"])
        if rows:
            return rows.splitlines()
    source = (REPO / "nvim/.config/nvim/lua/config/keymaps.lua").read_text()
    return [f"{mode}  {key.replace('<localleader>', chr(92)).replace('<leader>', '<Space>')}  {desc}"
            for mode, key, desc in re.findall(r'map\("(.)", "([^"]+)".*?desc = "([^"]+)"', source)]


def desktop():
    header = None
    for line in (REPO / "docs/i3-keybindings.md").read_text().splitlines():
        if not line.startswith("| "):
            header = None
            continue
        cells = line.strip("| ").replace("`", "").split(" | ")
        if header is None:
            header = cells[0]
            continue
        if cells[0] == "---":
            continue
        key, *other = cells
        action = other[-1]
        app = "i3"
        if header == "Key in the commits panel":
            app = "LazyGit"
        elif header == "Sequence":
            app = "tmux"
        elif header == "After Alt+/":
            key = "Alt+/ → " + key
        elif header == "Direct shortcut" and len(other) == 2 and other[0] != "—":
            key = (key + " or " if key != "—" else "") + "Alt+/ → " + other[0]
        elif header == "Direction":
            yield "i3", f"{other[0]}  Focus {key}"
            key, action = other[1], "Move " + key
        elif header == "Key in session mode":
            key = "Alt+/ → S → " + key + (" or " + other[0] if other[0] != "—" else "")
        elif header == "Key in resize mode":
            key = "Alt+/ → R → " + key
        elif header == "Current workspace":
            key = f"Gaps  {key} (current) / {other[0]} (all)"
        elif header == "Key":
            key, action = "Alt+X → " + key, f"{other[0]}  {action} DPI"
        yield app, f"{key}  {action}"


def shortcuts():
    tmux = capture([REPO / "tmux/.config/tmux/keys"])
    for line in tmux.splitlines():
        yield "tmux", line
    if not tmux:
        conf = (REPO / "tmux/.tmux.conf").read_text()
        for desc, key in re.findall(r"^bind(?:-key)? -N '([^']+)' (\S+)", conf, re.M):
            yield "tmux", "] " + key.strip("'") + "  " + desc
    profile = links.detect_profile()
    for app, line in desktop():
        if (app == "i3" and profile != "manjaro") or (app == "tmux" and tmux):
            continue
        yield app, line
    for line in sorted(neovim()):
        yield "Neovim", line
    shell = (REPO / "zsh/.zshrc").read_text()
    yield "Zsh", "Alt+S or Ctrl+X s  Cycle Powerlevel10k prompts"
    for name in re.findall(r"^([\w-]+)\(\) \{", shell, re.M):
        yield "Zsh", name + "  function"
    aliases = os.getenv("DOT_ALIASES")
    if aliases is None:
        aliases = capture([runtime.CURRENT / "bin/zsh", "-ic", 'print -rl -- ${(ok)aliases}'])
    for name in aliases.splitlines() or re.findall(r"alias ([\w-]+)=", shell):
        yield "Zsh", name + "  alias"


def choose(rows, query, listing):
    picker = runtime.CURRENT / "bin/fzf"
    if not picker.is_file():
        picker = shutil.which("fzf")
    if listing or not sys.stdout.isatty() or not picker:
        for row in rows:
            if all(word in row.casefold() for word in query.casefold().split()):
                print(row)
        return None
    result = subprocess.run([picker, "--layout=reverse", "--cycle", "--prompt=dot › ", "--query", query,
                             "--header=Type to filter    Enter selects    Esc closes"],
                            env=dict(os.environ, FZF_DEFAULT_OPTS="", FZF_DEFAULT_OPTS_FILE=""),
                            input="\n".join(rows), text=True, stdout=subprocess.PIPE)
    choice = result.stdout.rstrip("\n")
    if result.returncode == 0 and choice in rows:
        return choice
    return None


def keys(query, listing):
    rows = [f"{app:<9} {line}" for app, line in shortcuts()]
    result = choose(rows, query, listing)
    if result:
        print(result)


def edit(query, listing):
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO, text=True).split("\0")
    rows = [file for file in files if file and not file.startswith(("archive/", "fonts/", "i3-wallpapers/"))
            and "\n" not in file and (REPO / file).suffix.lower() not in {".jpg", ".png", ".zip"}
            and (REPO / file).is_file() and not (REPO / file).is_symlink()]
    if not listing and query in rows:
        choice = query
    else:
        choice = choose(rows, query, listing)
    if choice:
        editor = shlex.split(os.getenv("EDITOR") or os.getenv("VISUAL") or "vi")
        subprocess.run([*editor, str(REPO / choice)], check=True)
