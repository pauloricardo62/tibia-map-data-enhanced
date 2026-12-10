"""Build the standalone app with PyInstaller.

  python -m pip install -r requirements-build.txt
  python build_exe.py

Output (in dist/):
  Windows: TibiaMinimapMerge.exe
  macOS:   TibiaMinimapMerge.app
  Linux:   TibiaMinimapMerge
PyInstaller does not cross-compile: build on the OS you want the app for.
"""

import platform
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "TibiaMinimapMerge"
ICON_PNG = HERE / "assets" / "icon.png"
BUILD = HERE / "build"
ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def make_icon():
    """Icon for the executable, made from assets/icon.png (multi-size .ico on Windows)."""
    from PIL import Image

    BUILD.mkdir(exist_ok=True)
    image = Image.open(ICON_PNG).convert("RGBA")
    system = platform.system()
    if system == "Windows":
        target = BUILD / "icon.ico"
        image.save(target, sizes=ICON_SIZES)
        return target
    if system == "Darwin":
        return ICON_PNG  # PyInstaller converts it to .icns (needs Pillow)
    return None  # Linux executables have no embedded icon


def main():
    import PyInstaller.__main__

    data_sep = ";" if platform.system() == "Windows" else ":"
    args = [
        str(HERE / "minimap_merge_gui.py"),
        "--name", NAME,
        "--onefile",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--add-data", "{}{}assets".format(ICON_PNG, data_sep),
        "--distpath", str(HERE / "dist"),
        "--workpath", str(BUILD / "pyinstaller"),
        "--specpath", str(BUILD),
    ]
    icon = make_icon()
    if icon:
        args += ["--icon", str(icon)]
    PyInstaller.__main__.run(args)
    print("\nBuilt:", next((HERE / "dist").glob(NAME + "*")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
