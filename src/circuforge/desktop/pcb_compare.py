"""Compare the PCB content of two saved schematic versions at a common scale."""
import time
import tkinter as tk
from tkinter import ttk

from circuforge.desktop.revision_compare import RevisionCompare, _fit_pair
from circuforge.desktop.schematic_board import draw_board
from circuforge.domain.pcb_completion import completion_trials
from circuforge.domain.pcb_revisions import compare_boards, restore_board, track_key, via_key
from circuforge.domain.schematic_router import length_mm


def _paint(canvas, version, changes, focus, layer):
    route = version.board.route
    draw_board(canvas, version.sheet, {}, route=route)
    canvas.delete("airwire")
    canvas.configure(bg="#0d2934")
    if layer == "F.Cu":
        canvas.delete("plane")
    copper = {}
    if route:
        ordered = sorted(route.traces, key=lambda t: t.layer)
        for index, (obj, trace) in enumerate(zip(canvas.find_withtag("track"), ordered, strict=True)):
            copper[track_key(trace)] = f"trace:{index}"
            canvas.addtag_withtag(f"trace:{index}", obj)
            canvas.itemconfigure(obj, width=1, fill="#daab78" if trace.layer == "F.Cu" else "#86bcf0")
            if layer != "Both" and trace.layer != layer:
                canvas.itemconfigure(obj, state="hidden")
        for index, obj in enumerate(canvas.find_withtag("via")):
            copper[via_key(route.vias[index])] = f"hole:{index}"
            canvas.addtag_withtag(f"hole:{index}", obj)

    hits = {}
    for index, change in changes:
        key = change.key
        if key[0] in ("Position", "Angle"):
            tag = "part:" + key[1]
        elif key == ("Option", "ground_plane"):
            tag = "plane"
        else:
            tag = copper.get(key)
        if not tag:
            continue
        color = {"Add": "#63e2ad", "Remove": "#ff9757", "Change": "#8bc7ff"}[change.action]
        active = index == focus
        for obj in canvas.find_withtag(tag):
            hits.setdefault(obj, index)
            canvas.addtag_withtag("diff-" + change.action, obj)
            if active:
                canvas.addtag_withtag("focused", obj)
                hits[obj] = index
            ink = "#ffffff" if active else color
            kind = canvas.type(obj)
            if kind == "line":
                canvas.itemconfigure(obj, fill=ink, width=5 if active else 3,
                                     dash=(6, 3) if key[2] == "B.Cu" else ())
            elif kind == "text":
                canvas.itemconfigure(obj, fill=ink)
            elif kind in ("rectangle", "oval"):
                canvas.itemconfigure(obj, outline=ink, width=3 if active else 2)
    canvas.tag_raise("focused")
    canvas.tag_raise("via")
    return hits


