"""Browse recent projects and inspect a validated revision before reopening it."""
from datetime import datetime
import sqlite3
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from circuforge.desktop.schematic_canvas import draw_schematic


class ProjectBrowser(ttk.Frame):
    def __init__(self, window, app):
        super().__init__(window, padding=16)
        self.app = app
        self.store = app.projects
        self.sheet = self.revision = None
        window.title("CircuForge   /   Projects")
        window.minsize(840, 510)
        self.pack(fill="both", expand=True)
        self.columnconfigure(1, weight=1)
        self.rowconfigure((1, 3), weight=1)
        ttk.Label(self, text="Recent projects", font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, sticky="w", pady=6)
        ttk.Label(self, text="Version history").grid(row=2, column=0, sticky="w", pady=6)
        self.recent = self.listbox(1, self.choose_project)
        self.history = self.listbox(3, self.preview)
        self.heading = ttk.Label(self, text="Circuit preview", font=("Segoe UI", 12, "bold"))
        self.heading.grid(row=0, column=1, sticky="w", padx=14)
        self.canvas = tk.Canvas(self, width=510, height=320, highlightthickness=0)
        self.canvas.grid(row=1, column=1, rowspan=3, sticky="nsew", padx=(14, 0))
        self.canvas.bind("<Configure>", self.render)
        self.status = ttk.Label(self, wraplength=335)
        self.status.grid(row=4, column=1, sticky="w", padx=14, pady=8)
        self.bench_button = ttk.Button(self, text="Resume breadboard",
                                       command=lambda: self.open(bench=True))
        self.bench_button.grid(row=4, column=1, sticky="e")
        ttk.Button(self, text="Refresh", command=self.reload).grid(row=4, column=0, sticky="ew")
        compare_bar = ttk.Frame(self)
        compare_bar.grid(row=5, column=1, sticky="w", padx=14)
        self.compare_button = ttk.Button(compare_bar, text="Compare versions…", command=self.compare)
        self.compare_button.pack(side="left")
        self.pcb_button = ttk.Button(compare_bar, text="Compare PCB…", command=lambda: self.compare(True))
        self.pcb_button.pack(side="left", padx=4)
        self.open_button = ttk.Button(self, text="Open version", command=self.open)
        self.open_button.grid(row=5, column=1, sticky="e")
        ttk.Button(self, text="Open .cforge…", command=self.import_file).grid(row=5, column=0, sticky="ew")
        self.history.bind("<Double-Button-1>", self.open)
        self.backup_button = ttk.Button(self, text="Library backups…", command=self.show_backups)
        self.backup_button.grid(row=6, column=0, sticky="ew", pady=(6, 0))
        ttk.Label(self, text="Automatic while open   ·   Set folder, interval and copies in Library backups").grid(
            row=6, column=1, sticky="w", padx=14)
        app.theme.apply(self)
        self.reload()

    def show_backups(self):
        return BackupPanel(tk.Toplevel(self), self)

    def import_file(self):
        from pathlib import Path
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(),
                                          filetypes=[("CircuForge project", "*.cforge")])
        if path and self.app.open_portable(Path(path), lambda msg: self.status.configure(text=msg)):
            self.winfo_toplevel().destroy()

    def listbox(self, row, callback):
        box = ttk.Frame(self)
        box.grid(row=row, column=0, sticky="nsew")
        view = tk.Listbox(box, width=40, height=8, exportselection=False, relief="flat")
        scroll = ttk.Scrollbar(box, command=view.yview)
        scroll.pack(side="right", fill="y")
        view.configure(yscrollcommand=scroll.set)
        view.pack(fill="both", expand=True)
        view.bind("<<ListboxSelect>>", callback)
        return view

    def clear(self, message):
        self.sheet = self.revision = None
        self.canvas.delete("all")
        self.heading.configure(text="Circuit preview")
        self.status.configure(text=message)
        self.open_button.state(["disabled"])
        self.bench_button.grid_remove()
        self.compare_button.state(["disabled"])
        self.pcb_button.state(["disabled"])

    def reload(self):
        self.clear("Edit a schematic or press Ctrl+S to start a project.")
        self.recent.delete(0, "end")
        self.history.delete(0, "end")
        try:
            self.projects = self.store.list_versions()
        except (sqlite3.Error, OSError):
            self.clear("Library unavailable. Check disk space and permissions or open Library backups.")
            return
        for row in self.projects:
            prefix = "Draft   " if row.kind == "Autosave" else ""
            self.recent.insert("end", prefix + row.name)
        if self.projects:
            self.recent.selection_set(0)
            self.choose_project()

    def choose_project(self, _event=None):
        if not self.recent.curselection():
            return
        self.history.delete(0, "end")
        project = self.projects[self.recent.curselection()[0]]
        try:
            self.versions = self.store.list_versions(project.project)
        except (sqlite3.Error, OSError):
            self.clear("Could not read project history.")
            return
        for row in self.versions:
            self.history.insert("end", f"{row.timestamp}    {row.kind}   #{row.number}")
        if not self.versions:
            self.clear("No versions available. Refresh the project list.")
            return
        self.history.selection_set(0)
        self.preview()

    def preview(self, _event=None):
        if not self.history.curselection():
            return
        index = self.history.curselection()[0]
        row = self.versions[index]
        try:
            snapshot = self.store.load_board(row.number)
            self.has_bench = self.store.has_bench(row.number)
            self.sheet, self.board = snapshot.sheet, snapshot.board
        except (sqlite3.Error, OSError, ValueError, TypeError):
            self.clear("Unreadable revision. Select another version.")
            return
        self.revision = row
        if self.has_bench:
            self.bench_button.grid()
        else:
            self.bench_button.grid_remove()
        self.heading.configure(text=row.name[:36])
        self.status.configure(text=f"{len(self.sheet.parts)} parts   ·   {len(self.sheet.wires)} wires"
                              + ("   ·   3D breadboard" if self.has_bench else "")
                              + (f"   ·   {len(self.board.route.traces)} tracks · {len(self.board.route.vias)} vias"
                                 if self.board.route else "")
                              + ("   ·   Edits will start a copy." if index else ""))
        label = "Restore a copy" if index else "Recover draft" if row.kind == "Autosave" else "Open project"
        self.open_button.configure(text=label, state="normal")
        self.compare_button.configure(state="normal" if len(self.versions) > 1 else "disabled")
        self.pcb_button.configure(state="normal" if len(self.versions) > 1 else "disabled")
        self.render()

    def compare(self, pcb=False):
        from circuforge.desktop.revision_compare import RevisionCompare
        from circuforge.desktop.pcb_compare import PCBCompare

        if self.revision is not None and len(self.versions) > 1:
            index = self.versions.index(self.revision)
            view = PCBCompare if pcb else RevisionCompare
            return view(tk.Toplevel(self.winfo_toplevel()), self, index or 1)

    def render(self, _event=None):
        if self.sheet is None:
            return
        c = self.canvas
        draw_schematic(c, self.sheet, editing=True, palette=self.app.theme.colors)
        for item in c.find_all():
            if not c.gettags(item):
                c.delete(item)
        if not self.sheet.parts:
            text = "Board saved · Test → 3D breadboard" if self.has_bench else "Blank schematic"
            c.create_text(140, 60, text=text, fill=self.app.theme.colors.text)
            return
        x, y, u, v = c.bbox("all")
        w, h = max(50, c.winfo_width()), max(50, c.winfo_height())
        scale = min((w-30)/(u-x), (h-30)/(v-y), 1.5)
        c.scale("all", 0, 0, scale, scale)
        c.move("all", (w-(x+u)*scale)/2, (h-(y+v)*scale)/2)
        for item in c.find_all():
            if c.type(item) == "text":
                c.itemconfigure(item, font=("Segoe UI", max(5, round(10*scale))))

    def open(self, _event=None, *, bench=False):
        if self.sheet is not None:
            editor = self.app.open_schematic(revision=self.revision, drawing=self.sheet, board=self.board)
            if bench and editor.breadboard_file is not None:
                editor.show_mode("Test")
                editor.open_breadboard()
            self.winfo_toplevel().destroy()


