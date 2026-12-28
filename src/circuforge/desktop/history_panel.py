"""Non-modal history of one open editor. Selecting a row restores one snapshot."""
import tkinter as tk
from tkinter import ttk

from circuforge.domain.pcb_revisions import BoardVersion
from circuforge.desktop.edit_history import bind_history


def _parts(old, new):
    before = {p.ref: p for p in old}
    after = {p.ref: p for p in new}
    for verb, refs in (("Add", after.keys() - before), ("Delete", before.keys() - after)):
        if refs:
            return f"{verb} " + ", ".join(sorted(refs))
    changed = [ref for ref in before if before[ref] != after[ref]]
    if not changed:
        return ""
    a, b = before[changed[0]], after[changed[0]]
    names = ", ".join(changed)
    if hasattr(a, "pcb"):
        if a.value != b.value:
            return f"Set {b.ref} to {b.value}"
        if a.turns != b.turns:
            return f"Rotate symbol · {names}"
        if a.pcb == b.pcb:
            return f"Move symbol · {names}"
        if b.pcb is None:
            return f"Follow schematic · {names}"
        a, b = a.pcb, b.pcb
    angle = a.rotation_deg if a else 0
    return ("Rotate footprint" if angle != b.rotation_deg else "Move footprint") + " · " + names


def operation(old, new):
    if isinstance(old, BoardVersion):
        a, b = old.sheet, new.sheet
        if part := _parts(a.parts, b.parts):
            if old.board.route and new.board.route and old.board.route != new.board.route:
                return "Apply placement and copper"
            return part
        if set(a.wires) != set(b.wires):
            added = set(b.wires) - set(a.wires)
            return ("Connect " if added else "Disconnect ") + " — ".join(min(added or set(a.wires)-set(b.wires)))
        if a.styles != b.styles:
            def labels(sheet):
                return {s.wire: s.label for s in sheet.styles or () if s.label}
            return "Rename network" if labels(a) != labels(b) else "Arrange wires"
        if a.bias_mv != b.bias_mv:
            return f"Set bias · {b.bias_mv} mV" if b.bias_mv is not None else "Remove bias"
        x, y = old.board.options, new.board.options
        if x.current_ma != y.current_ma:
            return f"Set port current · {y.current_ma} mA"
        if x.ground_plane != y.ground_plane:
            return "Enable ground plane" if y.ground_plane else "Disable ground plane"
        if x.stitch != y.stitch:
            return "Enable stitching" if y.stitch else "Disable stitching"
        route = new.board.route
        if route:
            return f"Route copper · {len(route.traces)} tracks, {len(route.vias)} vias"
        return "Clear copper" if old.board.route else "Edit schematic"
    for attr, text in (("size", "Change board outline"), ("holes", "Edit mounting holes"),
                       ("keepouts", "Edit keep-outs"), ("locked", "Change part locks"),
                       ("ground_plane", "Toggle ground plane")):
        if getattr(old, attr) != getattr(new, attr):
            return text
    if part := _parts(old.placements, new.placements):
        return part
    if new.copper is None:
        return "Restore automatic routing"
    if old.copper and old.copper.locked_nets != new.copper.locked_nets:
        return "Change net locks"
    if not new.copper.tracks:
        return "Clear copper"
    return f"Edit copper · {len(new.copper.tracks)} tracks, {len(new.copper.vias)} vias"


class HistoryPanel:
    def __init__(self, owner, current, restore):
        self.owner, self.current, self.restore = owner, current, restore
        self.window = None

    def open(self, _event=None):
        if self.window is not None and self.window.winfo_exists():
            self.window.lift()
            return
        window = self.window = tk.Toplevel(self.owner)
        window.title("CircuForge   /   History")
        window.minsize(330, 220)
        panel = ttk.Frame(window, padding=12)
        panel.pack(fill="both", expand=True)
        self.title = ttk.Label(panel)
        self.title.pack(anchor="w", pady=(0, 8))
        self.hint = ttk.Label(panel, wraplength=320)
        self.hint.pack(side="bottom", anchor="w", pady=(8, 0))
        tree = self.tree = ttk.Treeview(panel, columns=("step", "edit"), show="tree headings",
                                        height=14, selectmode="browse")
        tree.column("#0", width=37, stretch=False)
        self.icons = {}
        for name, color in (("wire", "#2c80d8"), ("copper", "#ce7534"),
                            ("part", "#159884"), ("other", "#838599")):
            icon = tk.PhotoImage(master=tree, width=14, height=14)
            if name in ("wire", "copper"):
                for rect in ((1, 2, 8, 4), (6, 2, 8, 12), (6, 10, 13, 12),
                             (0, 1, 4, 5), (10, 9, 14, 13)):
                    icon.put(color, to=rect)
            elif name == "part":
                icon.put(color, to=(0, 6, 14, 8))
                icon.put(color, to=(3, 3, 11, 11))
            else:
                for y in (2, 6, 10):
                    icon.put(color, to=(1, y, 13, y+2))
            self.icons[name] = icon
        tree.heading("step", text="Step")
        tree.heading("edit", text="Operation", anchor="w")
        tree.column("step", width=60, anchor="center", stretch=False)
        tree.column("edit", width=265)
        scroll = ttk.Scrollbar(panel, command=tree.yview)
        scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True)
        tree.tag_configure("future", foreground="#818995")
        tree.bind("<Button-1>", self.click)
        tree.bind("<Return>", lambda _: self.choose(tree.focus()))
        window.bind("<Escape>", lambda _: window.destroy())
        window.bind("<F9>", lambda _: window.destroy())
        bind_history(window, lambda: self.move(-1), lambda: self.move(1))
        self.refresh()

    def move(self, direction):
        target = len(self.owner.timeline.past) + direction
        if self.tree.exists(str(target)):
            self.choose(str(target))

    def refresh(self):
        if self.window is None or not self.window.winfo_exists():
            return
        history = self.owner.timeline
        states = history.states(self.current())
        cursor = len(history.past)
        self.title.configure(text=f"History    /    {cursor} of {len(states)-1}    ·    {len(history.future)} ahead")
        self.hint.configure(text="Click a step to restore it. A new edit replaces the steps ahead.")
        tree = self.tree
        tree.delete(*tree.get_children())
        for i, state in enumerate(states):
            label = operation(states[i-1], state) if i else "Earliest available state"
            kind = "other"
            if label.startswith(("Connect", "Disconnect", "Arrange", "Rename")):
                kind = "wire"
            elif "copper" in label or "ground plane" in label or "stitching" in label:
                kind = "copper"
            elif label.startswith(("Add", "Move", "Rotate", "Set", "Delete")):
                kind = "part"
            number = f"▶  {i}" if i == cursor else str(i)
            tree.insert("", "end", iid=str(i), values=(number, label), image=self.icons[kind],
                        tags=("future",) if i > cursor else ())
        tree.selection_set(str(cursor))
        tree.focus(str(cursor))
        tree.see(str(cursor))

    def click(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.focus_set()
            self.choose(row)
            return "break"

    def choose(self, row):
        if row:
            reason = self.restore(int(row))
            if reason:
                self.hint.configure(text=reason)
