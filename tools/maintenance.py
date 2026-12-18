"""Fast-forward a checkout and retain enough local state to undo one update."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import development, links, runtime

REPO = links.REPO
CHECKPOINT = runtime.ROOT / "last-update.json"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, text=True).strip()


def require_clean():
    if git("status", "--porcelain"):
        raise ValueError("Save your local changes before updating or rolling back.")


def check_install():
    subprocess.run([REPO / "stow-dotfiles", "--check"], cwd=REPO, check=True)


def checkpoint():
    return json.loads(CHECKPOINT.read_text()) if CHECKPOINT.exists() else {}


def save(state):
    with tempfile.TemporaryDirectory(dir=runtime.ROOT) as temp:
        file = Path(temp) / "state"
        file.write_text(json.dumps(state, indent=2))
        file.replace(CHECKPOINT)


def restore(state):
    require_clean()
    if str(REPO) != state["repo"] or git("rev-parse", "HEAD") != state["after"]:
        raise ValueError("The checkout has moved since the saved update. Refusing to switch revisions.")
    prefix = Path(state["runtime"])
    if not runtime.intact_release(prefix):
        raise ValueError("The saved runtime is missing or changed.")
    git("switch", "--no-overwrite-ignore", "--detach", state["before"])
    runtime.activate(prefix)
    if state["development"]:
        runtime.point_to(development.CURRENT, Path(state["development"]))
    for name, source in state["added"].items():
        link = Path(name)
        if (Path.home().resolve() in link.parents and link.is_symlink() and link.parent.resolve() == link.parent
                and link.resolve() == Path(source) and REPO in Path(source).parents):
            link.unlink()
    subprocess.run([REPO / "stow-dotfiles", "--links-only"], cwd=REPO, check=True)
    check_install()
    print(f"Restored {state['before'][:10]} in detached HEAD. Return with git switch {state['branch']}.")


def rollback(runtime_only):
    if runtime_only:
        if not runtime.PREVIOUS.is_symlink() or not runtime.intact_release(runtime.PREVIOUS):
            raise ValueError("No intact previous runtime available.")
        runtime.activate(runtime.PREVIOUS.resolve())
        print("Restored tools only. Run ./stow-dotfiles to match the checkout again.")
        return
    state = checkpoint()
    if not state:
        raise ValueError("No saved dot update. Use --runtime-only to restore just the previous tools.")
    restore(state)
    CHECKPOINT.unlink()


def update():
    require_clean()
    branch = git("branch", "--show-current")
    if not branch or not git("for-each-ref", "--format=%(upstream)", f"refs/heads/{branch}"):
        raise ValueError("Switch to a branch with an upstream before running dot update.")
    check_install()
    names = development.selected()
    if names and list(development.problems(development.CURRENT, names)):
        raise ValueError("Repair the selected tools with dot install before updating.")
    git("fetch", git("config", "--get", f"branch.{branch}.remote"))
    before, after = git("rev-parse", "HEAD"), git("rev-parse", "@{upstream}")
    if before == after:
        print("Already up to date.")
        return
    if git("merge-base", before, after) != before:
        raise ValueError("Upstream is behind or diverged. Only fast-forward updates are supported.")
    state = dict(repo=str(REPO), branch=branch, before=before, after=after, added={},
                 runtime=str(runtime.CURRENT.resolve()),
                 development=str(development.CURRENT.resolve()) if names else None)
    git("merge", "--ff-only", "--no-overwrite-ignore", after)
    try:
        # Track only new links. Existing files, folded directories and local
        # overrides must survive a rollback.
        _, missing, _ = links.plan(Path.home().resolve(), links.detect_profile())
        state["added"] = {str(target / name): str(package / name)
                          for (package, target), files in missing.items() for name in files}
        # Use the newly checked out implementation and locks.
        subprocess.run([REPO / "stow-dotfiles"], cwd=REPO, check=True)
        if names:
            subprocess.run([REPO / "dot", "install", *names], check=True)
        check_install()
        save(state)
    except (Exception, KeyboardInterrupt):
        print("Update failed. Restoring the saved checkout and tools.", flush=True)
        restore(state)
        raise
    print(f"Updated {branch} to {after[:10]}. Use dot rollback to restore {before[:10]}.")


def generations(root, marker=".verified", packages=False):
    if not root.is_dir() or root.is_symlink():
        return
    pattern = (r"[a-z0-9-]+-" if packages else "") + r"([a-f0-9]{12})-[a-z0-9_]{8}"
    for path in root.iterdir():
        match = re.fullmatch(pattern, path.name)
        stamp = path / marker
        if match and not path.is_symlink() and stamp.is_file() and not stamp.is_symlink():
            lines = stamp.read_text().splitlines()
            if (len(lines) == (1 if marker == ".lock" else 2) and lines[0].startswith(match[1])
                    and all(re.fullmatch("[a-f0-9]{64}", line) for line in lines)):
                yield path


def unused(cache):
    state = checkpoint()
    keep = {p.resolve() for p in (runtime.CURRENT, runtime.PREVIOUS, development.CURRENT,
                                  development.PREVIOUS) if p.is_symlink()}
    keep.update(Path(state[k]) for k in ("runtime", "development") if state.get(k))
    for release in generations(runtime.ROOT):
        if release not in keep:
            yield release
    for prefix in list(keep):
        keep.update(p.resolve() for p in (prefix / "packages").glob("*") if p.is_symlink())
    for package in generations(runtime.PACKAGES, packages=True):
        if package not in keep:
            yield package
    for prefix in generations(development.ROOT, ".lock"):
        if prefix not in keep:
            yield prefix
    if cache:
        pins = {a["sha256"] for spec in runtime.TOOLS.values() for a in spec["assets"].values()}
        pins.update(p["sha256"] for group in runtime.PLUGINS.values() for p in group.values())
        pins.update(p["sha256"] for p in json.loads((development.SOURCE / "pixi.json").read_text()).values())
        for file in runtime.CACHE.glob("*"):
            if (re.fullmatch("[a-f0-9]{64}", file.name) and file.name not in pins
                    and not file.is_symlink() and file.is_file() and runtime.checksum(file) == file.name):
                yield file


def clean(apply, cache):
    paths = list(unused(cache))
    total = 0
    for path in paths:
        files = [path] if path.is_file() else path.rglob("*")
        total += sum(f.stat().st_size for f in files if not f.is_symlink() and f.is_file())
        print(path)
        if apply:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    print(f"{'Removed' if apply else 'Preview'} {len(paths)} items ({total / 2**20:.1f} MiB logical size).")
    if paths and not apply:
        print("Close sessions using older tools before repeating with --apply.")
