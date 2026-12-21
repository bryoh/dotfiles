"""Machine-local font settings for the i3 shortcut popup."""

from pathlib import Path
import re
import shutil
import subprocess


DESKTOP = "SFNS Display"
TERMINAL = "MesloLGS Nerd Font Mono"
LOCAL = Path.home() / ".config/dotfiles"


def installed_fonts():
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo

    # Some dual-width families omit Fontconfig's spacing property. Measure the
    # Latin characters that must line up on a terminal grid, without rounding.
    context = PangoCairo.FontMap.get_default().create_context()
    context.set_round_glyph_positions(False)
    layout = Pango.Layout.new(context)
    families = subprocess.check_output(["fc-list", ":lang=en", "-f", "%{family[0]}\n"], text=True)
    desktop = set(families.splitlines())
    mono = set()
    for family in desktop:
        font = Pango.FontDescription()
        font.set_family(family)
        font.set_size(10 * Pango.SCALE)
        layout.set_font_description(font)
        widths = set()
        for char in "iW0|m. M":
            layout.set_text(char, -1)
            widths.add(layout.get_size()[0])
        if len(widths) == 1:
            mono.add(family)
    return desktop, mono


class Selection:
    def __init__(self, families, default, saved):
        # Names are used in i3, Rofi, Xft, Fontconfig and GTK stylesheets.
        names = {name for name in families if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]*", name)}
        self.default = default
        self.choices = [default, *sorted(names - {default}, key=str.casefold)]
        self.current = saved if saved in self.choices else default
        self.preview = self.current

    def cycle(self, step):
        index = self.choices.index(self.preview)
        self.preview = self.choices[(index + step) % len(self.choices)]


def _read(path):
    return path.read_text().strip() if path.is_file() else ""


def _write(path, text):
    if _read(path) == text.strip():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text)
    temp.replace(path)


def _xfconf(channel, prop, value):
    kind = "bool" if isinstance(value, bool) else "string"
    subprocess.run(["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", kind,
                    "-s", str(value).lower() if kind == "bool" else value], check=True)


def _size(text):
    match = re.search(r"(?: |:size=)(\d+(?:\.\d+)?)(?:$|[,:])", text)
    return match[1] if match else "10"


def _xfconf_size(channel, prop):
    result = subprocess.run(["xfconf-query", "-c", channel, "-p", prop],
                            capture_output=True, text=True)
    return _size(result.stdout.strip())


def _qt_font(config, family, size):
    # qt5ct's explicit general font overrides Fontconfig. QSettings accepts
    # QFont's string form as well as the binary @Variant written by qt5ct.
    if not config.is_file():
        return
    lines = config.read_bytes().decode().splitlines(keepends=True)
    in_fonts = False
    for index, line in enumerate(lines):
        if line.startswith("["):
            in_fonts = line.strip() == "[Fonts]"
        elif in_fonts and line.startswith("general="):
            end = line[len(line.rstrip("\r\n")):]
            lines[index] = f'general="{family},{size},-1,5,50,0,0,0,0,0"{end}'
            _write(config.resolve(), "".join(lines))
            break


def _system_font(config_home, family):
    size = _xfconf_size("xsettings", "/Gtk/FontName")
    _xfconf("xsettings", "/Gtk/FontName", f"{family} {size}")
    _qt_font(config_home / "qt5ct/qt5ct.conf", family, size)
    if shutil.which("gsettings"):
        schema = "org.gnome.desktop.interface"
        for key in ("font-name", "document-font-name"):
            previous = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True)
            if previous.returncode == 0:
                points = _size(previous.stdout.strip().strip("'"))
                subprocess.run(["gsettings", "set", schema, key, f"{family} {points}"], check=True)


class FontPicker:
    def __init__(self, families, mono, directory=LOCAL):
        self.directory = directory
        self.i3 = directory / "i3-font.conf"
        self.urxvt = directory / "urxvt-font.Xresources"
        desktop = _read(self.i3).removeprefix("set $ui_font ")
        terminal = _read(self.urxvt).removeprefix("URxvt.font: xft:").partition(":")[0]
        self.desktop = Selection(families, DESKTOP, desktop)
        self.terminal = Selection(mono, TERMINAL, terminal)
        # The old Desktop tab managed both i3 and the default app font.
        self.system_file = directory / "system-font"
        self.system = Selection(self.desktop.choices, DESKTOP, _read(self.system_file) or self.desktop.current)
        self.active = self.desktop

    def select(self, target):
        self.active = target
        target.preview = target.current

    def restore(self):
        self.sync_fontconfig()
        # LightDM merges the default Xresources after .xprofile, before i3.
        if self.urxvt.is_file():
            subprocess.run(["xrdb", "-merge", self.urxvt], check=True)

    def sync_fontconfig(self):
        aliases = []
        for name, family in (("i3 Desktop", self.desktop.current),
                             ("sans-serif", self.system.current),
                             ("system-ui", self.system.current),
                             ("ui-sans-serif", self.system.current),
                             ("monospace", self.terminal.current),
                             ("ui-monospace", self.terminal.current)):
            aliases.append(f'  <alias binding="same"><family>{name}</family>'
                           f'<prefer><family>{family}</family></prefer></alias>')
        if self.terminal.current != TERMINAL:
            aliases.append(f'  <alias binding="same"><family>{self.terminal.current}</family>'
                           f'<accept><family>{TERMINAL}</family></accept></alias>')
        _write(self.directory / "fonts.conf", "<fontconfig>\n" + "\n".join(aliases) + "\n</fontconfig>\n")

    def apply(self):
        family = self.active.preview
        if self.active is self.desktop:
            # Remember the inherited app font before replacing the i3 choice.
            _write(self.system_file, self.system.current + "\n")
            _write(self.i3, f"set $ui_font {family}\n")
            _write(self.directory / "rofi-font.rasi", f'configuration {{ font: "{family} 10"; }}\n')
        elif self.active is self.system:
            _system_font(self.directory.parent, family)
            _write(self.system_file, family + "\n")
        else:
            points = _xfconf_size("xfce4-terminal", "/font-name")
            _xfconf("xfce4-terminal", "/font-name", f"{family} {points}")
            _xfconf("xfce4-terminal", "/font-use-system", False)
            resources = subprocess.check_output(["xrdb", "-query"], text=True)
            current = next((line for line in resources.splitlines() if line.startswith("URxvt.font:")), "")
            size = _size(current)
            faces = [family] if family == TERMINAL else [family, TERMINAL]
            spec = ",".join(f"xft:{face}:size={size}" for face in faces)
            _write(self.urxvt, f"URxvt.font: {spec}\n")
            subprocess.run(["xrdb", "-merge", self.urxvt], check=True)
        self.active.current = family
        self.sync_fontconfig()
        if self.active is self.desktop:
            subprocess.run(["i3-msg", "-q", "reload"], check=True)
