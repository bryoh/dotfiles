# Search and replace UX implementation plan

> **For agentic workers:** Use test-driven-development for the tightly coupled sidebar changes; review requirements and code quality after behavior checks pass.

**Goal:** Make the sidebar predictable and consistent with the configured Snacks, Telescope, and Neo-tree interactions.

**Architecture:** Keep `open`, `toggle`, and `close`. Centralize buffer-local actions and help in `search_replace/interactions.lua`; retain query, selection, and replacement orchestration in `init.lua`. Derive scope and readiness from the query and preview. Preserve snapshot and write-safety behavior.

**Tech stack:** Neovim Lua, NUI, NuiComponents, Spectre, Lua tests, and Python/msgpack attached-UI checks.

The user approved the UX findings and requested compatible keymaps. Edit the existing checkout containing the active untracked module; preserve unrelated changes and do not commit them.

- [x] Add failing behavior regressions for native registers, local-leader apply, retained file scope, stable exclusions, readiness, filters/help, and editor restoration.
- [x] Implement local normal-mode `\\sa` apply, `?` help, `q`/`Esc` close, insert `Ctrl-c` close, and picker-style result navigation with `Ctrl-j/k`, `Ctrl-n/p`, and arrows. Keep `Ctrl-r` native and insert `Esc` as a mode switch; use `h`/`l` in the tree.
- [x] Show the query's actual file/project path. Preserve exclusions for preserve-case changes. Count selected changed rows, identify deletion, and disable apply until ready.
- [x] Collapse filters under `Alt-g`, show saved nonempty filters, retain values, and add explicit option labels and help.
- [x] Restore the original editor buffer and view after automatic preview is dismissed; retain explicit opens and successful replacements. Check reopening and small windows.
- [x] Add `tests/search_replace_keys.py` to exercise real key input, modes, registers, navigation, help, focus, resizing, and closing with an attached UI.
- [x] Update README, run both suites, format Lua, obtain independent review, address findings, and rerun affected checks.

Files: `nvim/.config/nvim/lua/search_replace/init.lua`, new `lua/search_replace/interactions.lua`, `tests/search_replace.lua`, new `tests/search_replace_keys.py`, and `README.md`.

Validation, from /home/bryo/dotfiles:

```sh
NVIM_LOG_FILE=/tmp/search-replace-test.log nvim --headless -u NONE -i NONE -l nvim/.config/nvim/tests/search_replace.lua
python3 nvim/.config/nvim/tests/search_replace_keys.py
~/.local/share/nvim/mason/bin/stylua --check nvim/.config/nvim/lua/search_replace nvim/.config/nvim/tests/search_replace.lua
```

Verified: all 33 Lua behavior tests, attached-UI keyboard checks using the configured options at 70x24, 80x24, and 120x40, real-configuration SearchReplace loading, StyLua, and git diff whitespace checks. Independent review findings were reproduced, fixed, and re-reviewed.
