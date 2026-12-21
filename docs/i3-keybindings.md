# i3 keybindings

**Tap and release left Alt** to see your next keys above i3bar. Try `Alt` → `A` → `B` for your browser or `Alt` → `T` → `U` for URxvt with tmux. Press **Backspace** to go up a level or **Esc** to close the menu.

![The shortcut popup showing the ten i3 categories](i3-which-key.png)

- `+` means hold the keys together. `→` means release the previous keys before continuing.
- **Super** is the Windows key. Letters are lowercase unless the shortcut says **Shift**.
- **After Alt+/** shows the remaining keys. Tapping left Alt, `Alt+/` and `Super+/` all open the same menu.
- Hold Alt for ordinary shortcuts such as `Alt+Enter`. A tap on its own must be shorter than 250 ms. You can type the next key immediately, even before the popup appears.
- **Alt+F1** opens the shorter terminal guide. Use `/` to search, `n` for the next match and `Q` to close it.

## Guided menu

| After Alt+/ | Opens | What you can do |
| --- | --- | --- |
| `A` | [Apps](#apps-and-terminals) | Start a program or find a window |
| `T` | [Tmux](#apps-and-terminals) | Choose a terminal for the shared session |
| `C` | [Clipboard and snipping](#clipboard-and-snipping) | Search history, copy a region or annotate a screenshot |
| `W` | [Window](#windows-and-scratchpad) | Float, pin, maximise or stash a window |
| `L` | [Layout](#layouts) | Split, stack or tab containers |
| `R` | [Resize](#resize) | Adjust width and height repeatedly |
| `G` | [Gaps](#gaps) | Change inner or outer spacing |
| `X` | [Display](#display) | Choose a resolution for this login |
| `F` | [Fonts](#desktop-terminal-and-system-fonts) | Choose desktop, terminal and system fonts independently |
| `S` | [Session](#session) | Lock, log out, restart or shut down |
| `F1` or `?` | [Shortcut guide](../i3/.config/i3/keys.txt) | Open the searchable terminal guide |
| `Esc` | Default mode | Cancel |

The [popup](../i3/.config/i3/which-key) reads [modes.conf](../i3/.config/i3/modes.conf) and follows i3's active mode. When adding a binding, give it a matching `key label` in the mode name, with two spaces between pairs. Both the popup and i3bar use those hints. On Manjaro the popup uses GTK 3 and Python GObject. [xcape](https://man.archlinux.org/man/xcape.1.en) maps a short left Alt tap to `Super+/` at login.

## Apps and terminals

| Direct shortcut | After Alt+/ | Action |
| --- | --- | --- |
| `Alt+Enter`, `Super+Enter` | `A → T` | Open XFCE Terminal |
| `Alt+Shift+U` | — | Open URxvt |
| `Alt+G` | `T → X`, `A → G` | Open XFCE Terminal with tmux |
| — | `T → U` | Open URxvt with tmux |
| `Alt+Shift+Enter`, `Super+Shift+Enter`, `Alt+F3` | `A → F` | Open Thunar |
| `Alt+Shift+F3` | `A → R` | Open Ranger in XFCE Terminal |
| `Alt+F2` | `A → B` | Open the default web browser |
| `Alt+D`, `Super+D` | `A → D` | Run a command with Rofi |
| `Alt+Z` | `A → Z` | Search installed apps with Rofi |
| `Alt+Shift+D` | `A → W` | Switch windows with Rofi |
| `Alt+F1`, `Super+F1`, `Alt+Ctrl+Shift+H` | `F1` | Open the shortcut guide |

Both tmux launchers attach to the session named `main`, creating it if needed.

### Keyboard links and jumps inside tmux

Press and release `]` and pause for half a second to see common next keys. Press a key to run its action, `Space` to browse groups, or `Esc` to cancel. You can type any [shared tmux shortcut](../tmux/.tmux.conf) immediately in either terminal. Press `]` twice to type a literal bracket.

Press `]` → `?` to search by shortcut, group or action. Use the arrow keys to move and press `Enter` to run the selection. Try searching for `flash` and pressing `Enter` to start a Flash jump. The picker enters copy mode for you.

Press `Ctrl+R` to show the shortcut in the status bar for six seconds without running it, or `Esc` to cancel. Mouse gestures only show reminders. Sequences starting with `]` → `[` use copy mode. Shortcuts in the **Direct** group work without the prefix.

| Sequence | Action |
| --- | --- |
| `]` → `u` → label | Open a visible HTTP or HTTPS link in the default browser |
| `]` → `g` → label | Copy a URL, file path or Git hash to the clipboard |
| `]` → `[` → `s` → search text → label | Jump to text in the visible pane. Press `Enter` for the nearest match |
| `]` → `Ctrl+U` | Search URLs in scrollback. Use `n` and `N` to cycle, then `o` to open |

[tmux-fingers](https://github.com/Morantron/tmux-fingers) places pink labels over the start of matches. [tmux-flash](https://github.com/AndreVicencio/tmux-flash) puts them after the search text. Press `Esc` to cancel either picker. After a Flash jump, press `q` to leave copy mode.

The [shared installer](../README.md) installs both plugins. On ARM64 Linux it can reuse tmux-fingers 2.7.1 or build it with Crystal and Shards.

### Git log browser

Inside a repository, press `]` → `Shift+G` to open the current branch in a new tmux window. From any terminal, run `git browse` for the current branch or `git browse --all` for all local and remote-tracking branches. The browser uses local history and skips automatic fetching.

| Key in the commits panel | Action |
| --- | --- |
| `j` / `k` or `↓` / `↑` | Select a commit and preview its changes below the graph |
| `F2` → `Enter` | Toggle between the current branch and the whole graph without checking out a branch |
| `Shift+\` (the pipe key) | Switch between side-by-side and unified diffs |
| `J` / `K` | Scroll the diff down or up |
| `u` | Read the full commit message and author details |
| `Enter` / `Esc` | Browse the changed files / return to the graph |
| `?` / `q` | Show LazyGit shortcuts / quit |

This is a full LazyGit session. Selecting a commit previews it. Pressing `Space` requests a checkout.

The [launcher](../scripts/git-browse) uses the pinned LazyGit and Delta binaries. The [browser profile](../common/.config/git-browse/browser.yml) stays separate from your regular LazyGit configuration.

## Clipboard and snipping

| Direct shortcut | After Alt+/ | Action |
| --- | --- | --- |
| `Alt+V` | `C → H` | Search Clipman history. Press Enter to copy the selected item |
| — | `C → S` | Open Clipman settings |
| `Alt+P`, `Super+Shift+S` | `C → P` | Drag to copy a region directly to the clipboard |
| `Alt+Shift+P` | `C → E` | Select and annotate a region in Flameshot |
| — | `C → W` | Copy the active window |
| — | `C → F` | Copy the full screen |
| `Print` | — | Capture the full screen with XFCE Screenshooter |
| `Alt+Print` | — | Capture the active window with options |
| `Alt+Shift+Print` | — | Select a region with options |

Release the shortcut before dragging. In Flameshot, use `Ctrl+C` to copy, `Ctrl+S` to save or `Esc` to cancel. Paste with `Ctrl+V` in an app that accepts images.

## Focus and movement

Use the same directions to focus a neighbouring container or move the current one. Add **Shift** to move.

| Direction | Focus | Move |
| --- | --- | --- |
| Left | `Alt+H`, `Alt+Left`, `Super+H` | `Alt+Shift+H`, `Alt+Shift+Left`, `Super+Shift+H` |
| Down | `Alt+J`, `Alt+Down`, `Super+J` | `Alt+Shift+J`, `Alt+Shift+Down`, `Super+Shift+J` |
| Up | `Alt+K`, `Alt+Up`, `Super+K` | `Alt+Shift+K`, `Alt+Shift+Up`, `Super+Shift+K` |
| Right | `Alt+L`, `Alt+Right`, `Super+L` | `Alt+Shift+L`, `Alt+Shift+Right`, `Super+Shift+L` |

## Workspaces

![Workspace 1 with a terminal selected, Chrome on 2 and 4, and ChatGPT on 3](i3-workspaces.png)

The bottom bar shows each workspace number alongside its app icons. The teal button is the focused workspace. Click any button to switch. The icons follow windows as they move, including floating windows. Repeated icons appear once, and `+N` counts additional icons beyond the first three.

The [workspace helper](../i3/.config/i3/workspace-icons) reads the window class and instance from i3. Browser windows show the browser logo across all tabs. Unrecognised apps get an initial. Labels change only in the bar, so workspace names and app assignments stay the same.

**Alt+Shift+number follows the window. Super+Shift+number stays behind.** Each range means press one digit. For workspace 10 use `Super+0`. `Alt+0` opens the session menu.

| Direct shortcut | Action |
| --- | --- |
| `Alt+1–9`, `Super+1–9` | Switch to workspace 1 through 9 |
| `Super+0` | Switch to workspace 10 |
| `Alt+Ctrl+1–9`, `Super+Shift+1–9` | Send the window to workspace 1 through 9 without following |
| `Super+Shift+0` | Send the window to workspace 10 without following |
| `Alt+Shift+1–9` | Move the window to workspace 1 through 9 and follow it |
| `Alt+B` | Switch back to the last workspace |
| `Alt+Shift+B` | Take the window back to the last workspace and follow it |
| `Alt+Ctrl+Left` | Switch to the previous workspace in order |
| `Alt+Ctrl+Right` | Switch to the next workspace in order |

Selecting the current workspace again returns to the last one. Automatic back-and-forth is enabled.

## Windows and scratchpad

| Direct shortcut | After Alt+/ | Action |
| --- | --- | --- |
| `Alt+F`, `Super+F` | `W → F` | Toggle fullscreen |
| `Alt+Shift+Space`, `Super+Shift+Space` | `W → Space` | Toggle floating |
| `Alt+Space`, `Super+Space` | — | Switch focus between tiled and floating windows |
| `Alt+A`, `Super+A` | `W → P` | Focus the parent container |
| `Alt+Shift+S` | `W → S` | Toggle a floating window’s visibility across workspaces |
| `Alt+Shift+Minus` | `W → M` | Send the focused window to the scratchpad |
| `Alt+Minus` | `W → Minus` | Show or hide a scratchpad window |
| `Alt+U` | — | Remove the border |
| `Alt+Y` | — | Use a 1 px border |
| `Alt+N` | — | Restore the normal title bar and border |
| `Alt+Shift+Q`, `Super+Shift+Q` | — | Close the focused window |
| `Alt+Shift+X` | — | Start xkill, then click a client to force it to quit. Unsaved work can be lost |

For floating windows, hold `Alt` and drag with the left mouse button to move or the right mouse button to resize.

## Layouts

| Direct shortcut | After Alt+/ | Action |
| --- | --- | --- |
| `Alt+Ctrl+H`, `Super+B` | `L → H` | Split horizontally for side-by-side windows |
| `Alt+Ctrl+V`, `Super+V` | `L → V` | Split vertically for windows above and below |
| `Alt+Q` | `L → Q` | Flip the split direction |
| `Alt+S`, `Super+S` | `L → S` | Stack windows |
| `Alt+W`, `Super+W` | `L → W` | Use tabs |
| `Alt+E`, `Super+E` | `L → E` | Toggle split layout |

## Resize

Enter with `Alt+R`, `Super+R` or `Alt+/ → R`. Repeat a key to keep resizing. Each step is 10 pixels for floating windows or 10 percentage points for tiled containers.

| Key in resize mode | Action |
| --- | --- |
| `H`, `Left` | Narrower |
| `J`, `Down` | Taller |
| `K`, `Up` | Shorter |
| `L`, `Right` | Wider |
| `Enter`, `Esc` | Finish and keep the new size |
| `Backspace` | Return to the guided menu |

## Gaps

Enter with `Alt+Shift+G` or `Alt+/ → G`. Press `I` for inner gaps between windows or `O` for outer gaps at the screen edges. Both submenus use the same keys.

| Current workspace | All workspaces | Action |
| --- | --- | --- |
| `Plus` | `Shift+Plus` | Increase the gap by 15 px |
| `Minus` | `Shift+Minus` | Decrease the gap by 15 px |
| `0` | `Shift+0` | Set the gap to zero |

At any gap level, `Enter` or `Esc` finishes. `Backspace` goes up one level, from inner or outer gaps to the gap selector, then to the guided menu.

## Display

Enter with `Alt+X`, `Super+X`, `Ctrl+Alt+X` or `Alt+/ → X`. Select a number to apply the resolution and exit the menu.

| Key | Resolution | DPI |
| --- | --- | --- |
| `1` | 1920 × 1080 | 96 |
| `2` | 2560 × 1440 | 120 |
| `3` | 1680 × 1050 (login default) | 96 |
| `4` | 3840 × 2160 (4K) | 144 |
| `5` | 1920 × 1200 | 96 |
| `6` | 2048 × 1152 | 96 |

Login and display changes load the matching [wallpaper](../i3-wallpapers/) by filename, such as `i3-1680x1050.png`. Run `wal-set --restore` to reapply it after a manual wallpaper change. If the image is missing, the last Pywal selection or the default wallpaper is used.

Use `Esc` to cancel or `Backspace` for the guided menu. Some apps need reopening to pick up the new text size.

## Desktop, terminal and system fonts

Tap and release **left Alt**, then press **F**. The picker opens on **Desktop**. Press **S** for the system font or **T** for fixed-width terminal fonts. For example, **left Alt → F → S → J → Enter** applies the next font to apps and documents for your account.

![System font preview and cycling controls](i3-system-fonts.png)

| After Alt+/ | Action |
| --- | --- |
| `F → D` | Browse [desktop fonts](i3-fonts.png) for i3 titles, i3bar, the shortcut popup, Rofi and the lock screen |
| `F → T` | Browse [fixed-width fonts](i3-terminal-fonts.png) for XFCE Terminal and URxvt |
| `F → S` | Browse system fonts for app menus, dialogs and document defaults |
| `F → J`, `→` or `Tab` | Preview the next font |
| `F → K` or `←` | Preview the previous font |
| `F → 0` | Preview the default font for the active tab |
| `F → Enter` | Apply and save the font for the active tab |
| `F → Esc` or `Backspace` | Discard the preview and close or return to the main menu |

Each list wraps. **Current** marks the saved choice. Changing tabs discards an unsaved preview. Use **0** then **Enter** to restore **SFNS Display** on Desktop or System, or **MesloLGS Nerd Font Mono** on Terminal.

**System** starts with the font previously used by Desktop. Press **Enter** to apply it to GTK, Fontconfig's default UI and sans-serif families, the general font in qt5ct, and the interface and document fonts in GSettings where available. Apps that cache fonts may need reopening. Apps, websites and documents with an explicit typeface can keep it.

**Terminal** updates open XFCE Terminal windows. Open a new URxvt window to see the change. Programs inside the terminal, including tmux, Zsh, Neovim and LazyGit, inherit its font. Meslo supplies missing prompt and editor symbols. Workspace logos keep their icon fonts.

Selections stay in your account on this Manjaro machine. The picker saves the system choice in `~/.config/dotfiles/system-font` alongside the i3, Rofi, Fontconfig and URxvt overrides. Other accounts and workstations are unaffected.

## Desktop and i3

[Picom](../manjaro/.config/picom/picom.conf) starts with i3. URxvt and XFCE Terminal use 88% opacity and Rofi uses 90%. The [bar](../i3/.config/i3/bar.conf) has an 80% opaque background with solid text and icons. Chrome keeps its usual appearance.

To reduce CPU use on Hyper-V, [wal-set](../manjaro/.local/bin/wal-set) caches a blurred copy of the current wallpaper. It covers the whole background, including gaps, while the active workspace has a tiled terminal. Switching to a workspace without one restores the sharp wallpaper. Floating terminals and Rofi blur the windows underneath them in real time. The cache uses ImageMagick, and the workspace watcher uses `jq` and `flock`.

| Direct shortcut | Action |
| --- | --- |
| `Alt+M` | Switch i3bar between docked and auto-hide. Hold Alt to reveal it |
| `Alt+Shift+W` | Pick a random wallpaper from `~/Pictures` and update the colour palette |
| `Alt+Ctrl+T` | Start Picom to restore translucency and blur |
| `Alt+T` | Stop Picom to turn off desktop effects for this session |
| `Alt+Shift+C`, `Super+Shift+C` | Reload the i3 configuration |
| `Alt+Shift+R`, `Super+Shift+R` | Restart i3 in place, keeping applications open |

## Session

Enter with `Alt+0` or `Alt+/ → S`. Locking is immediate. Logging out, rebooting and shutting down require confirmation.

| Key in session mode | Direct shortcut | Action |
| --- | --- | --- |
| `L` | `Alt+Esc`, `Super+Esc` | Lock with the portrait clock |
| `E` | `Alt+Shift+E`, `Super+Shift+E` | Log out of i3 |
| `R` | — | Reboot Manjaro |
| `Shift+S` | — | Shut down Manjaro |
| `Enter`, `Esc` | — | Cancel |
| `Backspace` | — | Return to the guided menu |

The bar’s **Lock** action and automatic locking use the same [lock script](../i3/.config/i3/lock). Type your usual password and press `Enter` to unlock. A gold ring appears as you type.

At login, `~/.config/i3/lock --prepare` uses `rsvg-convert` to cache the portrait from each `~/.local/share/backgrounds/i3-WIDTHxHEIGHT.png`. Run it again after replacing a wallpaper. A missing image leaves the clock on black.

On a new machine, keep the system `i3lock` and its PAM configuration. Install the [i3lock-color build](https://github.com/Raymo111/i3lock-color/tree/e6c0caf9b7aa22cc7864493132a1a2e258da1761) as `~/.local/opt/i3lock-color/bin/i3lock` for the portrait clock. If it is unavailable, the script uses the system locker.

## Configuration files

[Main config](../i3/.config/i3/config) · [Direct shortcuts](../i3/.config/i3/bindings.conf) · [Workspaces](../i3/.config/i3/workspaces.conf) · [Guided menus](../i3/.config/i3/modes.conf) · [Display presets](../i3/.config/i3/display) · [i3bar](../i3/.config/i3/bar.conf)
