# Tibia minimap merge

Update your Tibia minimap with the fully explored map from [tibiamaps.io](https://tibiamaps.io/) **without losing your own map markers**.

Installing the official map package normally means replacing `minimapmarkers.bin`, which wipes every marker you placed yourself. This tool merges the two instead:

- you get all the new map tiles and all the markers from tibiamaps.io;
- you keep every marker you made;
- if you and the package both have a marker on the same tile (same x, y and floor), **yours is kept**.

It works on Windows, macOS and Linux, as a simple app (no install needed) or as a Python script.

![The Tibia Minimap Merge window](assets/screenshot.png)

## Quick start: the app

1. Download the app from the **[latest release](https://github.com/pauloricardo62/tibia-map-data-enhanced/releases/latest)**:
   - **Windows:** `TibiaMinimapMerge.exe`
   - **macOS:** `TibiaMinimapMerge-macOS.zip`. Unzip it to get `TibiaMinimapMerge.app`.
   - **Linux:** `TibiaMinimapMerge-linux`. Make it executable with `chmod +x TibiaMinimapMerge-linux`.
2. **Close Tibia**, including the launcher.
3. Open the app and click **Update minimap**.
4. When it asks, confirm the copy into Tibia. Then open Tibia: you have the new map and your markers.

The first time you open it, your system may warn you because the app is not signed:

- **Windows SmartScreen** ("Windows protected your PC"): click **More info**, then **Run anyway**.
- **macOS** ("cannot be opened because the developer cannot be verified"): right-click the app, choose **Open**, then **Open** again.

The app is built automatically from the code in this folder by GitHub Actions (see `.github/workflows/minimap-merge-release.yml`).

### App options

Every option in the window matches a command-line option:

| In the app | Command line | What it does |
|------------|--------------|--------------|
| Tibia minimap folder | `--minimap-dir` | Detected automatically. Next to it the app shows **Found** or **Folder not found**. |
| Work folder | `--work-dir` | Where backups, the download and the result are kept. The app uses `TibiaMinimapMerge` in your user folder. |
| Download the latest map | `--url` | The default. Downloads from tibiamaps.io. |
| Use a zip file I downloaded | `--zip` | Uses a zip you already have, for example from [tibiamaps.io/downloads](https://tibiamaps.io/downloads). |
| Copy into Tibia when ready | `--apply` | Copies the result into Tibia after preparing it. It refuses while Tibia is running. |
| Ask me before copying | opposite of `--yes` | Shows a confirmation before copying. |

If you untick **Copy into Tibia when ready**, the app only prepares the result. You can click **Copy into Tibia** later, after closing the game, without downloading again. **Open Tibia minimap folder** and **Open work folder** open those folders in your file manager.

## Command line (Python)

### Requirements

- **Python 3.10 or newer.**
  - Windows: install it from [python.org](https://www.python.org/downloads/) or the Microsoft Store. In the python.org installer, tick **"Add python.exe to PATH"**.
  - macOS: install it from [python.org](https://www.python.org/downloads/) or with `brew install python`.
  - Linux: it is usually already installed (`python3 --version`).
- The Tibia client must have been opened at least once, so that its minimap folder exists.

### Install

Get the files, using either option:

- **Download:** on the repository page, click **Code → Download ZIP**, unzip it anywhere and open the `minimap-merge` folder.
- **Git:**
  ```sh
  git clone https://github.com/pauloricardo62/tibia-map-data-enhanced.git
  cd tibia-map-data-enhanced/minimap-merge
  ```

There is nothing else to install. Use `python` on Windows and `python3` on macOS and Linux.

### Usage

1. **Close Tibia.**
2. Run one of these:
   - `python update_minimap.py --apply` prepares everything, checks that Tibia is closed, asks, and then copies into the game.
   - `python update_minimap.py` only prepares the result in `work/final/`, so you can copy it yourself (see [Where Tibia keeps the minimap](#where-tibia-keeps-the-minimap)).
   - `python minimap_merge_gui.py` opens the same window as the app.
   - On macOS and Linux, `./update-minimap.sh` is a shortcut for `python3 update_minimap.py` and accepts the same options.
3. Open Tibia. Your markers and the new map are both there.

### What it does, step by step

| Step | What happens | Where |
|------|--------------|-------|
| 1 | Backs up your current minimap folder, markers included. Every run makes a new backup. | `work/backups/minimap-YYYYMMDD-HHMMSS/` |
| 2 | Downloads the latest `minimap-with-markers.zip` from tibiamaps.io and extracts it. | `work/downloaded/` |
| 3 | Copies the new map tiles into the result folder. | `work/final/` |
| 4 | Merges your `minimapmarkers.bin` with the downloaded one, keeping yours on duplicates. | `work/final/minimapmarkers.bin` |
| 5 | **Only with `--apply` (or **Copy into Tibia** in the app):** copies `work/final/` into the client. Files are overwritten, never deleted. | your Tibia minimap folder |

Without `--apply`, nothing is written to the Tibia folder. In the app, the work folder is `TibiaMinimapMerge` in your user folder instead of `minimap-merge/work/`.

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
| `--work-dir DIR` | Where the backups, the download and the result go. Default: `minimap-merge/work/`. In the app: `TibiaMinimapMerge` in your user folder. |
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

Close Tibia, then copy the contents of the backup you want (`backups/minimap-YYYYMMDD-HHMMSS/` inside the work folder; the app's **Open work folder** button takes you there) back into the minimap folder, replacing the files. Backups are never deleted automatically. Remove old ones yourself when you no longer need them.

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
| `Tibia minimap folder not found` | Open Tibia once and close it, or choose the folder in the app (or use `--minimap-dir`). |
| "Windows protected your PC" | The app isn't signed. Click **More info**, then **Run anyway**. |
| `Tibia is running` | Close the game, including the launcher. In the app, click **Copy into Tibia**. On the command line, run again. |
| `'python' is not recognized` (Windows) | Use the app, or reinstall Python with "Add python.exe to PATH" ticked, or run `py update_minimap.py`. |
| `CERTIFICATE_VERIFY_FAILED` (macOS) | Run **Install Certificates.command** from your Python folder in Applications. |
| `permission denied: ./update-minimap.sh` | Run `chmod +x update-minimap.sh` once, or use `python3 update_minimap.py`. |
| No internet, or download blocked | Download the zip in your browser from [tibiamaps.io/downloads](https://tibiamaps.io/downloads) and use `--zip path/to/minimap-with-markers.zip`. |

## Development

The tool itself uses only the Python standard library (tkinter for the window). Run the tests from this folder with:

```sh
python -m unittest discover -s tests -v
```

| File | Purpose |
|------|---------|
| `minimap_merge_gui.py` | The window (tkinter). It is also the entry point of the packaged app. |
| `update_minimap.py` | Command line and core logic: backup, download, merge, apply. |
| `merge_markers.py` | Merges two `minimapmarkers.bin` files. |
| `tibia_markers.py` | Reads and writes `minimapmarkers.bin`, with JSON conversion. |
| `update-minimap.sh` | macOS and Linux shortcut for the command line. |
| `build_exe.py`, `requirements-build.txt` | Build the standalone app with PyInstaller. |
| `assets/` | App icon and screenshot. |
| `tests/` | Unit, end-to-end and GUI tests that use only synthetic data. |

### Building the app yourself

```sh
python -m pip install -r requirements-build.txt
python build_exe.py
```

The app is written to `dist/`. PyInstaller can't cross-compile, so build on the OS you want the app for.

To publish a release, push a tag such as `minimap-merge-v1.0.0`. The **Minimap merge release** workflow then builds Windows, macOS and Linux versions and attaches them to a GitHub release.

## Credits and license

The map data and file-format documentation come from [tibiamaps.io](https://tibiamaps.io/) and [tibiamaps/tibia-map-data](https://github.com/tibiamaps/tibia-map-data). The marker parser is a Python port of [tibiamaps/tibia-maps-script](https://github.com/tibiamaps/tibia-maps-script). This tool is released under the MIT license, like the rest of this repository (see [`LICENSE-MIT.txt`](../LICENSE-MIT.txt)).

Tibia is a trademark of CipSoft GmbH. This project is not affiliated with CipSoft.
