"""Board outline presets and direct corner editing in the placement canvas."""

from math import dist
from tkinter import StringVar, ttk

from circuforge.domain.board_outline import edges, l_shape, rounded
from circuforge.domain.board_placement import BoardSize


def grid_segments(size, axis, value):
    """Clip a horizontal or vertical grid line by the even-odd rule."""
    cuts = []
    for a, b in edges(size.perimeter):
        if (a[axis] > value) != (b[axis] > value):
            f = (value-a[axis]) / (b[axis]-a[axis])
            cuts.append(a[1-axis] + f*(b[1-axis]-a[1-axis]))
    cuts.sort()
    for low, high in zip(cuts[::2], cuts[1::2]):
        yield (value, low, value, high) if axis == 0 else (low, value, high, value)


class OutlineEditor(ttk.Frame):
    def __init__(self, parent, redraw):
        super().__init__(parent)
        self.redraw = redraw
        self.drag = None
        self.mode = StringVar(self, "Keep shape")
        self.first = StringVar(self, "4")
        self.second = StringVar(self, "8")
        ttk.Label(self, text="Outline").pack(side="left")
        self.selector = ttk.Combobox(self, state="readonly", width=16, textvariable=self.mode, values=(
            "Keep shape", "Rectangle", "Rounded", "L · Bottom right", "L · Bottom left",
            "L · Top right", "L · Top left", "Edit edges",
        ))
        self.selector.pack(side="left", padx=5)
        self.params = ttk.Frame(self)
        self.label = ttk.Label(self.params)
        self.label.pack(side="left")
        self.entry = ttk.Entry(self.params, textvariable=self.first, width=7)
        self.entry.pack(side="left", padx=4)
        self.depth = ttk.Frame(self.params)
        ttk.Label(self.depth, text="Cut H").pack(side="left")
        ttk.Entry(self.depth, textvariable=self.second, width=7).pack(side="left", padx=4)
        ttk.Label(self.params, text="mm").pack(side="right")
        self.hint = ttk.Label(self, text="Drag corners or midpoints · Right-click removes a corner")
        self.selector.bind("<<ComboboxSelected>>", self.changed)

    def changed(self, event=None):
        self.drag = None
        mode = self.mode.get()
        self.params.pack_forget()
        self.depth.pack_forget()
        self.hint.pack_forget()
        if mode.startswith("L ·") or mode == "Rounded":
            self.label.configure(text="Radius" if mode == "Rounded" else "Cut W")
            self.params.pack(side="left")
            if mode != "Rounded":
                self.depth.pack(side="left")
        elif mode == "Edit edges":
            self.hint.pack(side="left")
        self.redraw()

    def size(self, old, width, height):
        mode = self.mode.get()
        if mode == "Rounded":
            points = rounded(width, height, float(self.first.get()))
        elif mode.startswith("L ·"):
            points = l_shape(width, height, float(self.first.get()), float(self.second.get()), mode[4:])
        elif mode == "Rectangle":
            points = ()
        else:
            points = tuple((round(x*width/old.width_mm, 3), round(y*height/old.height_mm, 3))
                           for x, y in old.vertices)
        return BoardSize(width_mm=width, height_mm=height, vertices=points)

    @property
    def editing(self):
        return self.mode.get() == "Edit edges" and bool(self.master.winfo_manager())

    def handles(self, size, xy):
        for i, (a, b) in enumerate(edges(size.perimeter)):
            yield i, False, xy(*a)
            if dist(xy(*a), xy(*b)) >= 24:
                yield i, True, xy((a[0]+b[0])/2, (a[1]+b[1])/2)

    def draw(self, canvas, size, xy):
        if not self.editing:
            return
        for _, mid, (x, y) in self.handles(size, xy):
            r = 4 if mid else 5
            canvas.create_oval(x-r, y-r, x+r, y+r, outline="#182e3d",
                               fill="#80efff" if mid else "#ffc455", tags=("outline-handle",))

    def pick(self, size, xy, event):
        options = [(dist((event.x, event.y), pos), i, mid) for i, mid, pos in self.handles(size, xy)]
        gap, i, mid = min(options)
        self.drag = (i, mid) if gap <= 8 else None

    def modified(self, size, point):
        i, mid = self.drag
        points = list(size.perimeter)
        if point is None:
            if not mid:
                points.pop(i)
        elif mid:
            points.insert(i+1, point)
        else:
            points[i] = point
        return points
