"""Optional editor tools. Only the selected entry points go on the user's PATH."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from . import runtime

SOURCE = runtime.HERE.parent / "development"
ROOT = runtime.ROOT / "development"
CURRENT = ROOT / "current"
PREVIOUS = ROOT / "previous"
PROFILES = {
    "python": "pyright pyright-langserver ruff debugpy debugpy-adapter debugpy-python",
    "cpp": "clangd clang-format clang-tidy lldb-dap",
    "go": "gopls gofmt dlv",
    "rust": "rust-analyzer rustfmt lldb-dap",
    "web": "typescript-language-server prettier",
    "lua": "lua-language-server stylua",
    "docker": "docker-langserver bash-language-server",
}
MANIFEST = ("pixi.toml", "pixi.lock")
LOCK = runtime.digest(1, runtime.TARGET, PROFILES, *[runtime.checksum(SOURCE / f) for f in MANIFEST])


def selected():
    if not CURRENT.is_symlink():
        return []
    names = json.loads((CURRENT / "profiles.json").read_text())
    if not isinstance(names, list) or not names or any(n not in PROFILES for n in names):
        raise ValueError("Invalid development profile selection")
    return names


def entries(names):
    seen = set()
    for name in names:
        for command in PROFILES[name].split():
            if command in seen:
                continue
            seen.add(command)
            yield name, command, "python" if command == "debugpy-python" else command


def launcher(env, binary):
    # Some conda-forge launchers resolve their resources via CONDA_PREFIX.
    return ("#!/bin/sh\n"
            f"export CONDA_PREFIX={shlex.quote(str(env))}\n"
            'export PATH="$CONDA_PREFIX/bin:$PATH"\n'
            'export PYRIGHT_PYTHON_IGNORE_WARNINGS=1\n'
            f'exec "$CONDA_PREFIX/bin/{binary}" "$@"\n')


def problems(prefix, names):
    stamp = prefix / ".lock"
    if not stamp.is_file() or stamp.read_text().strip() != LOCK or any(
        not (prefix / f).is_file() or runtime.checksum(prefix / f) != runtime.checksum(SOURCE / f)
        for f in MANIFEST
    ):
        yield "Development lock changed"
    for profile, command, binary in entries(names):
        env = prefix.resolve() / ".pixi/envs" / profile
        entry = prefix / "bin" / command
        if not os.access(env / "bin" / binary, os.X_OK):
            yield f"{profile} is missing {binary}"
        elif (not entry.is_file() or not os.access(entry, os.X_OK)
              or entry.read_bytes() != launcher(env, binary).encode()):
            yield f"Broken {profile} launcher for {command}"


def install_locked(prefix, names=()):
    """Install an existing Pixi lock without depending on a system Pixi."""
    assets = json.loads((SOURCE / "pixi.json").read_text())
    if runtime.TARGET not in assets:
        raise ValueError(f"Unsupported development target {runtime.TARGET}")
    runtime.CACHE.mkdir(parents=True, exist_ok=True)
    archive = runtime.download(**assets[runtime.TARGET], cache=runtime.CACHE)
    with tempfile.TemporaryDirectory() as directory:
        runtime.extract(archive, Path(directory), strip=False)
        args = [arg for name in names for arg in ("--environment", name)]
        subprocess.run([Path(directory) / "pixi", "install", "--locked", *args],
                       cwd=prefix, check=True)


def install(requested, preview=False):
    names = sorted(set(selected()).union(requested))
    for name in names or PROFILES:
        print(f"{name:8} {PROFILES[name]}", flush=True)
    if not names or preview:
        return
    if names == selected() and not list(problems(CURRENT, names)):
        print("Selected profiles already match the lock.")
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    prefix = Path(tempfile.mkdtemp(prefix=LOCK[:12] + "-", dir=ROOT))
    try:
        for file in MANIFEST:
            shutil.copyfile(SOURCE / file, prefix / file)
        install_locked(prefix, names)
        (prefix / "bin").mkdir()
        for profile, command, binary in entries(names):
            entry = prefix / "bin" / command
            entry.write_text(launcher(prefix / ".pixi/envs" / profile, binary))
            entry.chmod(0o755)
        (prefix / "profiles.json").write_text(json.dumps(names))
        (prefix / ".lock").write_text(LOCK)
        errors = list(problems(prefix, names))
        if errors:
            raise ValueError("\n".join(errors))
        if CURRENT.is_symlink():
            runtime.point_to(PREVIOUS, CURRENT.resolve())
        runtime.point_to(CURRENT, prefix)
    except BaseException:
        shutil.rmtree(prefix)
        raise
