"""Update your Tibia minimap from tibiamaps.io without losing your own markers.

Steps:
  1. Back up the client's minimap folder to work/backups/minimap-YYYYMMDD-HHMMSS/
  2. Download the latest map (with markers) from tibiamaps.io into work/downloaded/
  3. Merge the markers: yours win when both have a marker on the same tile (x, y, z)
  4. Build work/final/ = new map tiles + merged minimapmarkers.bin
  5. Only with --apply: copy work/final/ into the client (Tibia must be closed)

There is also a window version: python minimap_merge_gui.py (or the packaged app).

Usage:
  python update_minimap.py              # prepare work/final/, copy it yourself
  python update_minimap.py --apply      # also copy it into the client
  python update_minimap.py --help       # all options
"""

import argparse
import datetime
import os
import platform
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from merge_markers import merge_markers

DEFAULT_URL = "https://tibiamaps.github.io/tibia-map-data/minimap-with-markers.zip"
MARKERS_FILE = "minimapmarkers.bin"
HERE = Path(__file__).resolve().parent
FROZEN = getattr(sys, "frozen", False)  # True inside the PyInstaller app


def default_work_dir():
    """Script: minimap-merge/work. Packaged app: a folder in the user's home."""
    if FROZEN:
        return Path.home() / "TibiaMinimapMerge"
    return HERE / "work"


DEFAULT_WORK_DIR = default_work_dir()


class UpdateError(Exception):
    """A problem the user can fix; printed without a traceback."""


def default_client_minimap_dir(system=None, home=None):
    """Where the Tibia client keeps its minimap on this OS (see tibiamaps.io/guides)."""
    system = system or platform.system()
    home = Path(home) if home else Path.home()
    if system == "Windows":
        return home / "AppData" / "Local" / "Tibia" / "packages" / "Tibia" / "minimap"
    if system == "Darwin":
        return (home / "Library" / "Application Support" / "CipSoft GmbH" / "Tibia"
                / "packages" / "Tibia.app" / "Contents" / "Resources" / "minimap")
    return home / ".local" / "share" / "CipSoft GmbH" / "Tibia" / "packages" / "Tibia" / "minimap"


def step(message):
    print("\n=== {} ===".format(message))


def count_files(folder):
    return sum(1 for item in Path(folder).iterdir() if item.is_file())


def is_inside(path, parent):
    path, parent = Path(path).resolve(), Path(parent).resolve()
    return path == parent or parent in path.parents


