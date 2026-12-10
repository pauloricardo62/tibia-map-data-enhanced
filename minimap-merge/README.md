# Tibia minimap merge

Update your Tibia minimap with the fully explored map from [tibiamaps.io](https://tibiamaps.io/) **without losing your own map markers**.

Installing the official map package normally means replacing `minimapmarkers.bin`, which wipes every marker you placed yourself. This tool merges the two instead:

- you get all the new map tiles and all the markers from tibiamaps.io;
- you keep every marker you made;
- if you and the package both have a marker on the same tile (same x, y and floor), **yours is kept**.

It is a small Python script with no extra packages. It works on Windows, macOS and Linux.

## Requirements

- **Python 3.8 or newer.**
  - Windows: install it from [python.org](https://www.python.org/downloads/) or the Microsoft Store. In the python.org installer, tick **"Add python.exe to PATH"**.
  - macOS: install it from [python.org](https://www.python.org/downloads/) or with `brew install python`.
  - Linux: it is usually already installed (`python3 --version`).
- The Tibia client must have been opened at least once, so that its minimap folder exists.

## Install

Get the files, using either option:

- **Download:** on the repository page, click **Code → Download ZIP**, unzip it anywhere and open the `minimap-merge` folder.
- **Git:**
  ```sh
  git clone https://github.com/pauloricardo62/tibia-map-data-enhanced.git
  cd tibia-map-data-enhanced/minimap-merge
  ```

There is nothing else to install.

## Usage

### Quick start

1. **Close Tibia.**
2. Run the updater:
   - **Windows:** double-click `update-minimap.bat`.
   - **macOS / Linux:** in a terminal, run `./update-minimap.sh` from the `minimap-merge` folder.
   - **Any OS:** `python update_minimap.py`, or `python3 update_minimap.py` on macOS and Linux.
3. Copy the result into the game. Either:
   - run it again with `--apply` (for example `python update_minimap.py --apply`, or `update-minimap.bat --apply` from a terminal), which does the copy for you after checking that Tibia is closed; or
   - copy everything inside `minimap-merge/work/final/` into your Tibia minimap folder yourself, replacing the existing files (see [Where Tibia keeps the minimap](#where-tibia-keeps-the-minimap)).
4. Open Tibia. Your markers and the new map are both there.

### What the script does

| Step | What happens | Where |
|------|--------------|-------|
| 1 | Backs up your current minimap folder, markers included. Every run makes a new backup. | `work/backups/minimap-YYYYMMDD-HHMMSS/` |
| 2 | Downloads the latest `minimap-with-markers.zip` from tibiamaps.io and extracts it. | `work/downloaded/` |
| 3 | Copies the new map tiles into the result folder. | `work/final/` |
| 4 | Merges your `minimapmarkers.bin` with the downloaded one, keeping yours on duplicates. | `work/final/minimapmarkers.bin` |
| 5 | **Only with `--apply`:** copies `work/final/` into the client. Files are overwritten, never deleted. | your Tibia minimap folder |

Without `--apply`, the script never writes to the Tibia folder.

Example output:

```text
=== 4/4 Merging markers (yours take priority) ===
yours: 6731 | downloaded: 6567 | duplicates (yours kept): 6379
6919 markers written to .../work/final/minimapmarkers.bin
```

### Options

```text
python update_minimap.py [--minimap-dir DIR] [--work-dir DIR] [--url URL | --zip FILE] [--apply] [--yes]
```

| Option | Meaning |
|--------|---------|
| `--minimap-dir DIR` | Your Tibia minimap folder, if it isn't in the default place. |
| `--work-dir DIR` | Where the backups, the download and the result go. Default: `minimap-merge/work/`. |
| `--url URL` | Download a different package. Default: `https://tibiamaps.github.io/tibia-map-data/minimap-with-markers.zip`. |
| `--zip FILE` | Use a minimap zip you already downloaded, for example from [tibiamaps.io/downloads](https://tibiamaps.io/downloads), instead of downloading one. |
| `--apply` | Copy the result into the client. It refuses if Tibia is running, and asks before copying. |
| `--yes` | With `--apply`, don't ask for confirmation. |

## Where Tibia keeps the minimap

| OS | Folder |
|----|--------|
| Windows | `C:\Users\<you>\AppData\Local\Tibia\packages\Tibia\minimap` |
| macOS | `~/Library/Application Support/CipSoft GmbH/Tibia/packages/Tibia.app/Contents/Resources/minimap` |
| Linux | `~/.local/share/CipSoft GmbH/Tibia/packages/Tibia/minimap` |

On Windows you can paste `%LOCALAPPDATA%\Tibia\packages\Tibia\minimap` into the File Explorer address bar to open it. If you installed Tibia somewhere else, point the script at the right folder with `--minimap-dir`.

## Restoring a backup

Close Tibia, then copy the contents of the backup you want (`work/backups/minimap-YYYYMMDD-HHMMSS/`) back into the minimap folder, replacing the files. Backups are never deleted automatically. Remove old ones yourself when you no longer need them.

## Extra tools

**Merge two marker files directly.** The first file wins on duplicates:

```sh
python merge_markers.py my-minimapmarkers.bin new-minimapmarkers.bin merged-minimapmarkers.bin
```

**Read or edit markers as JSON:**

```sh
python tibia_markers.py decode minimapmarkers.bin markers.json
# edit markers.json in any text editor
python tibia_markers.py encode markers.json minimapmarkers.bin
```

Each marker looks like `{"description": "Thais temple", "icon": "cross", "x": 32369, "y": 32241, "z": 7}`. The icon names are `checkmark`, `?`, `!`, `star`, `crossmark`, `cross`, `mouth`, `spear`, `sword`, `flag`, `lock`, `bag`, `skull`, `$`, `red up`, `red down`, `red right`, `red left`, `up` and `down`. Descriptions can be up to 100 characters.

## How duplicates are handled

- Two markers count as the same when they are on the same tile, meaning the same `x`, `y` and `z` (floor). When that happens, your marker is kept and the downloaded one is dropped, even if the icon or text is different.
- Markers on the same `x`/`y` but on different floors are both kept.
- Markers that are exact duplicates within one file (same tile, icon and text, ignoring case) are collapsed into one.

The file format is documented at [tibiamaps.io/guides/minimap-file-format](https://tibiamaps.io/guides/minimap-file-format). Decoding and then re-encoding a real client file gives back the exact same bytes.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Tibia minimap folder not found` | Open Tibia once and close it, or pass the folder with `--minimap-dir`. |
| `Tibia is running` with `--apply` | Close the game, including the launcher, and run again. The result in `work/final/` is already built. |
| `'python' is not recognized` (Windows) | Reinstall Python with "Add python.exe to PATH" ticked, or run `py update_minimap.py`. |
| `CERTIFICATE_VERIFY_FAILED` (macOS) | Run **Install Certificates.command** from your Python folder in Applications. |
| `permission denied: ./update-minimap.sh` | Run `chmod +x update-minimap.sh` once, or use `python3 update_minimap.py`. |
| No internet, or download blocked | Download the zip in your browser from [tibiamaps.io/downloads](https://tibiamaps.io/downloads) and use `--zip path/to/minimap-with-markers.zip`. |

## Development

The code uses only the Python standard library. Run the tests from this folder with:

```sh
python -m unittest discover -s tests -v
```

| File | Purpose |
|------|---------|
| `update_minimap.py` | End-to-end updater: backup, download, merge, optional apply. |
| `merge_markers.py` | Merges two `minimapmarkers.bin` files. |
| `tibia_markers.py` | Reads and writes `minimapmarkers.bin`, with JSON conversion. |
| `update-minimap.bat` / `update-minimap.sh` | One-click launchers. |
| `tests/` | Unit and end-to-end tests that use only synthetic data. |

## Credits and license

The map data and file-format documentation come from [tibiamaps.io](https://tibiamaps.io/) and [tibiamaps/tibia-map-data](https://github.com/tibiamaps/tibia-map-data). The marker parser is a Python port of [tibiamaps/tibia-maps-script](https://github.com/tibiamaps/tibia-maps-script). This tool is released under the MIT license, like the rest of this repository (see [`LICENSE-MIT.txt`](../LICENSE-MIT.txt)).

Tibia is a trademark of CipSoft GmbH. This project is not affiliated with CipSoft.
