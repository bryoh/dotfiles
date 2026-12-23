"""Prepare an offline Zsh, tmux and Neovim runtime, then switch it in one step."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
TOOLS = json.loads((HERE / "versions.json").read_text())
PLUGINS = json.loads((HERE / "plugins.lock.json").read_text())
TARGET = f"{platform.system().lower()}-{platform.machine()}"
ROOT = Path.home() / ".local/share/dotfiles"
CURRENT = ROOT / "current"
PREVIOUS = ROOT / "previous"
PACKAGES = ROOT / "packages"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "dotfiles"


def digest(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


# Bump a recipe when its build steps change. Editing diagnostics costs no rebuild.
RECIPES = {name: 1 for name in TOOLS if name not in ("gitstatusd", "tmux-fingers")}
if platform.system() == "Darwin":
    RECIPES["tmux"] = 2
LOCK = digest(2, TARGET, TOOLS, PLUGINS, RECIPES)


@contextmanager
def exclusive():
    # Cleanup must not remove a new build between verification and activation.
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / ".install.lock").open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def checksum(file):
    digest = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(url, destination):
    subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "180",
                    "--proto", "=https", url, "-o", destination], check=True)


def download(url, sha256, cache):
    file = cache / sha256
    if file.is_file() and checksum(file) == sha256:
        return file
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        part = Path(temp) / "download"
        fetch(url, part)
        if checksum(part) != sha256:
            raise ValueError(f"Checksum mismatch for {url}")
        part.replace(file)
    return file


def extract(archive, directory, strip=True):
    directory.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar", "-xf", archive, "-C", directory,
                    *(["--strip-components=1"] if strip else [])], check=True)


def build(name, archive, prefix, temp):
    source = temp / name
    extract(archive, source)
    env = os.environ.copy()
    args = ["./configure", f"--prefix={prefix}"]
    if name == "zsh":
        args.extend(["--enable-multibyte", "--with-tcsetpgrp"])
        # Zsh 5.9's ncurses and dlopen probes predate modern GCC/Clang defaults.
        env["CFLAGS"] = (env.get("CFLAGS", "-O2") + " -std=gnu17 -Wno-error=implicit-int"
                         " -Wno-error=implicit-function-declaration -Wno-error=incompatible-pointer-types")
    elif name == "vim":
        args.extend(["--disable-gui", "--without-x", "--disable-nls", "--with-features=huge"])
    elif name == "tmux" and platform.system() == "Darwin":
        if shutil.which("brew"):
            brew = subprocess.check_output(["brew", "--prefix"], text=True).strip()
            paths = [f"{brew}/opt/{lib}/lib/pkgconfig" for lib in ("libevent", "utf8proc")]
            if env.get("PKG_CONFIG_PATH"):
                paths.append(env["PKG_CONFIG_PATH"])
            env["PKG_CONFIG_PATH"] = os.pathsep.join(paths)
        # tmux 3.5a requires an explicit choice on macOS. Prefer utf8proc for
        # Unicode widths and allow the system wcwidth on older installations.
        proc = subprocess.run(["pkg-config", "--exists", "libutf8proc"], env=env)
        args.append("--enable-utf8proc" if proc.returncode == 0 else "--disable-utf8proc")
    print(f"Building {name} {TOOLS[name]['version']} ...", flush=True)
    for cmd in (args, ["make", "-j4"], ["make", "install"]):
        process = subprocess.run(cmd, cwd=source, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, errors="replace")
        if process.returncode:
            raise ValueError(f"{name} build failed. Check the prerequisites in README.md.\n"
                             + process.stdout[-2000:])


def executable(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest)
    dest.chmod(0o755)


def install_tool(name, prefix, temp, cache):
    assets = TOOLS[name]["assets"]
    if name == "ranger":
        extract(download(**assets["source"], cache=cache), prefix / "ranger")
        launcher = prefix / "bin/ranger"
        launcher.write_text(
            "#!/usr/bin/env python3\n"
            "import sys\nfrom pathlib import Path\n"
            "sys.dont_write_bytecode = True\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ranger'))\n"
            "import ranger\nsys.exit(ranger.main())\n"
        )
        launcher.chmod(0o755)
        return
    if "source" in assets:
        build(name, download(**assets["source"], cache=cache), prefix, temp)
        return
    archive = download(**assets[TARGET], cache=cache)
    if name == "nvim":
        extract(archive, prefix / "neovim")
        (prefix / "bin/nvim").symlink_to("../neovim/bin/nvim")
    elif name == "copilot-node":
        # Keep the editor runtime independent of project Node versions and nvm.
        extract(archive, temp / name)
        executable(temp / name / "bin/node", prefix / "bin" / name)
    elif name == "tmux-fingers":
        executable(archive, prefix / "bin" / name)
    else:
        directory = temp / name
        extract(archive, directory, strip=False)
        if name == "gitstatusd":
            binary = f"gitstatusd-{TARGET}"
            executable(directory / binary, prefix / "zsh/powerlevel10k/gitstatus/usrbin" / binary)
        else:
            executable(next(directory.rglob(name)), prefix / "bin" / name)


def plugin_url(repo, commit):
    return f"https://codeload.github.com/{repo}/tar.gz/{commit}"


def install_plugin(group, repo, commit, sha256, prefix, cache):
    archive = download(plugin_url(repo, commit), sha256, cache)
    if group == "vim":
        group = "vim/pack/dotfiles/start"
    extract(archive, prefix / group / repo.split("/")[1])


def install_fingers(prefix):
    # Upstream only ships binaries for x86_64 Linux and arm64 macOS.
    dest = prefix / "bin/tmux-fingers"
    if dest.exists():
        return
    for candidate in (shutil.which("tmux-fingers"), Path.home() / ".tmux/plugins/tmux-fingers/bin/tmux-fingers"):
        if candidate and os.access(candidate, os.X_OK):
            result = subprocess.run([candidate, "version"], capture_output=True, text=True)
            if result.returncode == 0 and result.stdout.strip() == TOOLS["tmux-fingers"]["version"]:
                executable(candidate, dest)
                return
    if not shutil.which("shards"):
        raise ValueError(f"Install Crystal 1.19+ and Shards to build tmux-fingers on {TARGET}.")
    source = prefix / "tmux/tmux-fingers"
    subprocess.run(["shards", "build", "--production", "--release", "--no-debug"],
                   cwd=source, check=True)
    executable(source / "bin/tmux-fingers", dest)


def configure_plugins(prefix):
    # Prepopulate the files tmux-which-key would otherwise write on first load.
    which_key = prefix / "tmux/tmux-which-key"
    for example in ("config.example.yaml", "plugin/init.example.tmux"):
        shutil.copyfile(which_key / example, which_key / example.replace(".example", ""))
    # Keep the existing desktop policy. Don't start CopyQ or change login services.
    for name, hook in (
        ("tmux-fzf/main.tmux", 'if [ -x "$(command -v copyq)" ]; then\n  copyq &>/dev/null &\nfi\n'),
        ("tmux-continuum/continuum.tmux", "\t\thandle_tmux_automatic_start\n"),
    ):
        file = prefix / "tmux" / name
        original = file.read_text()
        if original.count(hook) != 1:
            raise ValueError(f"Review the startup hook in {name}")
        file.write_text(original.replace(hook, ""))


def fingerprint(prefix):
    # Exclude the shell's generated bytecode and our own record.
    digest = hashlib.sha256()
    for file in sorted(prefix.rglob("*")):
        if file.suffix == ".zwc" or file == prefix / ".verified":
            continue
        if file.is_symlink():
            value = os.readlink(file)
        elif file.is_file():
            value = checksum(file)
        else:
            continue
        digest.update(f"{file.relative_to(prefix)}\0{value}\0".encode())
    return digest.hexdigest()


def check_versions(prefix):
    subprocess.run([prefix / "bin/zsh", "-fc",
                    "zmodload zsh/files zsh/mathfunc zsh/stat zsh/system zsh/zle zsh/complist"],
                   check=True)
    for name, spec in TOOLS.items():
        if name == "gitstatusd":
            continue  # The versioned Powerlevel10k helper is checked by fingerprint.
        flag = {"tmux": "-V", "tmux-fingers": "version"}.get(name, "--version")
        binary = prefix / "bin" / name
        if name == "vim":
            # Vim reports the patch range on a separate, localized line.
            output = subprocess.check_output([binary, "--version"], text=True,
                                             env=dict(os.environ, LC_ALL="C"))
            major, patch = spec["version"].rsplit(".", 1)
            if f"Vi IMproved {major} " not in output or f"Included patches: 1-{patch}\n" not in output:
                raise ValueError(f"Expected Vim {spec['version']}")
            continue
        # Ranger initialises curses even for --version. CI and other headless
        # callers can have no TERM or a terminal unknown to this host.
        env = dict(os.environ, TERM="xterm") if name == "ranger" else None
        output = subprocess.check_output([binary, flag], text=True, env=env).splitlines()[0]
        if not re.search(r"(?<![0-9.])" + re.escape(spec["version"]) + r"(?![0-9a-z.])", output):
            raise ValueError(f"Expected {name} {spec['version']}, found {output}")


def intact(directory, key=None):
    stamp = directory / ".verified"
    if not stamp.is_file():
        return False
    record = stamp.read_text().splitlines()
    return (len(record) == 2 and (key is None or record[0] == key)
            and record[1] == fingerprint(directory))


def package_key(name):
    spec = TOOLS[name]
    assets = spec["assets"]
    return digest(TARGET, name, RECIPES[name], spec["version"], assets.get("source") or assets[TARGET])


def link_tool(name, prefix, temp, cache):
    if name not in RECIPES:
        return install_tool(name, prefix, temp, cache)
    key = package_key(name)
    pattern = f"{name}-{key[:12]}-"
    package = next((p for p in PACKAGES.glob(pattern + "*")
                    if not p.is_symlink() and os.access(p / "bin" / name, os.X_OK)
                    and intact(p, key)), None)
    if package is None:
        # Compiled modules embed their absolute path. Keep this prefix stable.
        package = Path(tempfile.mkdtemp(prefix=pattern, dir=PACKAGES))
        try:
            (package / "bin").mkdir()
            install_tool(name, package, temp, cache)
            (package / ".verified").write_text(f"{key}\n{fingerprint(package)}\n")
        except BaseException:
            shutil.rmtree(package)
            raise
    else:
        print(f"Reusing {name} {TOOLS[name]['version']}", flush=True)
    (prefix / "packages" / name).symlink_to(package)
    for binary in (package / "bin").iterdir():
        (prefix / "bin" / binary.name).symlink_to(Path("..") / "packages" / name / "bin" / binary.name)


def intact_release(prefix, locked=False):
    if not intact(prefix, LOCK if locked else None):
        return False
    packages = prefix / "packages"
    if not packages.is_dir():
        return not locked  # Previous releases contained all tools directly.
    names = {link.name for link in packages.iterdir()}
    if locked and names != set(RECIPES):
        return False
    return all(intact(packages / name, package_key(name) if locked else None) for name in names)


def verified():
    if not CURRENT.is_symlink() or not intact_release(CURRENT, locked=True):
        return False
    try:
        check_versions(CURRENT)
    except (ValueError, OSError, subprocess.CalledProcessError):
        return False
    return True


def prepare():
    if TARGET not in TOOLS["nvim"]["assets"]:
        raise ValueError(f"No locked releases for {TARGET}")
    if CURRENT.exists() and not CURRENT.is_symlink():
        raise ValueError(f"Refusing to replace {CURRENT}")
    if verified():
        return CURRENT.resolve()
    cache = CACHE
    cache.mkdir(parents=True, exist_ok=True)
    PACKAGES.mkdir(parents=True, exist_ok=True)
    if PREVIOUS.is_symlink() and intact_release(PREVIOUS, locked=True):
        check_versions(PREVIOUS)
        return PREVIOUS.resolve()
    prefix = Path(tempfile.mkdtemp(prefix=LOCK[:12] + "-", dir=ROOT))
    try:
        (prefix / "bin").mkdir()
        (prefix / "packages").mkdir()
        print(f"Preparing locked plugins and tools for {TARGET} ...", flush=True)
        with tempfile.TemporaryDirectory() as directory, ThreadPoolExecutor(6) as pool:
            jobs = [pool.submit(install_plugin, group, repo, **pin, prefix=prefix, cache=cache)
                    for group, entries in PLUGINS.items() for repo, pin in entries.items()]
            for job in jobs:
                job.result()
            jobs = [pool.submit(link_tool, name, prefix, Path(directory), cache)
                    for name, spec in TOOLS.items()
                    if TARGET in spec["assets"] or "source" in spec["assets"]]
            for job in jobs:
                job.result()
        install_fingers(prefix)
        configure_plugins(prefix)
        (prefix / ".zsh-version").write_text(TOOLS["zsh"]["version"] + "\n")
        check_versions(prefix)
        (prefix / ".verified").write_text(f"{LOCK}\n{fingerprint(prefix)}\n")
        return prefix
    except BaseException:
        shutil.rmtree(prefix)
        raise


def point_to(target, prefix):
    if target.exists() and not target.is_symlink():
        raise ValueError(f"Refusing to replace {target}")
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        link = Path(temp) / "link"
        link.symlink_to(prefix)
        link.replace(target)


def activate(prefix):
    if prefix == CURRENT.resolve():
        return
    if CURRENT.is_symlink() and intact_release(CURRENT):
        point_to(PREVIOUS, CURRENT.resolve())
    point_to(CURRENT, prefix)
