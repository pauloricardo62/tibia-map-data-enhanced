"""Window version of update_minimap.py (tkinter), also used to build the .exe.

Same options as the command line:
  Tibia minimap folder  = --minimap-dir
  Work folder           = --work-dir
  Download / zip file   = --url / --zip
  Apply automatically   = --apply
  Ask before copying    = the opposite of --yes

Run with: python minimap_merge_gui.py
"""

import contextlib
import os
import platform
import queue
import subprocess
import sys
import threading
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import update_minimap as core

APP_NAME = "Tibia Minimap Merge"


def resource_path(relative):
    """Path to a bundled file, both when running as a script and inside PyInstaller."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def open_folder(path):
    path = str(path)
    if platform.system() == "Windows":
        os.startfile(path)  # noqa: S606 - opens Explorer on a folder we created
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


class QueueWriter:
    """File-like object that forwards print() output to the GUI thread."""

    def __init__(self, target):
        self.target = target

    def write(self, text):
        if text:
            self.target.put(("log", text))
        return len(text)

    def flush(self):
        pass


class App:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.prepared = None
        self.busy = False

        root.title(APP_NAME)
        root.minsize(640, 520)
        self._set_icon()

        self.minimap_dir = tk.StringVar(value=str(core.default_client_minimap_dir()))
        self.work_dir = tk.StringVar(value=str(core.default_work_dir()))
        self.source = tk.StringVar(value="download")
        self.url = tk.StringVar(value=core.DEFAULT_URL)
        self.zip_path = tk.StringVar()
        self.apply_after = tk.BooleanVar(value=True)
        self.ask_first = tk.BooleanVar(value=True)

        self._build()
        self.minimap_dir.trace_add("write", lambda *_: self._check_minimap_dir())
        self.source.trace_add("write", lambda *_: self._toggle_source())
        self._check_minimap_dir()
        self._toggle_source()
        self.root.after(100, self._poll_events)

    # ---------- layout ----------
    def _set_icon(self):
        icon = resource_path("assets/icon.png")
        if icon.is_file():
            try:
                self._icon_image = tk.PhotoImage(file=str(icon))
                self.root.iconphoto(True, self._icon_image)
            except tk.TclError:
                pass

    def _build(self):
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)
        main.columnconfigure(1, weight=1)

        title = ttk.Label(main, text=APP_NAME, font=("TkDefaultFont", 14, "bold"))
        title.grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(main, text="Updates your Tibia minimap with tibiamaps.io and keeps your own markers.\n"
                             "Your markers win when both have one on the same spot.",
                  foreground="#555").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 10))

        row = 2
        ttk.Label(main, text="Tibia minimap folder:").grid(row=row, column=0, sticky="w")
        ttk.Entry(main, textvariable=self.minimap_dir).grid(row=row, column=1, sticky="ew", padx=6)
        ttk.Button(main, text="Browse...", command=self._browse_minimap).grid(row=row, column=2)
        row += 1
        self.minimap_status = ttk.Label(main, text="")
        self.minimap_status.grid(row=row, column=1, sticky="w", padx=6, pady=(0, 6))

        row += 1
        ttk.Label(main, text="Work folder:").grid(row=row, column=0, sticky="w")
        ttk.Entry(main, textvariable=self.work_dir).grid(row=row, column=1, sticky="ew", padx=6)
        ttk.Button(main, text="Browse...", command=self._browse_work).grid(row=row, column=2)
        row += 1
        ttk.Label(main, text="Backups, the download and the result are kept here.",
                  foreground="#555").grid(row=row, column=1, sticky="w", padx=6, pady=(0, 6))

        row += 1
        source = ttk.LabelFrame(main, text="Map source", padding=8)
        source.grid(row=row, column=0, columnspan=3, sticky="ew", pady=4)
        source.columnconfigure(1, weight=1)
        ttk.Radiobutton(source, text="Download the latest map:", value="download",
                        variable=self.source).grid(row=0, column=0, sticky="w")
        self.url_entry = ttk.Entry(source, textvariable=self.url)
        self.url_entry.grid(row=0, column=1, columnspan=2, sticky="ew", padx=6)
        ttk.Radiobutton(source, text="Use a zip file I downloaded:", value="zip",
                        variable=self.source).grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.zip_entry = ttk.Entry(source, textvariable=self.zip_path)
        self.zip_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=(4, 0))
        self.zip_button = ttk.Button(source, text="Browse...", command=self._browse_zip)
        self.zip_button.grid(row=1, column=2, pady=(4, 0))

        row += 1
        options = ttk.Frame(main)
        options.grid(row=row, column=0, columnspan=3, sticky="w", pady=(6, 4))
        ttk.Checkbutton(options, text="Copy into Tibia when ready (Tibia must be closed)",
                        variable=self.apply_after).pack(anchor="w")
        ttk.Checkbutton(options, text="Ask me before copying",
                        variable=self.ask_first).pack(anchor="w")

        row += 1
        buttons = ttk.Frame(main)
        buttons.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(6, 6))
        self.update_button = ttk.Button(buttons, text="Update minimap", command=self._start_update)
        self.update_button.pack(side="left")
        self.apply_button = ttk.Button(buttons, text="Copy into Tibia", command=self._start_apply,
                                       state="disabled")
        self.apply_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="Open work folder",
                   command=lambda: self._open(self.work_dir.get())).pack(side="right")
        ttk.Button(buttons, text="Open Tibia minimap folder",
                   command=lambda: self._open(self.minimap_dir.get())).pack(side="right", padx=6)

        row += 1
        self.progress = ttk.Progressbar(main, mode="determinate")
        self.progress.grid(row=row, column=0, columnspan=3, sticky="ew")

        row += 1
        main.rowconfigure(row, weight=1)
        self.log = ScrolledText(main, height=12, state="disabled", wrap="word",
                                font=("TkFixedFont", 9))
        self.log.grid(row=row, column=0, columnspan=3, sticky="nsew", pady=(6, 0))

    # ---------- small helpers ----------
    def _check_minimap_dir(self):
        path = Path(self.minimap_dir.get()).expanduser()
        if path.is_dir():
            has_markers = (path / core.MARKERS_FILE).is_file()
            text = "Found" + (" (with your markers)" if has_markers else " (no markers yet)")
            self.minimap_status.configure(text=text, foreground="#2e7d32")
        else:
            self.minimap_status.configure(
                text="Folder not found - open Tibia once, or choose the folder",
                foreground="#c62828")

    def _toggle_source(self):
        use_zip = self.source.get() == "zip"
        self.url_entry.configure(state="disabled" if use_zip else "normal")
        self.zip_entry.configure(state="normal" if use_zip else "disabled")
        self.zip_button.configure(state="normal" if use_zip else "disabled")

    def _browse_minimap(self):
        folder = filedialog.askdirectory(title="Choose the Tibia minimap folder",
                                         initialdir=self.minimap_dir.get() or str(Path.home()))
        if folder:
            self.minimap_dir.set(folder)

    def _browse_work(self):
        folder = filedialog.askdirectory(title="Choose a work folder", initialdir=str(Path.home()))
        if folder:
            self.work_dir.set(folder)

    def _browse_zip(self):
        path = filedialog.askopenfilename(title="Choose a minimap zip",
                                          filetypes=[("Zip files", "*.zip"), ("All files", "*.*")])
        if path:
            self.zip_path.set(path)
            self.source.set("zip")

    def _open(self, folder):
        path = Path(folder).expanduser()
        if not path.is_dir():
            messagebox.showinfo(APP_NAME, "This folder does not exist yet:\n{}".format(path))
            return
        open_folder(path)

    def _append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _set_busy(self, busy):
        self.busy = busy
        self.update_button.configure(state="disabled" if busy else "normal")
        self.apply_button.configure(
            state="normal" if (not busy and self.prepared) else "disabled")
        if busy:
            self.progress.configure(mode="indeterminate")
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.configure(mode="determinate", value=0)  # empty bar when idle

    # ---------- background work ----------
    def _run_in_background(self, job, on_done):
        """Run job() in a thread with print() going to the log; on_done(result) in the GUI thread."""
        self._set_busy(True)

        def worker():
            writer = QueueWriter(self.events)
            try:
                with contextlib.redirect_stdout(writer), contextlib.redirect_stderr(writer):
                    result = job()
                self.events.put(("done", on_done, result))
            except core.UpdateError as error:
                self.events.put(("error", str(error)))
            except Exception:  # unexpected: show the details so users can report them
                self.events.put(("log", traceback.format_exc()))
                self.events.put(("error", "Unexpected error - see the log for details."))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "log":
                    self._append_log(event[1])
                elif event[0] == "done":
                    self._set_busy(False)
                    event[1](event[2])
                elif event[0] == "error":
                    self._set_busy(False)
                    self._append_log("\nERROR: {}\n".format(event[1]))
                    messagebox.showerror(APP_NAME, event[1])
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    # ---------- actions ----------
    def _start_update(self):
        if self.busy:
            return
        if self.source.get() == "zip" and not self.zip_path.get().strip():
            messagebox.showwarning(APP_NAME, "Choose the zip file first.")
            return
        self.prepared = None
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

        minimap_dir = self.minimap_dir.get().strip() or None
        work_dir = self.work_dir.get().strip() or None
        url = self.url.get().strip() or core.DEFAULT_URL
        zip_path = self.zip_path.get().strip() if self.source.get() == "zip" else None

        def job():
            return core.prepare(minimap_dir, work_dir, url, zip_path)

        self._run_in_background(job, self._after_prepare)

    def _after_prepare(self, prepared):
        self.prepared = prepared
        self._set_busy(False)
        if self.apply_after.get():
            self._start_apply()
        else:
            self._append_log("\nReady. Click \"Copy into Tibia\" (with Tibia closed) to finish.\n")
            messagebox.showinfo(APP_NAME, "The updated minimap is ready.\n\n"
                                          "Close Tibia and click \"Copy into Tibia\" to finish.")

    def _start_apply(self):
        if self.busy or not self.prepared:
            return
        prepared = self.prepared
        self._run_in_background(lambda: core.check_can_apply(prepared.final),
                                lambda checked: self._confirm_and_copy(prepared, checked))

    def _confirm_and_copy(self, prepared, checked):
        question = "Copy the updated minimap into Tibia now?\n\n{}".format(prepared.client)
        if not checked:
            question += "\n\nCould not check whether Tibia is running - make sure it is closed."
        if self.ask_first.get() and not messagebox.askyesno(APP_NAME, question):
            self._append_log("\nNot copied. Click \"Copy into Tibia\" when you are ready.\n")
            return

        def job():
            core.step("Copying into Tibia")
            core.copy_into(prepared.final, prepared.client)
            print("Minimap updated! Backup: {}".format(prepared.backup))
            return prepared

        self._run_in_background(job, self._after_copy)

    def _after_copy(self, prepared):
        messagebox.showinfo(APP_NAME, "Done! Open Tibia to see the new map with your markers.\n\n"
                                      "Backup of your old minimap:\n{}".format(prepared.backup))


def enable_high_dpi():
    if platform.system() == "Windows":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def main():
    enable_high_dpi()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
