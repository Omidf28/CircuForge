"""Browse recent projects and inspect a validated revision before reopening it."""
import sqlite3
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
        self.status = ttk.Label(self, wraplength=480)
        self.status.grid(row=4, column=1, sticky="w", padx=14, pady=8)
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
        ttk.Label(self, text="Automatic while open   ·   Every 15 min after changes   ·   Last 5 copies").grid(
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
            self.sheet, self.board = snapshot.sheet, snapshot.board
        except (sqlite3.Error, OSError, ValueError, TypeError):
            self.clear("Unreadable revision. Select another version.")
            return
        self.revision = row
        self.heading.configure(text=row.name[:36])
        self.status.configure(text=f"{len(self.sheet.parts)} parts   ·   {len(self.sheet.wires)} wires"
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
            c.create_text(140, 60, text="Blank schematic", fill=self.app.theme.colors.text)
            return
        x, y, u, v = c.bbox("all")
        w, h = max(50, c.winfo_width()), max(50, c.winfo_height())
        scale = min((w-30)/(u-x), (h-30)/(v-y), 1.5)
        c.scale("all", 0, 0, scale, scale)
        c.move("all", (w-(x+u)*scale)/2, (h-(y+v)*scale)/2)
        for item in c.find_all():
            if c.type(item) == "text":
                c.itemconfigure(item, font=("Segoe UI", max(5, round(10*scale))))

    def open(self, _event=None):
        if self.sheet is not None:
            self.app.open_schematic(revision=self.revision, drawing=self.sheet, board=self.board)
            self.winfo_toplevel().destroy()


class BackupPanel(ttk.Frame):
    def __init__(self, window, browser):
        super().__init__(window, padding=16)
        self.browser = browser
        self.service = browser.app.backups
        self.pending = None
        self.bind("<Destroy>", self.cancel_wait)
        window.title("CircuForge   /   Library backups")
        self.pack(fill="both", expand=True)
        ttk.Label(self, text="All local projects   ·   Newest first   ·   Local time").pack(anchor="w")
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

    def refresh(self):
        self.listing.delete(0, "end")
        self.restore_button.state(["disabled"])
        try:
            self.files = self.service.snapshots()
            for path in self.files:
                self.listing.insert("end", f"{self.service.label(path)}     {path.stat().st_size:,} bytes")
            if self.files:
                self.listing.selection_set(0)
                self.restore_button.state(["!disabled"])
            self.status.configure(text=self.service.notice or str(self.service.folder))
        except OSError as exc:
            self.status.configure(text=str(exc))

    def save(self):
        if self.pending:
            return
        self.service.schedule(force=True)
        self.wait_for_copy()

    def cancel_wait(self, event):
        if event.widget is self and self.pending:
            self.after_cancel(self.pending)
            self.pending = None

    def wait_for_copy(self):
        self.pending = None
        if self.service.worker.is_alive():
            self.status.configure(text="Checking library…")
            self.pending = self.after(150, self.wait_for_copy)
        else:
            self.refresh()

    def restore(self):
        if not self.listing.curselection():
            return
        app = self.browser.app
        if any(editor.winfo_exists() for editor in app._board_editors):
            self.status.configure(text="Close circuit editors before restoring.")
            return
        selected = self.files[self.listing.curselection()[0]]
        if not messagebox.askyesno(
            "Restore all projects?", f"Replace the entire local library with {self.service.label(selected)}?\n"
            "Close other CircuForge instances first. Later edits will only remain in a separate "
            "before-restore copy in Backups.", parent=self.winfo_toplevel(), default="no",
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
