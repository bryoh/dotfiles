# One dotfiles branch for macOS, WSL and Linux

Use `perf/zsh-optimization` on all machines. [The common profile](profiles/common.json) links the same shell, terminal multiplexer, editors, file manager and Git browser everywhere. [The Manjaro profile](profiles/manjaro.json) adds i3, the status bar, wallpaper and X11 settings. The installer detects the host each time.

## Install or update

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
| macOS | Install the Xcode command line tools and run `brew install python stow libevent pkg-config bash` |
| Debian or Ubuntu, including WSL | `sudo apt-get install build-essential bison pkg-config libevent-dev libncurses-dev ca-certificates curl git python3 stow tar xz-utils zsh` |
| Manjaro | `sudo pacman -S --needed base-devel libevent ncurses curl git python stow tar xz zsh xclip` |

For **Intel macOS and ARM Linux**, install Crystal 1.19+ and Shards to build tmux-fingers unless the pinned version already exists on PATH or under `~/.tmux/plugins/tmux-fingers/bin`. Apple Silicon and x86 Linux use release binaries. Install a Nerd Font in the terminal emulator for the prompt icons.

### Move a Mac from `install_lazy_vim` or upgrade an older WSL checkout

Save any uncommitted work first. Run this once the shared installer has been pushed to the remote. The file check stops the switch if the target branch lacks the lockfile.

```sh
cd ~/dotfiles &&
  git fetch origin &&
  git cat-file -e origin/perf/zsh-optimization:tools/plugins.lock.json &&
  git switch perf/zsh-optimization &&
  git pull --ff-only &&
  ./stow-dotfiles --dry-run &&
  ./stow-dotfiles &&
  ./stow-dotfiles --check
```

Old Stow links can point to individual files or entire directories. A branch switch changes the files behind those links immediately. Run the installer before opening a new terminal or editor. The first setup replaces the Mac's nvim-cmp and Copilot defaults with the shared Blink and Snacks setup. It leaves existing LazyVim plugin directories, `lazy-lock.json` and `lazyvim.json` in place and uses separate state for the shared setup.

If preflight lists a conflict, review the named file and back it up before moving it aside. The installer refuses to overwrite unrelated configs. It migrates recognized desktop links and removes obsolete dangling Neovim links into this checkout. A failed build leaves the previously activated tool directory in place.

For later updates use `git pull --ff-only && ./stow-dotfiles && ./stow-dotfiles --check`. Pulling alone updates tracked configuration files. The installer applies version and link changes. It never fetches plugins during shell or editor startup.

## Shared controls

| Keys or command | Action |
| --- | --- |
| `] ?` | Search active tmux shortcuts |
| `] u` or `] g` | Open a labeled URL or copy a labeled match |
| `] [ s` | Jump in copy mode with Flash |
| `] G`, `git browse`, `git browse --all` | Browse the Git graph. Use `F2` then `Enter` for scope and `\|` for diff layout |
| `Alt+S` | Cycle the Powerlevel10k prompt |
| `copy`, `paste` | Use the host clipboard |
| `nvim` | Open LazyVim with Blink, Snacks and the shared keymaps |

[Desktop keybindings and Git browser controls](docs/i3-keybindings.md) include the Manjaro-only commands.

## What stays local

- macOS uses Homebrew paths, `pbcopy`, `pbpaste` and `open`. WSL uses Windows folders, PowerShell and `wslview` or `explorer.exe`. Desktop Linux uses X11 or Wayland clipboard tools and `xdg-open`.
- The default tmux prefix is `]` everywhere. To use another prefix on one machine, put these lines in `~/.config/dotfiles/local.tmux.conf`.

  ```tmux
  unbind-key ']'
  set -g prefix C-a
  bind-key C-a send-prefix
  ```

- Use `~/.config/dotfiles/local.zsh` for per-machine shell settings. For example, `export OBSIDIAN_VAULT="$HOME/Notes"` enables Obsidian mappings when that folder exists.
- System packages such as Git, Python, desktop applications, fonts, language servers, compilers, debuggers and optional utilities such as eza are outside the version lock.

## Version control and checks

[Tool releases](tools/versions.json) specify one version per tool and SHA-256 hashes for each source or platform download. [Plugin pins](tools/plugins.lock.json) specify Git commits and archive checksums for Zsh, tmux, Neovim and Vim. Update those files in the shared branch, then rerun the installer on each machine. TPM update bindings and automatic Lazy installs are disabled in the managed setup.

The installer builds in a private directory under `~/.local/share/dotfiles`, checks the binaries and records a fingerprint before switching the `current` symlink. Older builds remain available for running sessions. `--check` compares links, version pins and installed file contents. Generated Zsh bytecode is excluded. Run the installer again to repair drift.

Use `./stow-dotfiles --profile macos --dry-run` to preview a layout. Other profiles are `wsl`, `linux` and `manjaro`. A profile selects files only. Downloads follow the real OS and CPU. `--links-only` skips provisioning and version checks. The older `stow-manjaro`, `auto_setup.sh` and `auto_setup_minimal.sh` commands delegate to the same installer. The Ubuntu bootstrap also accepts `--install-apt-deps`.

Run `python3 -B -m unittest discover -s tests -v` to exercise the installer in temporary homes.
