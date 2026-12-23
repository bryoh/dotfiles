# One dotfiles branch for macOS, WSL and Linux

Use the shared `master` branch on all machines. [The common profile](profiles/common.json) links the same shell, terminal multiplexer, editors, file manager and Git browser everywhere. [The Manjaro profile](profiles/manjaro.json) adds i3, the status bar, wallpaper and X11 settings. The installer detects the host each time.

## Install

Run these commands from the checkout. Keep your current shell open until the checks pass.

```sh
./stow-dotfiles --dry-run
./stow-dotfiles && ./stow-dotfiles --check
exec "$HOME/.local/share/dotfiles/current/bin/zsh" -l
```

In subsequent Zsh sessions, the managed tools take precedence on PATH. If your terminal starts Bash, set its launch command to the Zsh command above, omitting `exec`. The installer leaves the system login shell unchanged. Existing tmux servers retain their running binary. Start a separate server with `tmux -L unified new -s main` to try the new version while keeping existing sessions open.

### Prerequisites

Use a home directory on the host filesystem. The first install needs network access, Python 3.9+, GNU Stow, Git, curl, tar with XZ support, a C compiler, make, pkg-config, yacc or Bison, ncurses and libevent. The managed download targets are Apple Silicon and Intel Macs, and 64-bit ARM or x86 Linux with glibc, including WSL.

| Host | Install missing prerequisites |
| --- | --- |
| macOS | Install the Xcode command line tools and run `brew install python stow libevent utf8proc pkg-config bash gnu-sed` |
| Debian or Ubuntu, including WSL | `sudo apt-get install build-essential bison pkg-config libevent-dev libncurses-dev ca-certificates curl git python3 stow tar xz-utils zsh` |
| Manjaro | `sudo pacman -S --needed base-devel libevent ncurses curl git python stow tar xz zsh xclip xcape gtk3 python-gobject fontconfig xfconf xorg-xrdb xfce4-terminal rxvt-unicode` |

For **Intel macOS and ARM Linux**, install Crystal 1.19+ and Shards to build tmux-fingers unless the pinned version already exists on PATH or under `~/.tmux/plugins/tmux-fingers/bin`. Apple Silicon and x86 Linux use release binaries. Install a Nerd Font in the terminal emulator for the prompt icons.

### Move an existing checkout to `master`

Save any uncommitted work first. If the checkout still uses `perf/zsh-optimization`, `install_lazy_vim` or another branch, switch it once. Subsequent updates use `dot update` on `master`.

```sh
cd ~/dotfiles &&
  git fetch origin &&
  git switch master &&
  git merge --ff-only origin/master &&
  git branch --set-upstream-to=origin/master master &&
  ./stow-dotfiles --dry-run &&
  ./stow-dotfiles &&
  ./dot doctor
```

Old Stow links can point to individual files or entire directories. A branch switch changes the files behind those links immediately. Run the installer before opening a new terminal or editor. The shared editor uses Blink, Snacks and Copilot with a dedicated Node.js binary. Run `:Copilot auth` in Neovim if that machine needs authentication. It leaves existing LazyVim plugin directories, `lazy-lock.json` and `lazyvim.json` in place and uses separate state for the shared setup.

If preflight lists a conflict, review the named file and back it up before moving it aside. The installer refuses to overwrite unrelated configs. It migrates recognized desktop links and removes obsolete dangling Neovim links into this checkout. A failed build leaves the previously activated tool directory in place.

## Everyday commands

Run `./dot` from this checkout or use `dot` anywhere in a new interactive Zsh session. The Zsh function passes Graphviz options such as `dot -Tsvg` through to the executable. Use `command dot` to bypass the function.

| Command | What it does |
| --- | --- |
| `dot doctor` | Check prerequisites, managed links, tool versions, plugin contents and selected development tools |
| `dot status` | Show host, Git status, current and previous releases, pins and drift |
| `dot keys` | Filter shortcuts in fzf. Press Enter to print a reminder. The selection never runs |
| `dot keys --list clipboard` | Print matching shortcuts. Try `tmux flash`, `diff` or `sidebar` |
| `dot edit` | Find a tracked configuration file and open it in `$EDITOR` |
| `dot edit zsh/.zshrc` | Open a specific tracked file directly |
| `dot install python cpp go` | Add the named development profiles on this machine |
| `dot plugin add tmux OWNER/REPO` | Add a public GitHub plugin to tmux and pin its commit and archive checksum |
| `dot update` | Fetch the tracked branch, fast-forward, install and check the result |
| `dot rollback` | Return to the checkout and tool selection saved by the last successful update |
| `dot rollback --runtime-only` | Switch to the previous intact tool release while keeping the current configuration files |
| `dot clean` | Preview old installations. Add `--cache` to include obsolete, checksum-verified downloads |

