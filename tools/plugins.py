"""Add GitHub plugins to the shared tmux configuration and version lock."""

from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from . import links, maintenance, runtime

CONF = links.REPO / "tmux/.tmux.conf"
LOCKFILE = runtime.HERE / "plugins.lock.json"
REPO_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+")
DECLARATION = re.compile(r"""^[ \t]*set(?:-option)?[ \t]+-g[ \t]+@plugin[ \t]+['"]?([^'"\s#]+)""", re.M)


def resolve_pin(repo):
    try:
        head = subprocess.check_output(
            ["git", "ls-remote", f"https://github.com/{repo}.git", "HEAD"],
            cwd=links.REPO,
            env=dict(os.environ, GIT_TERMINAL_PROMPT="0"), text=True, timeout=30,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Could not resolve HEAD for {repo}. Check the repository and network.") from exc
    match = re.fullmatch(r"([0-9a-f]{40})[ \t]+HEAD", head.strip())
    if not match:
        raise ValueError(f"Expected a full commit for {repo} HEAD.")
    commit = match[1]
    runtime.CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=runtime.CACHE) as temp:
        archive = Path(temp) / "plugin.tar.gz"
        runtime.fetch(runtime.plugin_url(repo, commit), archive)
        # TPM invokes executable *.tmux files at the root of the extracted archive.
        try:
            with tarfile.open(archive, "r:gz") as contents:
                if not any(m.isfile() and m.mode & 0o111 and re.fullmatch(r"[^/]+/[^./][^/]*\.tmux", m.name)
                           for m in contents):
                    raise ValueError(f"{repo} has no executable top-level *.tmux plugin.")
        except (tarfile.TarError, EOFError) as exc:
            raise ValueError(f"Invalid plugin archive for {repo}.") from exc
        sha256 = runtime.checksum(archive)
        archive.replace(runtime.CACHE / sha256)
    return {"commit": commit, "sha256": sha256}


def plugin_name(repo, existing):
    # GitHub ignores case. TPM and the installer use the repository basename on disk.
    name = repo.split("/")[1].lower()
    matches = sorted(other for other in existing if other.split("/")[-1].lower() == name)
    if not matches:
        return repo
    if len(matches) == 1 and repo.lower() == matches[0].lower():
        return matches[0]
    raise ValueError(f"{repo} would share a plugin directory with {', '.join(matches)}.")


def declare(config, repo, declarations):
    # Keep continuum last so other plugins cannot overwrite its status hook.
    anchor = declarations.get("tmux-plugins/tmux-continuum")
    if anchor is None:
        anchor = re.search(r"^# Source pinned plugins\b", config, re.M)
    if anchor is None:
        raise ValueError("Cannot locate the tmux plugin loading block.")
    return config[:anchor.start()] + f"set -g @plugin '{repo}'\n" + config[anchor.start():]


def save(changes):
    # Stage both edits before publishing either. Keep the original for rollback
    # if the second rename fails, including any pre-existing local edits.
    with tempfile.TemporaryDirectory(dir=links.REPO) as directory:
        temp = Path(directory)
        for path, (original, updated) in changes.items():
            if path.is_symlink() or path.read_text() != original:
                raise ValueError(f"{path} changed while resolving the plugin. Retry the command.")
            shutil.copy2(path, temp / (path.name + ".bak"))
            staged = temp / path.name
            staged.write_text(updated)
            shutil.copymode(path, staged)
        written = []
        try:
            for path in changes:
                (temp / path.name).replace(path)
                written.append(path)
        except (OSError, KeyboardInterrupt):
            for path in written:
                (temp / (path.name + ".bak")).replace(path)
            raise


def add_tmux(repo, preview=False, install=False):
    if not REPO_NAME.fullmatch(repo) or repo.lower().endswith(("/.", "/..", ".git")):
        raise ValueError("Expected a GitHub OWNER/REPO, e.g. tmux-plugins/tmux-prefix-highlight.")

    with nullcontext() if preview else runtime.exclusive():
        config = CONF.read_text()
        original = LOCKFILE.read_text()
        lock = json.loads(original)
        pins = lock["tmux"]
        declared = {m[1]: m for m in DECLARATION.finditer(config)}
        repo = plugin_name(repo, set(declared).union(pins))
        changes = {}
        if repo not in declared:
            changes[CONF] = (config, declare(config, repo, declared))
            if preview:
                print(f"Would add set -g @plugin '{repo}' to tmux/.tmux.conf.")
        if preview:
            if repo not in pins:
                print(f"Would resolve {repo} HEAD and record its commit and SHA-256 in tools/plugins.lock.json.")
            else:
                print(f"{repo} is already pinned at {pins[repo]['commit']}.")
            return
        if repo not in pins:
            pins[repo] = resolve_pin(repo)
            lock["tmux"] = dict(sorted(pins.items()))
            changes[LOCKFILE] = (original, json.dumps(lock, indent=2) + "\n")
        if changes:
            save(changes)
            print(f"Added {repo} at {pins[repo]['commit']} (SHA-256 {pins[repo]['sha256']}).", flush=True)
        else:
            print(f"{repo} is already pinned at {pins[repo]['commit']}.", flush=True)

    if install:
        # A fresh process reads the new lock and acquires the installer lock itself.
        subprocess.run([links.REPO / "stow-dotfiles"], cwd=links.REPO, check=True)
        maintenance.check_install()
        print("Reload tmux with your prefix followed by r.")
    else:
        print(f"Run dot plugin add tmux {repo} --install to install and verify the pinned plugins.")
