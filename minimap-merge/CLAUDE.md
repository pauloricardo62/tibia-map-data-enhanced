# Tibia minimap merge

## Goal
Update the Tibia client minimap with the tibiamaps.io package while keeping every marker the player placed themselves.

## Rules
1. Always back up the client's minimap folder before changing anything (the script does this on every run).
2. Never write into the client folder unless `--apply` is given, and only after checking that Tibia is closed.
3. On duplicate markers (same x, y, z), the player's marker wins.
4. Standard library only, Python 3.10+ (oldest version tested in CI), and it must work on Windows, macOS and Linux: no environment variables or hard-coded user paths (derive everything from `Path.home()`).
5. Never commit personal data: `work/`, `*.bin`, `*.zip`, marker JSON exports (see `.gitignore`). Tests use synthetic data only.

## Layout
```text
minimap-merge/
├── minimap_merge_gui.py # tkinter window (same options as the CLI); PyInstaller entry point
├── update_minimap.py    # CLI + core: prepare() = backup → download → merge, apply() = copy into client
├── merge_markers.py     # merge two minimapmarkers.bin (first file wins)
├── tibia_markers.py     # minimapmarkers.bin <-> JSON (protobuf wire format, hand-decoded varints)
├── update-minimap.sh    # macOS/Linux CLI shortcut
├── build_exe.py         # PyInstaller build (requirements-build.txt); output in dist/
├── assets/              # icon.png (app icon), screenshot.png (README)
├── tests/               # unittest suite
└── work/                # generated, git-ignored: backups/, downloaded/, final/ (packaged app uses ~/TibiaMinimapMerge)
```

## Commands
```sh
python update_minimap.py [--apply] [--minimap-dir DIR] [--work-dir DIR] [--url URL | --zip FILE] [--yes]
python merge_markers.py MINE.bin NEW.bin OUT.bin
python tibia_markers.py decode minimapmarkers.bin markers.json
python tibia_markers.py encode markers.json minimapmarkers.bin
python minimap_merge_gui.py
python build_exe.py      # after: python -m pip install -r requirements-build.txt
python -m unittest discover -s tests -v
```

## Notes
- Releases: pushing a tag `minimap-merge-v*` runs `.github/workflows/minimap-merge-release.yml` (builds Windows/macOS/Linux apps and publishes a GitHub release).
- The GUI must keep every CLI option; any new CLI option needs a matching control in `minimap_merge_gui.py`.
- File format: https://tibiamaps.io/guides/minimap-file-format. The trailing `0x20` field is stored as `unknown` to keep decode + encode byte-identical; unknown icon ids round-trip as `unknown-N`.
- Decode + encode of real client and package files is byte-identical (markers sorted by z, x, y).
