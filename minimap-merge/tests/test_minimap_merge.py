"""Tests for the minimap marker merge tool. Uses only synthetic data.

Run from the minimap-merge folder:
  python -m unittest discover -s tests -v
"""

import contextlib
import io
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import merge_markers  # noqa: E402
import tibia_markers  # noqa: E402
import update_minimap  # noqa: E402


def marker(x, y, z, description="", icon="checkmark", **extra):
    item = {"description": description, "icon": icon, "x": x, "y": y, "z": z}
    item.update(extra)
    return item


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


class VarintTests(unittest.TestCase):
    def test_round_trip(self):
        for value in (0, 1, 127, 128, 300, 32000, 2 ** 32, 2 ** 63):
            encoded = tibia_markers.write_varint(value)
            decoded, end = tibia_markers.read_varint(encoded, 0)
            self.assertEqual(decoded, value)
            self.assertEqual(end, len(encoded))

    def test_truncated(self):
        with self.assertRaises(ValueError):
            tibia_markers.read_varint(b"\x80", 0)


class MarkerFormatTests(unittest.TestCase):
    def test_round_trip(self):
        markers = [
            marker(32369, 32241, 7, "Thais temple", "cross"),
            marker(32000, 31000, 8, "Café ação ☠", "skull"),
            marker(33000, 32000, 6, "", "$", unknown=1700000000),
            marker(32100, 32100, 7, "odd icon", "unknown-42"),
        ]
        data = tibia_markers.markers_to_bytes(markers)
        decoded = tibia_markers.decode_markers(data)
        self.assertEqual(sorted(decoded, key=lambda m: (m["z"], m["x"], m["y"])),
                         sorted(markers, key=lambda m: (m["z"], m["x"], m["y"])))
        self.assertEqual(tibia_markers.markers_to_bytes(decoded), data)

    def test_exact_duplicates_removed(self):
        data = tibia_markers.markers_to_bytes([marker(1, 2, 7, "A"), marker(1, 2, 7, "a")])
        self.assertEqual(len(tibia_markers.decode_markers(data)), 1)

    def test_description_too_long(self):
        with self.assertRaises(ValueError):
            tibia_markers.markers_to_bytes([marker(1, 1, 7, "x" * 101)])

    def test_corrupt_file(self):
        with self.assertRaises(ValueError):
            tibia_markers.decode_markers(b"\x0B\x00")

    def test_missing_file_is_empty(self):
        self.assertEqual(tibia_markers.parse_markers(Path("does-not-exist.bin")), [])

    def test_cli_json_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            original = [marker(10, 20, 7, "home", "flag")]
            tibia_markers.write_markers(original, tmp / "a.bin")
            with quiet():
                tibia_markers.main(["decode", str(tmp / "a.bin"), str(tmp / "a.json")])
                tibia_markers.main(["encode", str(tmp / "a.json"), str(tmp / "b.bin")])
            self.assertEqual((tmp / "a.bin").read_bytes(), (tmp / "b.bin").read_bytes())