`dot keys` reads the running tmux server and Neovim's global mappings, with checked-in fallbacks. Neovim rows use `n`, `x`, `i` and `t` for normal, visual, insert and terminal modes. Zsh contributes alias names and shared functions. The [shortcut guide](docs/i3-keybindings.md) supplies LazyGit commands and the Manjaro desktop shortcuts.

### Add a tmux plugin

Use a plugin you trust that ships an executable `*.tmux` file at the repository root. Preview the change offline with `--dry-run`, then add the plugin and review the diff from the checkout.

```sh
dot plugin add tmux tmux-plugins/tmux-prefix-highlight --dry-run
dot plugin add tmux tmux-plugins/tmux-prefix-highlight
git diff -- tmux/.tmux.conf tools/plugins.lock.json
```

The command declares the plugin in `tmux/.tmux.conf` and saves the default branch's current commit and the archive's SHA-256 in `tools/plugins.lock.json`. Running it again keeps the existing pin. Commit both files together to share the plugin across machines.

Add `--install` on the first run or after review to run `./stow-dotfiles` and `./stow-dotfiles --check`. Then press your tmux prefix followed by `r` (default `] r`) to reload. The managed setup leaves TPM's `prefix I` binding disabled.

### Safe updates

Start with a clean checkout on a branch with an upstream. `dot update` verifies the current installation first. If a manual pull has already changed the lockfiles, run `./stow-dotfiles` and `./dot install` to reconcile them. The installer never fetches plugins during shell or editor startup.

A failed install after a fast-forward attempts to restore the old revision. Both that recovery and `dot rollback` leave Git in detached HEAD so the new branch tip stays available. To return to the new version, run the following from the checkout.

```sh
git switch master && ./stow-dotfiles && ./dot install && ./dot doctor
```

A tools-only rollback can leave the installed tools out of sync with the checkout. Run `./stow-dotfiles` to restore the pinned versions. Close sessions that may still use older releases before running `dot clean --apply`. Cleanup preserves current and previous installations, the saved update and tool packages they use. It leaves the Pixi package cache alone.

## Optional development tools

Preview with `dot install --dry-run python cpp go`. Run it again without `--dry-run` to install. Later calls add to the local selection. With no arguments, `dot install` refreshes selected profiles or lists the choices on a fresh host. Restart Neovim after installing tools.

| Profile | Available commands |
| --- | --- |
| `python` | Pyright, Ruff and debugpy |
| `cpp` | clangd, clang-format, clang-tidy and lldb-dap |
| `go` | gopls, gofmt and Delve |
| `rust` | rust-analyzer, rustfmt and lldb-dap |
| `web` | TypeScript language server and Prettier |
| `lua` | Lua language server and StyLua |
| `docker` | Dockerfile and Bash language servers |

These tools use the [Pixi manifest](development/pixi.toml) and [lockfile](development/pixi.lock). The [installer archive](development/pixi.json) is downloaded and checked on demand. Tool launchers live under `~/.local/share/dotfiles/development/current/bin`. Project Python, Node.js and compiler selections stay on their existing paths. Neovim uses the isolated debugpy interpreter unless you supply `DEBUGPY_PYTHON`.

## Shared controls

Press the tmux prefix (default `]`) and pause for about half a second to see common shortcuts grouped by panes, windows, tools and sessions. Press the next key to run it, or `Esc` to cancel. If you already know the shortcut, type it straight through. Press the prefix twice to type it literally.

The guide follows your workstation's prefix and uses the tmux status line to trigger the popup. Below 58 columns or 14 rows, the hints stay in the status line.

| Keys or command | Action |
| --- | --- |
| `] Space` | Browse nested tmux shortcut groups |
| `] Backspace` | Open Ranger above the current shell. Press `q` to close the split |
| `] ?` | Search tmux shortcuts. Press `Enter` to run the selection or `Ctrl+R` for a reminder |
| `] u` or `] g` | Open a labeled URL or copy a labeled match |
| `] [ s` | Jump in copy mode with Flash |
| `] G`, `git browse`, `git browse --all` | Browse the Git graph. Use `F2` then `Enter` for scope and `\|` for diff layout |
| `Alt+S` | Cycle the Powerlevel10k prompt |
| `copy`, `paste` | Use the host clipboard |
| `nvim` | Open LazyVim with Blink, Snacks and the shared keymaps |

