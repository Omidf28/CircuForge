"""Compare the PCB content of two saved schematic versions at a common scale."""
import time
import tkinter as tk
from math import dist, fsum
from tkinter import ttk

from circuforge.desktop.revision_compare import RevisionCompare, _fit_pair
from circuforge.desktop.schematic_board import draw_board
from circuforge.domain.pcb_completion import completion_trials
from circuforge.domain.pcb_revisions import compare_boards, restore_board, track_key, via_key


def _metrics(route, net):
    """Always count both layers, even when one is hidden."""
    if route is None:
        return 0, 0.0, 0
    tracks = [t for t in route.traces if not net or t.net == net]
    length = fsum(dist(t.start, t.end) for t in tracks)
    return len(tracks), length, sum(1 for v in route.vias if not net or v.net == net)


def _paint(canvas, version, changes, focus, layer, net):
    route = version.board.route
    draw_board(canvas, version.sheet, {}, route=route)
    canvas.delete("airwire")
    canvas.configure(bg="#0d2934")
    if layer == "F.Cu" or net not in ("", "GND"):
        canvas.delete("plane")
    copper = {}
    if route:
        ordered = sorted(route.traces, key=lambda t: t.layer)
        for index, (obj, trace) in enumerate(zip(canvas.find_withtag("track"), ordered, strict=True)):
            copper[track_key(trace)] = f"trace:{index}"
            canvas.addtag_withtag(f"trace:{index}", obj)
            canvas.itemconfigure(obj, width=1, fill="#daab78" if trace.layer == "F.Cu" else "#86bcf0")
            if (layer != "Both" and trace.layer != layer) or (net and trace.net != net):
                canvas.itemconfigure(obj, state="hidden")
        for index, obj in enumerate(canvas.find_withtag("via")):
            copper[via_key(route.vias[index])] = f"hole:{index}"
            canvas.addtag_withtag(f"hole:{index}", obj)
            if net and route.vias[index].net != net:
                canvas.itemconfigure(obj, state="hidden")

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
        self.net = tk.StringVar(window, "All nets")
        self.review = None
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
        review = ttk.Frame(self)
        review.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Label(review, text="Inspect").pack(side="left")
        self.review = ttk.Combobox(review, textvariable=self.net, width=10, state="readonly")
        self.review.pack(side="left", padx=6)
        self.review.bind("<<ComboboxSelected>>", lambda _: self.jump(0))
        self.previous = ttk.Button(review, text="Previous", command=lambda: self.jump(-1))
        self.next_change = ttk.Button(review, text="Next", command=lambda: self.jump(1))
        self.previous.pack(side="left")
        self.next_change.pack(side="left", padx=4)
        self.impact = ttk.Label(review)
        self.impact.pack(side="left", padx=5)
        self.app.theme.apply(review)
        self.render()

    def _visible_changes(self):
        return [(i, c) for i, c in enumerate(self.changes)
                if not self.preview.get() or i in self.selection]

    def jump(self, direction):
        """Focus a row without changing which edits are applied."""
        net = self.net.get()
        rows = [str(i) for i, c in self._visible_changes() if net == "All nets" or c.net == net]
        if rows:
            selected = self.table.selection()
            if direction and selected and selected[0] in rows:
                index = (rows.index(selected[0]) + direction) % len(rows)
            else:
                index = -1 if direction < 0 else 0
            self.layer.set("Both")
            self.table.selection_set(rows[index])
            self.table.focus(rows[index])
            self.table.see(rows[index])
        self.render()

    def _cancel_search(self):
        if self._timer is not None:
            self.after_cancel(self._timer)
            self._timer = None

    def destroy(self):
        self._cancel_search()
        super().destroy()

    def load(self, _event=None):
        self.net.set("All nets")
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
            self.selection, layer, net = self._original
            self.layer.set(layer)
            self.net.set(net)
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
                self._original = self.selection.copy(), self.layer.get(), self.net.get()
                self.net.set("All nets")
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
        visible = self._visible_changes()
        networks = sorted({c.net for _, c in visible if c.net})
        if self.net.get() not in networks and self.net.get() != "All nets":
            self.net.set("All nets")
        net = "" if self.net.get() == "All nets" else self.net.get()
        changes = [(i, c) for i, c in visible if not net or c.net == net]
        if self.review is not None:
            count = len(self.selection)
            caption = f"Save all {count} edits as copy" if net and count > 1 else "Save PCB copy"
            self.save.configure(text=caption)
            self.review.configure(values=("All nets", *networks), state="readonly" if networks else "disabled")
            for button in (self.previous, self.next_change):
                button.configure(state="normal" if changes else "disabled")
            self.impact.configure(text="")
        if self.source is None:
            for canvas in self.canvases:
                canvas.delete("all")
            return
        rows = self.table.selection()
        focus = int(rows[0]) if rows else None
        boxes = []
        for i, (canvas, version) in enumerate(zip(self.canvases, self.sheets())):
            self.hits[i] = _paint(canvas, version, changes, focus, self.layer.get(), net)
            boxes.append(canvas.bbox("all"))
        _fit_pair(self.canvases, boxes)
        metrics = []
        for canvas, version in zip(self.canvases, self.sheets()):
            route = version.board.route
            tracks, length, vias = _metrics(route, net)
            metrics.append((length, vias))
            title = (f"{tracks} tracks · {length:.2f} mm · {vias} {'via' if vias == 1 else 'vias'}"
                     if route else "No saved copper")
            if net:
                title = f"{net} · {title}"
            canvas.create_text(6, 4, text=title, fill="white", anchor="nw", tags="summary")
        if self.review is not None:
            (before, old), (after, new) = metrics
            delta = round(after - before, 2) or 0.0
            position = next((str(n) for n, (i, _) in enumerate(changes, 1) if i == focus), "–")
            scope = "Preview" if self.preview.get() else "Versions"
            via_unit = "via" if abs(new - old) == 1 else "vias"
            self.impact.configure(text=f"{position}/{len(changes)} edits   ·   {scope}   "
                                       f"{delta:+.2f} mm   ·   {new-old:+d} {via_unit}")
        self.right_heading.configure(text="Result using" if self.preview.get() else "Restore from")
        self.pickers[1].configure(state="disabled" if self.preview.get() else "readonly")

    def locate(self, event, side):
        canvas = self.canvases[side]
        for obj in reversed(canvas.find_overlapping(event.x-3, event.y-3, event.x+3, event.y+3)):
            if obj in self.hits[side] and canvas.itemcget(obj, "state") != "hidden":
                row = str(self.hits[side][obj])
                self.table.selection_set(row)
                self.table.focus(row)
                self.table.see(row)
                return

    def copy_data(self):
        return self.base.sheet, self.base.board, self.draft.sheet, self.draft.board
