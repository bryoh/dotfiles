# Repository Guidelines

## Project Structure & Module Organization
This repository stores personal dotfiles and workstation setup assets rather than a single application. Top-level folders map to target tools: `zsh/`, `bash/`, `vim/`, `tmux/`, `urxvt/`, `i3/`, `compton/`, and `nvim/.config/nvim/` for the active Neovim config. Utility scripts live at the root (`auto_setup.sh`, `packages.sh`, `domino_tools.sh`, `fzf-git.sh`). JetBrains settings XML files and `codestyles/` capture IDE preferences. Small ad hoc test helpers live under `ax-livia/test/`.

## Build, Test, and Development Commands
There is no single build target or CI pipeline. Use focused commands for the area you changed:

- `stow zsh vim tmux` links selected configs into `$HOME`.
- `bash -n auto_setup.sh` checks shell syntax before editing setup scripts.
- `bash -n packages.sh` validates package-install scripts.
- `nvim ~/.config/nvim/init.lua` loads the Neovim config locally.
- `stylua nvim/.config/nvim` formats Lua files using the repo config.

Avoid committing generated or machine-local files such as `node_modules/`, `.idea/`, and lock files already covered by `.gitignore`.

## Coding Style & Naming Conventions
Shell scripts should stay POSIX-friendly unless Bash is required; keep executable scripts with a correct shebang and use lowercase, underscore-separated names such as `domino_tools.sh`. Neovim Lua uses spaces with 2-space indentation and a 120-column limit, as defined in `nvim/.config/nvim/stylua.toml`. Keep directory layouts aligned with the destination path under `$HOME` so `stow` remains predictable.

## Testing Guidelines
Prefer lightweight validation over broad automation. For shell changes, run `bash -n` and then test the affected command manually in a disposable shell session. For Neovim changes, start `nvim` and confirm plugins, keymaps, and startup behavior work as expected. Put one-off helper scripts in `ax-livia/test/`; name them after the workflow they support.

## Commit & Pull Request Guidelines
Recent history uses short, imperative subjects with a scope prefix when helpful, for example `nvim: standardize keymaps` or `feat: Add dedicated note creation keymaps for all PARA projects`. Follow that style: `<scope>: <change>` or a concise imperative summary. PRs should state what environment was affected, list manual verification steps, and include screenshots only for visible UI changes such as i3 or editor theme updates.
