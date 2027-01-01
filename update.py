#!/usr/bin/python3
"""Update a LinxAmp checkout without changing the selected launcher or player."""

import argparse
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
OFFICIAL = "https://github.com/gabriel-moisa/LinxAmp"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def require_clean():
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Local edits found. Commit or set them aside before updating.")


def fetch(remote, ref):
    git("fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules", "--", remote, ref)


def fetch_release(release, branch, remote, ref):
    """Fetch only the published tag approved in the player, never a later main."""
    if not re.fullmatch(r"[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}", release):
        raise SystemExit("Invalid release number.")
    if (branch, remote, ref) != ("main", "origin", "refs/heads/main"):
        raise SystemExit("Automatic updates require main tracking origin/main.")
    url = git("config", "--get", "remote.origin.url").rstrip("/").removesuffix(".git")
    if url.lower() not in {OFFICIAL.lower(), "git@github.com:gabriel-moisa/linxamp"}:
        raise SystemExit("Automatic updates require the official LinxAmp repository.")
    tag = f"refs/tags/v{release}"
    fetch(OFFICIAL + ".git", f"{tag}:{tag}")
    target = git("rev-parse", "--verify", f"{tag}^{{commit}}")
    if version(git("show", f"{target}:packaging/control")) != release:
        raise SystemExit("The release tag and package version disagree.")
    return target


def version(control):
    for line in control.splitlines():
        if line.startswith("Version:"):
            value = line.removeprefix("Version:").strip()
            if not re.fullmatch(r"[0-9][0-9A-Za-z.+:~-]*", value):
                raise SystemExit("Invalid Debian package version.")
            return value
    raise SystemExit("Missing Debian package version.")


def prepare(target, folder, package_type):
    # Test the candidate before advancing HEAD. Untracked files, local playlists
    # and additional icons must never enter a distribution package.
    archive = folder / "source.tar"
    git("archive", "--format=tar", f"--output={archive}", target)
    subprocess.run(["tar", "-xf", archive], cwd=folder, check=True)
    if package_type:
        env = dict(os.environ, SOURCE_DATE_EPOCH=git("show", "-s", "--format=%ct", target))
        script = "arch/build.sh" if package_type == "arch" else "build-deb.sh"
        subprocess.run([f"./packaging/{script}"], cwd=folder, env=env, check=True)
        release = folder / ".build/release"
        name = version((folder / "packaging/control").read_text())
        if package_type == "arch":
            # The package release can advance independently of the app version.
            files = [
                p
                for p in release.glob("*.pkg.tar.zst")
                if re.fullmatch(
                    rf"linxamp-{re.escape(name)}-[1-9][0-9]*-any\.pkg\.tar\.zst", p.name
                )
            ]
            if len(files) != 1:
                raise SystemExit(f"Expected one Arch package for LinxAmp {name}.")
            return files[0]
        return release / f"linxamp_{name}_all.deb"
    if (ROOT / "vendor").is_dir():
        (folder / "vendor").symlink_to(ROOT / "vendor", target_is_directory=True)
    subprocess.run(["./install.sh", "--check-core"], cwd=folder, check=True)
    return None


def stage_package(package, out, stack):
    # Copy to the destination filesystem before updating the checkout. This
    # catches full disks and blocked outputs while the old files are intact.
    out.mkdir(parents=True, exist_ok=True)
    stage = Path(stack.enter_context(TemporaryDirectory(dir=out)))
    staged = stage / package.name
    checksum = stage / (package.name + ".sha256")
    for artifact in (staged, checksum):
        target = out / artifact.name
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise SystemExit(f"Cannot replace package output at {target}.")
        shutil.copyfile(package.parent / artifact.name, artifact)
    # Verify the exact file we will publish, even if a stale checksum lists
    # a different artifact that also exists in the build directory.
    with staged.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    if checksum.read_bytes() != f"{digest}  {package.name}\n".encode():
        raise SystemExit(f"Incorrect SHA256 file for {package.name}.")
    return staged, checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--rollback", action="store_true", help="open the previous build on a recovery branch"
    )
    mode.add_argument("--check", action="store_true", help="fetch and compare without updating")
    mode.add_argument("--release", help="install a specific official stable release from Git")
    mode.add_argument(
        "--deb",
        action="store_const",
        const="deb",
        dest="package_type",
        help="also build a .deb for manual installation",
    )
    mode.add_argument(
        "--arch",
        action="store_const",
        const="arch",
        dest="package_type",
        help="also build a pacman package for Arch or CachyOS with makepkg",
    )
    args = parser.parse_args()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise SystemExit("Run the updater from a Git clone of LinxAmp.")
    if args.rollback:
        require_clean()
        previous = git("rev-parse", "--verify", "refs/linxamp/previous^{commit}")
        expected = git("rev-parse", "--verify", "refs/linxamp/installed^{commit}")
        if git("rev-parse", "HEAD") != expected:
            raise SystemExit("Checkout changed since the last update.")
        git(
            "checkout", "--no-overwrite-ignore", "-b", "linxamp-recovery-" + previous[:12], previous
        )
        print("Previous version restored on a recovery branch. Use git switch - to return.")
        return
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
    if args.release is not None:
        target = fetch_release(args.release, branch, remote, ref)
    else:
        fetch(remote, ref)
        target = git("rev-parse", "--verify", f"{branch}@{{upstream}}^{{commit}}")
    if current != target:
        history = subprocess.run(
            ["git", "merge-base", "--is-ancestor", current, target], cwd=ROOT, check=False
        )
        if history.returncode == 1:
            raise SystemExit("Local commits or divergent history. No update applied.")
        history.check_returncode()
    for title, commit in (("Local", current), ("Upstream", target)):
        release = version(git("show", f"{commit}:packaging/control"))
        print(f"{title}  LinxAmp {release} · {commit[:10]}", flush=True)
    if current != target:
        print(git("log", "--oneline", "-5", f"{current}..{target}"), flush=True)
    else:
        print("Already up to date.", flush=True)
    if args.check or (current == target and not args.package_type):
        return
    with ExitStack() as stack:
        temp = stack.enter_context(TemporaryDirectory(prefix="linxamp-update-"))
        package = prepare(target, Path(temp), args.package_type)
        out = ROOT / ".build/release"
        files = stage_package(package, out, stack) if package else ()
        require_clean()
        if git("branch", "--show-current") != branch or git("rev-parse", "HEAD") != current:
            raise SystemExit("Checkout changed during preparation. Retry the update.")
        if target != current:
            subprocess.run(
                ["git", "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", target],
                cwd=ROOT,
                check=True,
            )
            git("update-ref", "refs/linxamp/previous", current)
            git("update-ref", "refs/linxamp/installed", target)
        for artifact in files:
            artifact.replace(out / artifact.name)
        if package:
            install = ["pacman", "-U"] if args.package_type == "arch" else ["apt", "install"]
            print("Install with", shlex.join(["sudo", *install, str(out / package.name)]))
    print("Quit and reopen LinxAmp when ready. Launchers and playback were left unchanged.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Update failed · {error}")
