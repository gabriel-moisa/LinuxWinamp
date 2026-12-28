#!/usr/bin/python3
"""Update a LinuxWinamp checkout without changing the selected launcher or player."""

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def require_clean():
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Local edits found. Commit or set them aside before updating.")


def version(control):
    for line in control.splitlines():
        if line.startswith("Version: "):
            return line.split()[1]
    raise SystemExit("Missing Debian package version.")


def prepare(target, folder, deb):
    # Test the candidate before advancing HEAD. Untracked files, local playlists
    # and additional icons must never enter a distribution package.
    archive = folder / "source.tar"
    git("archive", "--format=tar", f"--output={archive}", target)
    subprocess.run(["tar", "-xf", archive], cwd=folder, check=True)
    if deb:
        env = dict(os.environ, SOURCE_DATE_EPOCH=git("show", "-s", "--format=%ct", target))
        subprocess.run(["./packaging/build-deb.sh"], cwd=folder, env=env, check=True)
        release = folder / ".build/release"
        name = version((folder / "packaging/control").read_text())
        package = release / f"linuxwinamp_{name}_all.deb"
        subprocess.run(["sha256sum", "-c", package.name + ".sha256"], cwd=release, check=True)
        return package
    if (ROOT / "vendor").is_dir():
        (folder / "vendor").symlink_to(ROOT / "vendor", target_is_directory=True)
    subprocess.run(["./install.sh", "--check-core"], cwd=folder, check=True)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fetch and compare without updating")
    mode.add_argument(
        "--deb", action="store_true", help="also build a .deb for manual installation"
    )
    args = parser.parse_args()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise SystemExit("Run the updater from a Git clone of LinuxWinamp.")
    branch = git("branch", "--show-current")
    if not branch:
        raise SystemExit("Detached HEAD. Select a branch with an upstream first.")
    refs = git(
        "for-each-ref",
        "--format=%(upstream:remotename) %(upstream:remoteref)",
        f"refs/heads/{branch}",
    )
    if not refs:
        raise SystemExit("No upstream configured for this branch.")
    remote, ref = refs.split()
    if not args.check:
        require_clean()
    current = git("rev-parse", "HEAD")
    git("fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules", "--", remote, ref)
    target = git("rev-parse", "--verify", f"{branch}@{{upstream}}^{{commit}}")
    for title, commit in (("Local", current), ("Upstream", target)):
        release = version(git("show", f"{commit}:packaging/control"))
        print(f"{title}  LinuxWinamp {release} · {commit[:10]}", flush=True)
    if current != target:
        if git("merge-base", current, target) != current:
            raise SystemExit("Local commits or divergent history. No update applied.")
        print(git("log", "--oneline", "-5", f"{current}..{target}"), flush=True)
    else:
        print("Already up to date.", flush=True)
    if args.check or (current == target and not args.deb):
        return
    with TemporaryDirectory(prefix="linuxwinamp-update-") as temp:
        package = prepare(target, Path(temp), args.deb)
        require_clean()
        if git("branch", "--show-current") != branch or git("rev-parse", "HEAD") != current:
            raise SystemExit("Checkout changed during preparation. Retry the update.")
        if target != current:
            subprocess.run(
                ["git", "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", target],
                cwd=ROOT,
                check=True,
            )
        if package:
            out = ROOT / ".build/release"
            out.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=out) as staging:
                files = [package.name, package.name + ".sha256"]
                for name in files:
                    shutil.copyfile(package.parent / name, Path(staging) / name)
                for name in files:
                    (Path(staging) / name).replace(out / name)
            print("Install with", shlex.join(["sudo", "apt", "install", str(out / package.name)]))
    print("Quit and reopen LinuxWinamp when ready. Launchers and playback were left unchanged.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Update failed · {error}")
