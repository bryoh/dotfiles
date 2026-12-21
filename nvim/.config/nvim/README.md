# Neovim

All hosts use LazyVim with Blink and Snacks. Run `./stow-dotfiles` at the repository root to install or repair the pinned versions. See the [setup and migration guide](../../../README.md) and the [plugin lock](../../../tools/plugins.lock.json).

## Noice message history

For a traceback from `:!python3 %`, press `Space s n a` in Normal mode. This opens all messages from the current session, including shell output that the default history filter skips. Press `q` to close the split.

The [LazyVim Noice shortcuts](https://www.lazyvim.org/plugins/ui#noicenvim) also include the following.

| Keys | Action |
| --- | --- |
| `Space s n h` | Open message history |
| `Space s n l` | Show the last message |
| `Space s n t` | Search message history |
| `Space s n d` | Dismiss notifications |
| `Shift+Enter` | Redirect command-line output to a popup |
| `Ctrl+f` / `Ctrl+b` | Scroll LSP documentation forward or backward |

## GitHub Copilot

Run `./stow-dotfiles` to install Copilot Chat and the pinned Node.js runtime for the Copilot client. On a new machine, sign in once with `:Copilot auth` and check `:Copilot status`.

Press `Space a a` to toggle Chat, or run `:CopilotChat`. Send a prompt with `Ctrl+s` in insert mode. Use `Space a q` for a quick question, `Space a p` to choose a prompt, and `Space a x` to clear the conversation.

Inline suggestions start **off** in every Neovim session. Use `\ae` to enable them for the session and `\ad` to turn them off again. Chat stays available either way. In code, Markdown and YAML, `Tab` prioritizes snippet jumps, then visible Copilot suggestions, then indentation. Use `Ctrl+y` to accept a Blink menu item.

## Search and replace sidebar

`:SearchReplace` opens a persistent left sidebar backed by Spectre's ripgrep
finder and sed replacement configuration. It searches as you type, groups
results by file, and shows the replacement before writing. NUI provides the
split; NuiComponents provides the form and results tree. Run `./stow-dotfiles` from the
repository root to install the pinned dependencies.

With the configured local leader (`\`):

| Keys | Action |
| --- | --- |
| `\sr` | Toggle the sidebar, retaining its fields |
| `\sw` | Search the current word or visual selection |
| `\sf` | Search the current file |
| `\sR` | Open the original Spectre panel |

Command variants: `:SearchReplace file`, `:SearchReplace word`,
`:SearchReplace selection`, and `:SearchReplace toggle`.

Inside the sidebar:

| Keys | Action |
| --- | --- |
| `Tab` / `Shift-Tab` | Move between fields and controls |
| `Alt-c` / `Alt-w` / `Alt-r` / `Alt-h` | Toggle case, whole word, regex, hidden files |
| `Alt-p` (`Keep case`) | Preserve uppercase, lowercase, or initial-capital match style |
| `Alt-l` / `Alt-f` | Focus results / search |
| `Enter` | Expand a file or open a result in the editor |
| `Space` in results | Include/exclude a line, or all lines in a file |
| `<localleader>sa` in normal mode | Confirm the selected changes; only mapped inside this sidebar |
| `Ctrl-r` | Native register insertion in insert mode; native redo in normal mode |
| `Ctrl-j` / `Ctrl-n` / `Down` | Next result, retaining the input focus |
| `Ctrl-k` / `Ctrl-p` / `Up` | Previous result, retaining the input focus |
| `h` / `l` in results | Collapse the parent file / expand it or open a match |
| `Alt-g` | Show or hide include/exclude filters |
| `?` in normal mode | Open help; `q` or `Esc` closes help |
| `Esc` in insert mode | Return to normal mode, as in Snacks and Telescope |
| `Esc` or `q` in normal mode | Close the sidebar |
| `Ctrl-c` | Close the sidebar from insert or normal mode |

The header always shows the actual project directory or scoped file. Toggling the
sidebar retains its scope as well as its field values. File filters start collapsed
unless a saved filter is active; `Alt-g` reveals compact Include and Exclude rows.
The Case, Word, Regex, Hidden, and Keep case controls explain themselves when
focused; `?` lists all mappings and the replacement rules. Insert-mode `Enter`
in a text field opens the current result, while Enter on a result file toggles it.

Include/exclude fields accept comma-separated ripgrep globs, for example
`*.lua, src/**` and `vendor/**, *.lock`. Hidden files remain excluded until the
Hidden toggle is enabled. `.git` is always excluded. The first matching file
opens automatically, and typing in the search or replace fields refreshes its
live preview without leaving the field. Moving through matches with cursor keys,
`j`/`k`, or the mouse previews that file, highlighting the selected source lines
and showing their replacements underneath without editing the file. Closing an
automatic preview restores the original editor buffer and view, including when
the original buffer has unsaved edits. Explicitly opening a result or applying a
replacement retains the chosen file. Changing Keep case preserves excluded lines.

Replacement operates on **selected matching lines**, replacing all occurrences
on each selected line. An empty replacement deletes the matches, and applying
always asks for confirmation. The action is disabled until the preview is ready,
and its label and confirmation name the number of changed lines and files.
An empty replacement is labeled Delete matches. Save unsaved source edits first. Files changed
since the preview are rejected before writing. Replacements use Neovim buffers,
retain undo history, and preserve CRLF, UTF-8 BOM, and missing final newlines.
Format-on-save hooks are bypassed so the saved edits agree with the preview.
After applying, the editor opens the first changed file. All changed locations
are added to a quickfix list: use `:cnext` / `:cprev` to move between them, or
`:copen` to see the list. Excluded lines and unchanged replacements are omitted.

Literal mode is the default. Regex mode uses the subset shared by ripgrep and
sed (POSIX extended expressions); use `[[:digit:]]` rather than `\d`, for
example. Capture replacements use `$1`–`$9` (`$$` inserts `$`); whole-word mode
supports eight capture groups. Search and replacement fields are single-line.
The sidebar supports UTF-8 text, shows at most 1,000 matching lines, and limits
individual preview files to 8 MiB. Narrow the filters for larger searches. The
original panel remains available with `:Spectre`.
Word matching and case conversion use GNU sed. On macOS, install it with
`brew install gnu-sed`. The sidebar detects `gsed` automatically.

Tests run against temporary files and the installed Neovim dependencies:

```sh
NVIM_LOG_FILE=/tmp/search-replace-test.log nvim --headless -u NONE -i NONE \
  -c 'luafile nvim/.config/nvim/tests/search_replace.lua'

# Exercise real key input with an attached UI (requires python3-msgpack).
# Set NVIM_BIN when the default PATH selects a different Neovim installation.
NVIM_BIN="$HOME/.local/share/dotfiles/current/bin/nvim" python3 nvim/.config/nvim/tests/search_replace_keys.py
```