class MergeTests(unittest.TestCase):
    def test_mine_wins_on_same_tile(self):
        mine = [marker(1, 1, 7, "my note", "star")]
        new = [marker(1, 1, 7, "their note", "flag"), marker(2, 2, 7, "new spot")]
        merged = merge_markers.merge_marker_lists(mine, new)
        self.assertEqual(len(merged), 2)
        self.assertIn(mine[0], merged)
        self.assertNotIn(new[0], merged)

    def test_same_xy_other_floor_kept(self):
        merged = merge_markers.merge_marker_lists([marker(1, 1, 7)], [marker(1, 1, 8)])
        self.assertEqual(len(merged), 2)

    def test_files_and_missing_mine(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            tibia_markers.write_markers([marker(5, 5, 7, "x")], tmp / "new.bin")
            with quiet():
                stats = merge_markers.merge_markers(tmp / "nope.bin", tmp / "new.bin",
                                                    tmp / "out" / "merged.bin")
            self.assertEqual(stats, {"mine": 0, "new": 1, "duplicates": 0, "total": 1})
            self.assertEqual(len(tibia_markers.parse_markers(tmp / "out" / "merged.bin")), 1)


class ClientPathTests(unittest.TestCase):
    def test_paths_per_os(self):
        home = Path("home")
        self.assertEqual(update_minimap.default_client_minimap_dir("Windows", home),
                         home / "AppData/Local/Tibia/packages/Tibia/minimap")
        self.assertEqual(
            update_minimap.default_client_minimap_dir("Darwin", home),
            home / "Library/Application Support/CipSoft GmbH/Tibia/packages/Tibia.app"
                   "/Contents/Resources/minimap")
        self.assertEqual(update_minimap.default_client_minimap_dir("Linux", home),
                         home / ".local/share/CipSoft GmbH/Tibia/packages/Tibia/minimap")


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.client = self.tmp / "client" / "minimap"
        self.client.mkdir(parents=True)
        (self.client / "Minimap_Color_31744_30976_7.png").write_bytes(b"old tile")
        (self.client / "extra-client-file.txt").write_text("keep me")
        self.mine = [marker(1, 1, 7, "my note", "star"), marker(9, 9, 7, "only mine")]
        tibia_markers.write_markers(self.mine, self.client / "minimapmarkers.bin")

        self.new = [marker(1, 1, 7, "their note"), marker(3, 3, 7, "only theirs")]
        package = self.tmp / "package"
        package.mkdir()
        (package / "Minimap_Color_31744_30976_7.png").write_bytes(b"new tile")
        tibia_markers.write_markers(self.new, package / "minimapmarkers.bin")
        self.zip = self.tmp / "minimap.zip"
        with zipfile.ZipFile(self.zip, "w") as archive:
            for item in package.iterdir():
                archive.write(item, "minimap/" + item.name)  # with a top folder, like the real zip

        self.work = self.tmp / "work"

    def tearDown(self):
        self._tmp.cleanup()

    def run_tool(self, *extra):
        argv = ["--minimap-dir", str(self.client), "--work-dir", str(self.work),
                "--zip", str(self.zip)] + list(extra)
        with quiet(), contextlib.redirect_stderr(io.StringIO()):
            return update_minimap.main(argv)

    def descriptions(self, path):
        return {(m["x"], m["y"], m["z"]): m["description"] for m in tibia_markers.parse_markers(path)}

    def test_prepare_only_leaves_client_untouched(self):
        before = (self.client / "minimapmarkers.bin").read_bytes()
        self.assertEqual(self.run_tool(), 0)

        final = self.work / "final"
        self.assertEqual((final / "Minimap_Color_31744_30976_7.png").read_bytes(), b"new tile")
        self.assertEqual(self.descriptions(final / "minimapmarkers.bin"), {
            (1, 1, 7): "my note", (3, 3, 7): "only theirs", (9, 9, 7): "only mine"})
        self.assertEqual((self.client / "minimapmarkers.bin").read_bytes(), before)
        backups = list((self.work / "backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "minimapmarkers.bin").read_bytes(), before)

    def test_apply_copies_into_client(self):
        with mock.patch.object(update_minimap, "is_tibia_running", return_value=False):
            self.assertEqual(self.run_tool("--apply", "--yes"), 0)
        self.assertEqual((self.client / "Minimap_Color_31744_30976_7.png").read_bytes(), b"new tile")
        self.assertEqual(len(self.descriptions(self.client / "minimapmarkers.bin")), 3)
        self.assertEqual((self.client / "extra-client-file.txt").read_text(), "keep me")

    def test_apply_refuses_while_tibia_runs(self):
        before = (self.client / "minimapmarkers.bin").read_bytes()
        with mock.patch.object(update_minimap, "is_tibia_running", return_value=True):
            self.assertEqual(self.run_tool("--apply", "--yes"), 1)
        self.assertEqual((self.client / "minimapmarkers.bin").read_bytes(), before)

    def test_apply_declined(self):
        before = (self.client / "minimapmarkers.bin").read_bytes()
        with mock.patch.object(update_minimap, "is_tibia_running", return_value=False), \
                mock.patch("builtins.input", return_value="n"):
            self.assertEqual(self.run_tool("--apply"), 0)
        self.assertEqual((self.client / "minimapmarkers.bin").read_bytes(), before)

    def test_client_without_markers(self):
        (self.client / "minimapmarkers.bin").unlink()
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(len(self.descriptions(self.work / "final" / "minimapmarkers.bin")), 2)

    def test_missing_client_folder(self):
        self.client = self.tmp / "nowhere"
        self.assertEqual(self.run_tool(), 1)

    def test_rejects_unsafe_zip(self):
        with zipfile.ZipFile(self.zip, "w") as archive:
            archive.writestr("../evil.txt", "nope")
        self.assertEqual(self.run_tool(), 1)
        self.assertFalse((self.work / "evil.txt").exists())

    def test_prepare_and_apply_api(self):
        with quiet():
            prepared = update_minimap.prepare(self.client, self.work, zip_path=self.zip)
        self.assertEqual(prepared.stats["total"], 3)
        self.assertTrue(prepared.backup.is_dir())
        with mock.patch.object(update_minimap, "is_tibia_running", return_value=None), quiet():
            self.assertTrue(update_minimap.apply(prepared, ask=lambda question: True))
        self.assertEqual((self.client / "Minimap_Color_31744_30976_7.png").read_bytes(), b"new tile")

    def test_gui_full_flow(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as error:  # no display (e.g. headless CI) or no tkinter
            self.skipTest("no GUI available: {}".format(error))
        import minimap_merge_gui as gui

        root.withdraw()
        try:
            app = gui.App(root)
            app.minimap_dir.set(str(self.client))
            app.work_dir.set(str(self.work))
            app.zip_path.set(str(self.zip))
            app.source.set("zip")
            messages = []
            with mock.patch.object(gui.messagebox, "askyesno", return_value=True), \
                    mock.patch.object(gui.messagebox, "showinfo",
                                      side_effect=lambda *args: messages.append(args[1])), \
                    mock.patch.object(gui.messagebox, "showerror",
                                      side_effect=lambda *args: messages.append("ERROR " + args[1])), \
                    mock.patch.object(update_minimap, "is_tibia_running", return_value=False):
                app._start_update()
                deadline = time.time() + 30
                while not messages and time.time() < deadline:
                    root.update()
                    time.sleep(0.02)
            self.assertTrue(messages and messages[0].startswith("Done!"), messages)
            self.assertEqual(len(self.descriptions(self.client / "minimapmarkers.bin")), 3)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