class PCBCompare(RevisionCompare):
    def __init__(self, window, browser, index):
        self.layer = tk.StringVar(window, "Both")
        self.placement_only = tk.BooleanVar(window)
        self.hits = [{}, {}]
        self._timer = self._original = self.related = None
        super().__init__(window, browser, index)
        window.title("CircuForge   /   Compare PCB   /   " + self.versions[0].name)
        self.table.heading("Part or wire", text="Part or net")
        self.table.heading("Starting value", text="Start · mm / degrees")
        self.table.heading("Restored value", text="Restore · mm / degrees")
        self.save.configure(text="Save PCB copy")
        self.related = ttk.Button(self.bar, text="Find related", state="disabled", command=self.assist)
        self.related.pack(side="left", padx=8)
        controls = ttk.Frame(self)
        controls.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Label(controls, text="Show layer").pack(side="left")
        layers = ttk.Combobox(controls, textvariable=self.layer, width=7, state="readonly",
                              values=("Both", "F.Cu", "B.Cu"))
        layers.pack(side="left", padx=6)
        layers.bind("<<ComboboxSelected>>", self.render)
        ttk.Label(controls, text="Front solid · Back dashed").pack(side="left")
        ttk.Button(controls, text="Select net", command=self.select_net).pack(side="left", padx=10)
        ttk.Checkbutton(controls, text="Placement only · clear copper in copy",
                        variable=self.placement_only, command=self.update_selection).pack(side="right")
        self.app.theme.apply(controls)

    def _cancel_search(self):
        if self._timer is not None:
            self.after_cancel(self._timer)
            self._timer = None

    def destroy(self):
        self._cancel_search()
        super().destroy()

    def load(self, _event=None):
        self._cancel_search()
        self._original = None
        if self.related is not None:
            self.related.configure(text="Find related", state="disabled")
        super().load()

    def update_selection(self):
        self._cancel_search()
        self._original = None
        super().update_selection()
        if self.related is not None:
            eligible = self.selection and self.draft is None and not self.placement_only.get()
            self.related.configure(text="Find related", state="normal" if eligible else "disabled")

    def assist(self):
        if self._original is not None:
            self.selection, layer = self._original
            self.layer.set(layer)
            self.update_selection()
        elif self._timer is not None:
            self.update_selection()
        else:
            chosen = [self.changes[i] for i in self.selection]
            trials = completion_trials(self.base, self.source, chosen)
            self.related.configure(text="Cancel search")
            self.status.configure(text="Checking related changes against the starting board…")
            self._timer = self.after(1, self._advance, trials)

    def _advance(self, trials):
        self._timer = None
        deadline = time.monotonic() + 0.012
        for additions in trials:
            if additions:
                self._original = self.selection.copy(), self.layer.get()
                extra = set(additions)
                added = {i for i, c in enumerate(self.changes) if c in extra}
                self.selection.update(added)
                self.layer.set("Both")
                self.preview.set(True)
                super().update_selection()
                for i in added:
                    self.table.set(str(i), "Use", "[+]")
                self.related.configure(text="Undo additions")
                self.status.configure(text=f"Preview · {len(added)} related changes marked [+]. "
                                           "Review before saving a copy.")
                return
            if time.monotonic() >= deadline:
                self._timer = self.after(1, self._advance, trials)
                return
        self.update_selection()
        self.status.configure(text="No safe suggestion. " + self.status.cget("text"))

    def load_pair(self, start, other):
        self.placement_only.set(False)
        self.base = self.store.load_board(start)
        self.source = self.store.load_board(other)
        self.changes = compare_boards(self.base, self.source)

    def select_net(self):
        rows = self.table.selection()
        if not rows or not (net := self.changes[int(rows[0])].net):
            self.status.configure(text="Select a track or via row first.")
            return
        self.selection.update(i for i, change in enumerate(self.changes) if change.net == net)
        self.update_selection()

    def proposal(self, chosen):
        draft = restore_board(self.base, self.source, chosen, placement_only=self.placement_only.get())
        route = draft.board.route
        if route:
            return draft, f"Checked {len(route.traces)} tracks and {len(route.vias)} vias. Source versions stay intact."
        return draft, "Unrouted copy. Run Autoroute before fabrication."

    def render(self, _event=None):
        self.hits = [{}, {}]
        if self.source is None:
            for canvas in self.canvases:
                canvas.delete("all")
            return
        changes = [(i, c) for i, c in enumerate(self.changes) if not self.preview.get() or i in self.selection]
        rows = self.table.selection()
        focus = int(rows[0]) if rows else None
        boxes = []
        for i, (canvas, version) in enumerate(zip(self.canvases, self.sheets())):
            self.hits[i] = _paint(canvas, version, changes, focus, self.layer.get())
            boxes.append(canvas.bbox("all"))
        _fit_pair(self.canvases, boxes)
        for canvas, version in zip(self.canvases, self.sheets()):
            route = version.board.route
            title = (f"{len(route.traces)} tracks · {length_mm(route):.2f} mm · {len(route.vias)} vias"
                     if route else "No saved copper")
            canvas.create_text(6, 4, text=title, fill="white", anchor="nw", tags="summary")
        self.right_heading.configure(text="Result using" if self.preview.get() else "Restore from")
        self.pickers[1].configure(state="disabled" if self.preview.get() else "readonly")

    def locate(self, event, side):
        canvas = self.canvases[side]
        for obj in reversed(canvas.find_overlapping(event.x-3, event.y-3, event.x+3, event.y+3)):
            if obj in self.hits[side]:
                row = str(self.hits[side][obj])
                self.table.selection_set(row)
                self.table.focus(row)
                self.table.see(row)
                return

    def copy_data(self):
        return self.base.sheet, self.base.board, self.draft.sheet, self.draft.board