class BackupPanel(ttk.Frame):
    def __init__(self, window, browser):
        super().__init__(window, padding=16)
        self.browser = browser
        self.service = browser.app.backups
        self.pending = None
        self.monitor = None
        self.entries = ()
        self.files = []
        self.last_notice = None
        self.bind("<Destroy>", self.cancel_wait)
        window.title("CircuForge   /   Library backups")
        self.pack(fill="both", expand=True)
        self.settings_form()
        self.summary = ttk.Label(self, wraplength=470, justify="left")
        self.summary.pack(fill="x")
        self.timing = ttk.Label(self, wraplength=470)
        self.timing.pack(fill="x", pady=(2, 0))
        self.listing = tk.Listbox(self, height=5, width=64, exportselection=False)
        self.listing.pack(fill="both", expand=True, pady=8)
        self.status = ttk.Label(self, wraplength=440)
        self.status.pack(fill="x", pady=8)
        ttk.Button(self, text="Back up now", command=self.save).pack(side="left")
        ttk.Button(self, text="Refresh", command=self.refresh).pack(side="left", padx=8)
        self.restore_button = ttk.Button(self, text="Restore library…", command=self.restore)
        self.restore_button.pack(side="right")
        browser.app.theme.apply(self)
        self.refresh()
        self.monitor = self.after(3000, self.monitor_changes)

    def settings_form(self):
        form = ttk.LabelFrame(self, text="Automatic backups while CircuForge is open", padding=10)
        form.pack(fill="x", pady=(0, 12))
        form.columnconfigure(0, weight=1)
        settings = self.service.settings
        self.destination = tk.StringVar(self, settings.destination)
        self.minutes = tk.StringVar(self, str(settings.minutes))
        self.copies = tk.StringVar(self, str(settings.copies))
        ttk.Label(form, text="Parent folder   ·   Leave blank for the local project folder").grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Entry(form, textvariable=self.destination, width=40).grid(row=1, column=0, sticky="ew", pady=6)
        ttk.Button(form, text="Browse…", command=self.browse).grid(row=1, column=1, padx=4)
        ttk.Button(form, text="Default", command=lambda: self.destination.set("")).grid(row=1, column=2)
        options = ttk.Frame(form)
        options.grid(row=2, column=0, columnspan=3, sticky="ew")
        ttk.Label(options, text="Every").pack(side="left")
        ttk.Spinbox(options, textvariable=self.minutes, from_=1, to=1440, width=5).pack(side="left", padx=5)
        ttk.Label(options, text="minutes     Keep").pack(side="left")
        ttk.Spinbox(options, textvariable=self.copies, from_=1, to=100, width=4).pack(side="left", padx=5)
        ttk.Label(options, text="copies").pack(side="left")
        self.apply_button = ttk.Button(options, text="Apply settings", command=self.apply_settings)
        self.apply_button.pack(side="right")
        ttk.Label(form, text="Older copies in the active folder rotate after the next verified backup.",
                  wraplength=460).grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.location = ttk.Label(form, wraplength=460)
        self.location.grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))

    def browse(self):
        choice = filedialog.askdirectory(parent=self.winfo_toplevel(), mustexist=True,
                                         title="Choose a backup parent folder")
        if choice:
            self.destination.set(choice)

    def apply_settings(self):
        values = [field.get().strip() for field in (self.minutes, self.copies)]
        if not all(value.isdecimal() and len(value) <= 4 for value in values):
            self.status.configure(text="Use whole numbers for minutes and copies.")
            return
        try:
            self.service.configure(self.destination.get().strip(), *map(int, values))
        except (OSError, ValueError) as exc:
            self.status.configure(text=f"Settings unchanged. {exc}")
            return
        self.destination.set(self.service.settings.destination)
        self.minutes.set(str(self.service.settings.minutes))
        self.copies.set(str(self.service.settings.copies))
        self.refresh()

    def monitor_changes(self):
        self.monitor = None
        self.refresh(automatic=True)
        self.monitor = self.after(3000, self.monitor_changes)

    def refresh(self, *, automatic=False):
        self.location.configure(text=f"Active folder   {self.service.folder}")
        try:
            info = self.service.overview()
        except OSError as exc:
            self.update_listing(())
            self.summary.configure(text="Backup storage unavailable")
            self.timing.configure(text=str(exc))
            self.last_notice = None
            self.status.configure(text="Reconnect the drive or apply a different folder.")
            return
        self.update_listing(info.entries)
        latest = self.service.label(self.files[0]) if self.files else "No backups yet"
        self.summary.configure(text=(
            f"Latest snapshot   {latest}\n{len(self.files)} of {self.service.settings.copies} copies"
            f"   ·   {info.total_bytes / 2**20:.2f} MiB in snapshots"
            f"   ·   {info.free_bytes / 2**30:.1f} GiB free"))
        timing = info.state
        if not self.service.invalid_settings:
            remaining = max(0, self.browser.app.next_backup_check - time.monotonic())
            check = datetime.fromtimestamp(time.time() + remaining)
            timing += f"   ·   Next check {check:%H:%M:%S}"
            if info.eligible_at:
                timing += f"\nEarliest copy if changed   {datetime.fromtimestamp(info.eligible_at):%Y-%m-%d %H:%M:%S}"
        self.timing.configure(text=timing)
        if not automatic or self.last_notice != self.service.notice:
            self.last_notice = self.service.notice
            self.status.configure(text=self.last_notice or "Newest first   ·   Local time")

    def update_listing(self, entries):
        if entries == self.entries:
            return
        selection = self.listing.curselection()
        previous = self.files[selection[0]] if selection else None
        self.entries = entries
        self.files = [path for path, _ in entries]
        self.listing.delete(0, "end")
        self.restore_button.state(["disabled"])
        for path, size in entries:
            self.listing.insert("end", f"{self.service.label(path)}     {size:,} bytes")
        if self.files and (previous is None or previous in self.files):
            index = self.files.index(previous) if previous else 0
            self.listing.selection_set(index)
            self.listing.see(index)
        if self.files:
            self.restore_button.state(["!disabled"])

    def save(self):
        if self.pending:
            return
        settings = self.service.settings
        if (self.destination.get(), self.minutes.get(), self.copies.get()) != (
            settings.destination, str(settings.minutes), str(settings.copies)
        ):
            self.status.configure(text="Apply settings before backing up.")
            return
        self.service.schedule(force=True)
        self.wait_for_copy()

    def cancel_wait(self, event):
        if event.widget is self and self.monitor:
            self.after_cancel(self.monitor)
            self.monitor = None
        if event.widget is self and self.pending:
            self.after_cancel(self.pending)
            self.pending = None

    def wait_for_copy(self):
        self.pending = None
        if self.service.worker and self.service.worker.is_alive():
            self.status.configure(text="Checking library…")
            self.pending = self.after(150, self.wait_for_copy)
        else:
            self.refresh()

    def restore(self):
        if not self.listing.curselection():
            self.status.configure(text="Select a backup to restore.")
            return
        app = self.browser.app
        if any(editor.winfo_exists() for editor in app._board_editors):
            self.status.configure(text="Close circuit editors before restoring.")
            return
        selected = self.files[self.listing.curselection()[0]]
        if not messagebox.askyesno(
            "Restore all projects?", f"Replace the entire local library with {self.service.label(selected)}?\n"
            "Close other CircuForge instances first. Later edits will only remain in a separate "
            "before-restore copy in the active backup folder.", parent=self.winfo_toplevel(), default="no",
        ):
            return
        try:
            previous = self.service.restore(selected)
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.status.configure(text=f"Restore failed. {exc}")
            return
        for window in app.root.winfo_children():
            if window.winfo_toplevel() == window:
                for child in window.winfo_children():
                    if isinstance(child, ProjectBrowser):
                        child.reload()
        self.refresh()
        if previous:
            self.status.configure(text=f"{self.service.notice}. Previous library kept at {previous}")