[Desktop keybindings and Git browser controls](docs/i3-keybindings.md) include the Manjaro-only commands.

### Ranger

Press `f` to filter the current directory as you type. Press `Enter` to keep the filter, `Esc` to cancel, or `f` then `Enter` to clear it. Use `Ctrl+f` for a recursive jump and `Ctrl+e` or `Ctrl+y` to scroll the preview down or up three lines.

In tmux, entering a directory in Ranger updates one idle Zsh pane in the same window. To choose a pane, mark it with `] m`. Otherwise Ranger prefers the active or last pane. It skips busy panes and leaves unfinished commands alone. Press `xs` to toggle sync or `xc` to sync once. After updating, start a fresh Zsh pane to load the directory widget.

The shared profile links local adaptations of [ranger-fzf-filter](https://github.com/MuXiu1997/ranger-fzf-filter) and the directory sync feature of [ranger_tmux](https://github.com/joouha/ranger_tmux). The Zsh widget reads the directory from a tmux pane option and changes directory without typing a shell command.

## What stays local

- On Manjaro, tap **left Alt** then **F** for the [font picker](docs/i3-keybindings.md#desktop-terminal-and-system-fonts). Choose **D** for i3, **T** for terminals or **S** for system app and document defaults. Preview with **J** and **K**, then press **Enter** to save for your account on this machine.
- macOS uses Homebrew paths, `pbcopy`, `pbpaste` and `open`. WSL uses Windows folders, PowerShell and `wslview` or `explorer.exe`. Desktop Linux uses X11 or Wayland clipboard tools and `xdg-open`.
- The default tmux prefix is `]` everywhere. To use another prefix on one machine, put these lines in `~/.config/dotfiles/local.tmux.conf`.

  ```tmux
  unbind-key ']'
  set -g prefix C-a
  bind-key C-a send-prefix
  ```

- Use `~/.config/dotfiles/local.zsh` for per-machine shell settings. For example, `export OBSIDIAN_VAULT="$HOME/Notes"` enables Obsidian mappings when that folder exists.
- Put shared aliases in [zsh/.zshrc](zsh/.zshrc). For example, add `alias gs='git status -sb'` there to share it or add it only in `~/.config/dotfiles/local.zsh` for one workstation.
- WSL automatically loads [work helpers](work/domino.zsh) if `~/ax-livia` exists. Elsewhere, add `source "$_dot_repo/work/domino.zsh"` to `local.zsh` to opt in. Override `WSL_WINDOWS_HOME` locally if needed.
- Ranger uses Chafa for terminal image previews when available and keeps the w3m fallback. System prerequisites, desktop apps, fonts and utilities such as eza and Chafa are managed by the host.
- Historical IDE exports and inactive configuration files live in [archive/](archive/). The installer only links files named in [profiles/](profiles/).

## Version control and checks

[Tool releases](tools/versions.json) specify one version per tool and SHA-256 hashes for each source or platform download. [Plugin pins](tools/plugins.lock.json) specify Git commits and archive checksums for Zsh, tmux, Neovim and Vim. Update those files in the shared branch, then rerun the installer on each machine. TPM update bindings and automatic Lazy installs are disabled in the managed setup.

The installer builds in a private directory under `~/.local/share/dotfiles`, checks the binaries and records a fingerprint before switching the `current` symlink. The installer caches each tool by OS, CPU, release, archive and recipe. A plugin-only update reuses unchanged packages, including compiled Zsh, Vim and tmux. When changing build steps, bump the associated recipe in [tools/runtime.py](tools/runtime.py). `--check` compares links, version pins and installed file contents. Generated Zsh bytecode is excluded. Run the installer again to repair drift.

Use `./stow-dotfiles --profile macos --dry-run` to preview a layout. Other profiles are `wsl`, `linux` and `manjaro`. A profile selects files only. Downloads follow the real OS and CPU. `--links-only` skips provisioning and version checks. The older `stow-manjaro`, `auto_setup.sh` and `auto_setup_minimal.sh` commands delegate to the same installer. The Ubuntu bootstrap also accepts `--install-apt-deps`.

Run `python3 -B -m unittest discover -s tests -v` to exercise the commands in temporary homes and local Git repositories. The [CI workflow](.github/workflows/dotfiles.yml) also provisions both architectures on Linux and macOS and exercises Neovim with real keyboard input. WSL checks simulate host detection and Windows interop.
