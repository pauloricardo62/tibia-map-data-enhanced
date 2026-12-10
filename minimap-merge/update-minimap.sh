#!/bin/sh
# macOS / Linux launcher: ./update-minimap.sh [options]
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
	exec python3 update_minimap.py "$@"
fi
exec python update_minimap.py "$@"
