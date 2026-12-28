"""Non-modal history of one open editor. Selecting a row restores one snapshot."""
import tkinter as tk
from tkinter import ttk

from circuforge.desktop.edit_history import bind_history
from circuforge.desktop.studio_theme import LIGHT
from circuforge.domain.pcb_revisions import BoardVersion


def _copper_summary(tracks, vias):
    return (f"{len(tracks)} {'track' if len(tracks) == 1 else 'tracks'}, "
            f"{len(vias)} {'via' if len(vias) == 1 else 'vias'}")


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
            return f"Set {b.ref} · {a.value} → {b.value}"
        if a.turns != b.turns:
            return f"Rotate symbol · {names}"
        if a.pcb == b.pcb:
            return f"Move symbol · {names}"
        if b.pcb is None:
            return f"Follow schematic · {names}"
        a, b = a.pcb, b.pcb
    angle = a.rotation_deg if a else 0
    if angle != b.rotation_deg:
        return f"Rotate footprint · {names} · {b.rotation_deg}°"
    return f"Move footprint · {names}"


def operation(old, new):
    if isinstance(old, BoardVersion):
        a, b = old.sheet, new.sheet
        if part := _parts(a.parts, b.parts):
            if old.board.route and new.board.route and old.board.route != new.board.route:
                return "Apply placement and copper"
            return part
        if set(a.wires) != set(b.wires):
            added = set(b.wires) - set(a.wires)
            wire = min(added or set(a.wires) - set(b.wires))
            return ("Connect " if added else "Disconnect ") + " — ".join(wire)
        if a.styles != b.styles:
            def labels(sheet):
                return {s.wire: s.label for s in sheet.styles or () if s.label}
            previous, current = labels(a), labels(b)
            if previous != current:
                names = sorted(set(current.values()) - set(previous.values()))
                return "Rename network · " + (", ".join(names) if names else "Clear label")
            return "Arrange wires"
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
            return "Route copper · " + _copper_summary(route.traces, route.vias)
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
    if not new.copper.tracks:
        return "Clear copper"
    if old.copper:
        if old.copper.locked_nets != new.copper.locked_nets:
            return "Change net locks"
        removed = set(old.copper.vias) - set(new.copper.vias)
        added = set(new.copper.vias) - set(old.copper.vias)
        if len(added) + len(removed) == 1:
            net, (x, y) = next(iter(added or removed))
            return f"{'Add' if added else 'Remove'} {net} via · {x:g}, {y:g} mm"
    return "Edit copper · " + _copper_summary(new.copper.tracks, new.copper.vias)


class HistoryPanel:
    def __init__(self, owner, current, restore):
        self.owner, self.current, self.restore = owner, current, restore
        self.window = None

    def open(self, _event=None):
        if self.window is not None and self.window.winfo_exists():
            if self.window.state() == "iconic":
                self.window.deiconify()
            self.window.lift()
            return
        window = self.window = tk.Toplevel(self.owner)
        window.title("CircuForge   /   History")
        window.minsize(330, 220)
        panel = self.panel = tk.Frame(window, padx=10, pady=10)
        panel.pack(fill="both", expand=True)
        self.header = tk.Frame(panel)
        self.header.pack(fill="x", pady=(0, 9))
        self.title = tk.Label(self.header, text="History", font=("Segoe UI", 12, "bold"))
        self.title.pack(side="left")
        self.count = tk.Label(self.header, padx=7, pady=3)
        self.count.pack(side="right")
        self.hint = tk.Label(panel, wraplength=290, anchor="w", justify="left")
        self.hint.pack(side="bottom", fill="x", pady=(8, 0))
        self.hint.bind("<Configure>", lambda event: self.hint.configure(wraplength=max(200, event.width-8)))
        tree = self.tree = ttk.Treeview(panel, columns=("step", "edit"), show="tree",
                                        height=11, selectmode="browse")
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
        tree.column("step", width=55, anchor="center", stretch=False)
        tree.column("edit", width=275)
        scroll = ttk.Scrollbar(panel, command=tree.yview)
        scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True)
        self.apply_theme()
        tree.bind("<Button-1>", self.click)
        tree.bind("<Return>", lambda _: self.choose(tree.focus()))
        window.bind("<Escape>", lambda _: window.destroy())
        window.bind("<F9>", lambda _: window.destroy())
        bind_history(window, lambda: self.move(-1), lambda: self.move(1))
        self.refresh()

    def apply_theme(self):
        if self.window is None or not self.window.winfo_exists():
            return
        theme = getattr(self.owner, "theme", None)
        p = theme.colors if theme else LIGHT
        self.panel.configure(bg=p.panel)
        self.header.configure(bg=p.panel)
        self.title.configure(bg=p.panel, fg=p.text)
        self.count.configure(bg=p.field, fg=p.accent)
        self.hint.configure(bg=p.panel, fg=p.muted)
        self.tree.tag_configure("future", foreground=p.muted)
        style = ttk.Style(self.tree)
        # ttk styles are shared by all windows on the same Tcl interpreter.
        style_name = "StudioHistory.Treeview" if theme else "History.Treeview"
        self.tree.configure(style=style_name)
        style.configure(style_name, background=p.field, fieldbackground=p.field,
                        foreground=p.text, borderwidth=0, rowheight=max(24, round(self.tree.winfo_fpixels("20p"))))
        style.map(style_name, background=[("selected", p.accent)],
                  foreground=[("selected", p.panel)])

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
        self.count.configure(text=f"Step {cursor} of {len(states)-1}")
        self.hint.configure(text="Click a step to restore it. A new edit replaces the steps ahead."
                            if history.future else "Click any step to return to it.")
        tree = self.tree
        tree.delete(*tree.get_children())
        for i, state in enumerate(states):
            label = operation(states[i-1], state) if i else "Earliest available state"
            kind = "other"
            if label.startswith(("Connect", "Disconnect", "Arrange", "Rename")):
                kind = "wire"
            elif label.startswith(("Apply placement", "Clear copper", "Route copper", "Edit copper",
                                   "Restore automatic", "Enable", "Disable", "Toggle ground")) or " via · " in label:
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
