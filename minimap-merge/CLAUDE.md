# Tibia minimap merge

## Goal
Update the Tibia client minimap with the tibiamaps.io package while keeping every marker the player placed themselves.

## Rules
1. Always back up the client's minimap folder before changing anything (the script does this on every run).
2. Never write into the client folder unless `--apply` is given, and only after checking that Tibia is closed.
3. On duplicate markers (same x, y, z), the player's marker wins.
4. Standard library only, Python 3.8+, and it must work on Windows, macOS and Linux: no environment variables or hard-coded user paths (derive everything from `Path.home()`).
5. Never commit personal data: `work/`, `*.bin`, `*.zip`, marker JSON exports (see `.gitignore`). Tests use synthetic data only.

## Layout
```text
minimap-merge/
├── update_minimap.py    # end-to-end: backup → download → merge → (optional) apply
├── merge_markers.py     # merge two minimapmarkers.bin (first file wins)
├── tibia_markers.py     # minimapmarkers.bin <-> JSON (protobuf wire format, hand-decoded varints)
├── update-minimap.bat / update-minimap.sh   # launchers
├── tests/               # unittest suite
└── work/                # generated, git-ignored: backups/, downloaded/, final/
```

## Commands
```sh
python update_minimap.py [--apply] [--minimap-dir DIR] [--work-dir DIR] [--url URL | --zip FILE] [--yes]
python merge_markers.py MINE.bin NEW.bin OUT.bin
python tibia_markers.py decode minimapmarkers.bin markers.json
python tibia_markers.py encode markers.json minimapmarkers.bin
python -m unittest discover -s tests -v
```

## Notes
- File format: https://tibiamaps.io/guides/minimap-file-format. The trailing `0x20` field is stored as `unknown` to keep decode + encode byte-identical; unknown icon ids round-trip as `unknown-N`.
- Decode + encode of real client and package files is byte-identical (markers sorted by z, x, y).
