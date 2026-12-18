"""Install one locked toolchain and link the shared and host-specific dotfiles."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
PROFILES = {
    "linux": ("common",),
    "wsl": ("common",),
    "macos": ("common",),
    "manjaro": ("common", "manjaro"),
}


def detect_profile():
    if os.getenv("WSL_DISTRO_NAME") or os.getenv("WSL_INTEROP"):
        return "wsl"
    if sys.platform == "darwin":
        return "macos"
    kernel = Path("/proc/sys/kernel/osrelease")
    if kernel.is_file() and "microsoft" in kernel.read_text().lower():
        return "wsl"
    release = Path("/etc/os-release")
    if release.is_file():
        for line in release.read_text().splitlines():
            if line.startswith("ID=") and line[3:].strip('"\'') in ("manjaro", "manjaro-arm"):
                return "manjaro"
    if sys.platform.startswith("linux"):
        return "linux"
    raise ValueError("Unknown platform. Choose --profile from " + ", ".join(PROFILES))


def plan(home, profile):
    expected = {}
    missing = {}
    migrations = {}
    conflicts = []
    legacy_init = home / ".config/nvim/init.vim"
    if legacy_init.exists() or legacy_init.is_symlink():
        conflicts.append(f"{legacy_init} (would conflict with init.lua)")
    desktop = (home / ".xprofile").resolve() == REPO / "manjaro/.xprofile"
    for layer in PROFILES[profile]:
        for group in json.loads((REPO / "profiles" / (layer + ".json")).read_text()):
            package = REPO / group["package"]
            target = home / group.get("target", ".")
            for name in group["files"]:
                source = package / name
                link = target / name
                if REPO not in source.parents or source.resolve() != source or not source.is_file():
                    raise ValueError(f"Missing or invalid source {source}")
                if home not in link.parents or ".." in link.parts or link in expected:
                    raise ValueError(f"Invalid or duplicate destination {link}")
                expected[link] = source
                current = link.resolve()
                if current == source:
                    # Old Stow installs can link an entire nvim or ranger directory.
                    continue
                if link == home / ".p10k.zsh" and (
                    current.parent == REPO / "zsh/p10k_profiles"
                    and current.name in ("classic.p10k.zsh", "lean.p10k.zsh", "rainbow.p10k.zsh")
                ):
                    expected[link] = current
                    continue
                if link.parent.resolve() != link.parent or any(
                    p.exists() and not p.is_dir() for p in link.parents
                ):
                    conflicts.append(f"{link} (unexpected parent)")
                elif not link.is_symlink() and not link.exists():
                    missing.setdefault((package, target), []).append(name)
                elif (desktop and profile == "manjaro" and link.is_symlink()
                      and "previous" in group and current == REPO / group["previous"] / name):
                    migrations[link] = source
                else:
                    conflicts.append(str(link))
    if conflicts:
        raise ValueError("Conflicts, no changes made:\n  " + "\n  ".join(conflicts))
    return expected, missing, migrations


def stow(package, target, names):
    # Only expose the listed paths and their parents to Stow.
    allowed = set(names)
    for name in names:
        allowed.update(str(p) for p in Path(name).parents if p != Path("."))
        (target / name).parent.mkdir(parents=True, exist_ok=True)
    pattern = "^(?!(?:" + "|".join(map(re.escape, sorted(allowed))) + ")$).*"
    subprocess.run(["stow", "--no-folding", "--dir", str(package.parent),
                    "--target", str(target), "--ignore=" + pattern, "--stow", package.name],
                   cwd=REPO, check=True)


def install(home, profile, preview, check, links_only):
    expected, missing, migrations = plan(home, profile)
    # Only remove obsolete, dangling file links that this same checkout owned.
    config = home / ".config/nvim"
    obsolete = []
    if (config / "init.lua").resolve() == REPO / "nvim/.config/nvim/init.lua":
        for link in [config / "manjaro-sources.json", *(config / "lua/plugins").rglob("*.lua")]:
            source = REPO / "nvim/.config/nvim" / link.relative_to(config)
            if (link.is_symlink() and not link.exists() and link.parent.resolve() == link.parent
                    and link.resolve() in (source, REPO / "manjaro" / link.relative_to(home))):
                obsolete.append(link)
    if preview or check:
        for link in obsolete:
            print(f"remove obsolete link {link}")
        for link, source in migrations.items():
            print(f"relink {link} -> {source}")
        for (package, target), names in missing.items():
            for name in names:
                print(f"link {target / name} -> {package / name}")
        print(f"{profile}: {sum(map(len, missing.values()))} missing, "
              f"{len(migrations)} to relink, {len(expected)} total")
        if not links_only:
            from tools import runtime
            if preview:
                print("Tool versions", ", ".join(f"{k} {v['version']}" for k, v in runtime.TOOLS.items()))
            elif not runtime.verified():
                print("Run ./stow-dotfiles to install or repair the locked runtime.", file=sys.stderr)
                return 1
            else:
                print("Verified locked tools and plugins.")
        return int(check and bool(missing or migrations or obsolete))

    if missing and not shutil.which("stow"):
        raise ValueError("Install GNU Stow before linking files.")
    if not links_only:
        from tools import runtime
        prefix = runtime.prepare()
    for (package, target), names in missing.items():
        stow(package, target, names)
    for link, source in migrations.items():
        # Replace only a recognized old link. Avoid a gap during shell startup.
        if not link.is_symlink() or REPO not in link.resolve().parents:
            raise ValueError(f"Link changed during installation: {link}")
        with tempfile.TemporaryDirectory(dir=link.parent) as directory:
            new = Path(directory) / "link"
            new.symlink_to(os.path.relpath(source, link.parent))
            new.replace(link)
    for link, source in expected.items():
        if link.resolve(strict=True) != source:
            raise ValueError(f"Unexpected link {link}")
    for link in obsolete:
        if link.is_symlink() and not link.exists() and REPO in link.resolve().parents:
            link.unlink()
    if not links_only:
        runtime.activate(prefix)
    print(f"{profile}: verified {len(expected)} links in {home}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("auto", *PROFILES), default="auto")
    parser.add_argument("--links-only", action="store_true", help="skip installing or checking tools")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview without writing")
    mode.add_argument("--check", action="store_true", help="check links, tools and plugins, without writing")
    args = parser.parse_args()
    try:
        profile = detect_profile() if args.profile == "auto" else args.profile
        if not (args.dry_run or args.check or args.links_only):
            from tools import runtime
            with runtime.exclusive():
                return install(Path.home().resolve(), profile, False, False, False)
        return install(Path.home().resolve(), profile, args.dry_run, args.check, args.links_only)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