def download(url, target):
    request = urllib.request.Request(url, headers={"User-Agent": "tibia-minimap-merge"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response, open(target, "wb") as out:
            shutil.copyfileobj(response, out)
    except urllib.error.URLError as error:
        hint = ""
        if isinstance(getattr(error, "reason", None), ssl.SSLCertVerificationError):
            hint = ("\nOn macOS with Python from python.org, run 'Install Certificates.command' "
                    "from your Python folder in Applications, then try again.")
        raise UpdateError("could not download {}: {}{}".format(url, error, hint))


def extract_zip(zip_path, target):
    """Extract zip_path into target (refusing unsafe paths) and flatten a single top folder."""
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    try:
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                if not is_inside(target / member.filename, target):
                    raise UpdateError("unsafe path inside the zip: {}".format(member.filename))
            archive.extractall(target)
    except zipfile.BadZipFile:
        raise UpdateError("{} is not a valid zip file".format(zip_path))

    junk = target / "__MACOSX"
    if junk.is_dir():
        shutil.rmtree(junk)
    content = list(target.iterdir())
    if len(content) == 1 and content[0].is_dir():
        inner = content[0]
        for item in inner.iterdir():
            shutil.move(str(item), str(target / item.name))
        inner.rmdir()

    if not any(target.glob("Minimap_Color_*.png")):
        raise UpdateError("the downloaded package has no Minimap_Color_*.png tiles; "
                          "is it really a Tibia minimap zip?")


def is_tibia_running():
    """True/False if we could tell whether the Tibia client is running, None if unknown."""
    try:
        if platform.system() == "Windows":
            command = [
                "powershell", "-NoProfile", "-NonInteractive", "-Command",
                "Get-Process | Where-Object { $_.Path -like '*\\Tibia\\*' } "
                "| Select-Object -ExpandProperty Name",
            ]
            # no console window flashing when called from the packaged app
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            result = subprocess.run(command, capture_output=True, text=True, timeout=30,
                                    creationflags=flags)
            if result.returncode != 0:
                return None
            return bool(result.stdout.strip())

        result = subprocess.run(["pgrep", "-f", "CipSoft GmbH/Tibia"],
                                capture_output=True, text=True, timeout=30)
        if result.returncode not in (0, 1):
            return None
        own = {os.getpid(), os.getppid()}  # our own command line may mention the path
        pids = {int(pid) for pid in result.stdout.split() if pid.isdigit()}
        return bool(pids - own)
    except (OSError, subprocess.SubprocessError):
        return None


def confirm(question):
    try:
        answer = input("{} [y/N] ".format(question))
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def copy_into(source_dir, target_dir):
    """Copy everything from source_dir over target_dir (overwrites, never deletes)."""
    for item in Path(source_dir).iterdir():
        destination = Path(target_dir) / item.name
        if item.is_dir():
            shutil.copytree(item, destination, dirs_exist_ok=True)
        else:
            shutil.copy2(item, destination)


class Prepared:
    """What prepare() produced: where things are, for the apply step."""

    def __init__(self, client, backup, final, stats=None):
        self.client = client
        self.backup = backup
        self.final = final
        self.stats = stats


def resolve_client_dir(minimap_dir=None):
    client = Path(minimap_dir or default_client_minimap_dir()).expanduser()
    if not client.is_dir():
        raise UpdateError(
            "Tibia minimap folder not found: {}\n"
            "Open Tibia at least once, or choose the right folder "
            "(--minimap-dir in the command line).".format(client))
    return client


def prepare(minimap_dir=None, work_dir=None, url=DEFAULT_URL, zip_path=None):
    """Steps 1-4: backup, download (or local zip), build final folder, merge markers."""
    client = resolve_client_dir(minimap_dir)

    work = Path(work_dir or default_work_dir()).expanduser().resolve()
    if is_inside(work, client) or is_inside(client, work):
        raise UpdateError("the work folder must not be inside the minimap folder (or vice versa)")
    backups, downloaded, final = work / "backups", work / "downloaded", work / "final"

    # 1. backup
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = backups / "minimap-{}".format(stamp)
    step("1/4 Backing up {}".format(client))
    shutil.copytree(client, backup)
    print("{} files copied to {}".format(count_files(backup), backup))

    # 2. download + extract
    work.mkdir(parents=True, exist_ok=True)
    if zip_path:
        zip_path = Path(zip_path).expanduser()
        step("2/4 Using local package {}".format(zip_path))
        if not zip_path.is_file():
            raise UpdateError("zip not found: {}".format(zip_path))
        extract_zip(zip_path, downloaded)
    else:
        step("2/4 Downloading the latest map from {}".format(url))
        download_path = work / "minimap-download.zip"
        try:
            download(url, download_path)
            print("Downloaded {} KB".format(download_path.stat().st_size // 1024))
            extract_zip(download_path, downloaded)
        finally:
            if download_path.exists():
                download_path.unlink()
    print("{} files extracted to {}".format(count_files(downloaded), downloaded))

    # 3. build final folder with the new tiles
    step("3/4 Building {}".format(final))
    if final.exists():
        shutil.rmtree(final)
    shutil.copytree(downloaded, final)

    # 4. merge markers (yours win)
    step("4/4 Merging markers (yours take priority)")
    stats = None
    mine_bin, new_bin = backup / MARKERS_FILE, downloaded / MARKERS_FILE
    if not new_bin.is_file():
        print("The package has no {}; keeping your markers as they are.".format(MARKERS_FILE))
        if mine_bin.is_file():
            shutil.copy2(mine_bin, final / MARKERS_FILE)
    else:
        if not mine_bin.is_file():
            print("You have no {} yet; using only the downloaded markers.".format(MARKERS_FILE))
        stats = merge_markers(mine_bin, new_bin, final / MARKERS_FILE)

    return Prepared(client, backup, final, stats)


def check_can_apply(final):
    """Raise UpdateError if Tibia is running; return False if that could not be checked."""
    running = is_tibia_running()
    if running:
        raise UpdateError("Tibia is running. Close it (including the launcher) and try again. "
                          "The result is ready in {}.".format(final))
    return running is not None


def apply(prepared, ask=confirm):
    """Step 5: copy the final folder into the client. `ask(question)` returns True to go on."""
    step("Applying to the client")
    if not check_can_apply(prepared.final):
        print("Could not check whether Tibia is running - make sure it is closed.")
    if not ask("Copy {} into {}?".format(prepared.final, prepared.client)):
        print("Nothing copied. The result is ready in {}".format(prepared.final))
        return False
    copy_into(prepared.final, prepared.client)
    print("Minimap updated! If anything looks wrong, restore it from {}".format(prepared.backup))
    return True


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Update your Tibia minimap from tibiamaps.io while keeping your own markers.")
    parser.add_argument("--minimap-dir", type=Path,
                        help="the client's minimap folder (default: detected for your OS: {})".format(
                            default_client_minimap_dir()))
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK_DIR,
                        help="where backups, the download and the result go (default: %(default)s)")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--url", default=DEFAULT_URL,
                        help="map package to download (default: %(default)s)")
    source.add_argument("--zip", type=Path,
                        help="use a minimap zip you already downloaded instead of downloading")
    parser.add_argument("--apply", action="store_true",
                        help="copy the result into the client (Tibia must be closed)")
    parser.add_argument("--yes", action="store_true",
                        help="with --apply, do not ask for confirmation")
    return parser.parse_args(argv)


def run(args):
    prepared = prepare(args.minimap_dir, args.work_dir, args.url, args.zip)
    if args.apply:
        apply(prepared, ask=(lambda question: True) if args.yes else confirm)
    else:
        step("Done!")
        print("Last step (with Tibia CLOSED): copy everything inside")
        print("  {}".format(prepared.final))
        print("into")
        print("  {}".format(prepared.client))
        print("replacing the existing files. Or run again with --apply to do it for you.")
        print("Your backup is in {}".format(prepared.backup))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = parse_args(argv)
    try:
        run(args)
    except UpdateError as error:
        print("\nERROR: {}".format(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
