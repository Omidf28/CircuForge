"""Shared pin, symbol and wire geometry for editing and read-only probes."""
from circuforge.domain.schematic import COLS, ROWS, PORTS, TERMINALS

INK, GREEN, ORANGE = "#132c3b", "#087868", "#c14b13"
W, H = 144, 112


def cell_size(canvas):
    return max(W, canvas.winfo_width() // COLS), max(H, canvas.winfo_height() // ROWS)


def draw_schematic(c, sheet, selection=None, pending=None, tool=None, *, palette=None):
    ink, wire_color, highlight = INK, GREEN, ORANGE
    paper, grid, border = "white", "#b4ccd5", "#d7e4eb"
    if palette:
        ink, wire_color, highlight = palette.text, palette.accent, palette.warning
        paper, grid, border = palette.panel, palette.muted, palette.line
        c.configure(bg=palette.field, highlightbackground=border)
    c.delete("all")
    w, h = cell_size(c)
    for col in range(COLS):
        for row in range(ROWS):
            x, y = col*w + w//2, row*h + h//2
            c.create_oval(x-2, y-2, x+2, y+2, fill=grid, outline="")
    pins = {}
    for part in sheet.parts:
        x, y = part.col*w + w//2, part.row*h + h//2
        selected = part.ref == selection
        tag = "part:" + part.ref
        color = highlight if selected else ink
        c.create_rectangle(x-51, y-45, x+51, y+45, fill=paper,
                           outline=color if selected else border, tags=tag)
        if part.ref == "J1":
            c.create_text(x-33, y, text="J1", fill=color, tags=tag)
            for i, pin in enumerate(part.pins):
                py = y + (i-1)*28
                pins[pin] = x+51, py
                c.create_text(x+12, py, text=PORTS[pin], fill=color, tags=tag)
        elif part.ref == "P1":
            pins["P1.1"] = x+51, y
            c.create_text(x, y-15, text="P1", fill=color, tags=tag)
            c.create_text(x, y+9, text="+5 V DC", fill=wire_color, tags=tag)
        elif part.ref[0] in ("Q", "U"):
            amp = part.ref.startswith("U")
            offsets = ((-51, -11), (-51, 11), (51, 0)) if amp else ((51, -15), (-51, 0), (51, 15))
            c.create_text(x, y-32, text=part.ref, fill=color, tags=tag)
            c.create_text(x, y+32, text=part.value, fill=wire_color, tags=tag)
            for pin, label, (dx, dy) in zip(part.pins, TERMINALS[part.ref[0]], offsets):
                pins[pin] = x+dx, y+dy
                c.create_text(x+dx*.64, y+dy, text=label, fill=color, tags=tag)
            if amp:
                c.create_polygon(x-18, y-21, x-18, y+21, x+18, y,
                                 fill="", outline=color, width=2, tags=tag)
            else:
                c.create_line(x-8, y-15, x-8, y+15, width=3, fill=color, tags=tag)
                c.create_line(x-21, y, x-8, y, width=2, fill=color, tags=tag)
                for sign in (-1, 1):
                    c.create_line(x-8, y+sign*5, x+15, y+sign*15, width=2,
                                  arrow="last" if sign == 1 else "none", fill=color, tags=tag)
        else:
            pins[part.pins[0]], pins[part.pins[1]] = (x-51, y), (x+51, y)
            c.create_text(x, y-26, text=part.ref, fill=color, font=("Segoe UI", 11, "bold"), tags=tag)
            c.create_text(x, y+25, text=part.value, fill=wire_color, tags=tag)
            if part.ref.startswith("R"):
                c.create_line(x-51,y,x-22,y,x-16,y-9,x-8,y+9,x,y-9,x+8,y+9,
                              x+16,y-9,x+22,y,x+51,y, fill=color, width=2, tags=tag)
            elif part.ref.startswith("D"):
                c.create_line(x-51, y, x+51, y, fill=color, width=2, tags=tag)
                c.create_polygon(x-12, y-13, x-12, y+13, x+10, y, fill=color, tags=tag)
                c.create_line(x+10, y-13, x+10, y+13, fill=color, width=3, tags=tag)
                for dx, label in zip((-34, 34), TERMINALS["D"]):
                    c.create_text(x+dx, y-12, text=label, fill=color, tags=tag)
            elif part.ref.startswith("L"):
                for dx in (-24, -12, 0, 12):
                    c.create_arc(x+dx, y-10, x+dx+12, y+10, start=0, extent=180,
                                 style="arc", outline=color, width=2, tags=tag)
                for sign in (-1, 1):
                    c.create_line(x+sign*51, y, x+sign*24, y, fill=color, width=2, tags=tag)
            else:
                for sign in (-1, 1):
                    c.create_line(x+sign*51, y, x+sign*5, y, fill=color, width=2, tags=tag)
                    c.create_line(x+sign*5, y-12, x+sign*5, y+12, fill=color, width=3, tags=tag)
    for i, wire in enumerate(sheet.wires):
        a, b = wire
        x, y = pins[a]
        u, v = pins[b]
        # Leave each terminal horizontally, turn in the cell gutters.
        left = x + (-12 if x % w < w//2 else 12)
        right = u + (-12 if u % w < w//2 else 12)
        lane = max(y//h, v//h)*h + 4 + (i % 3)*3
        path = (left, y, left, lane, right, lane, right, v)
        if y == v and 0 < (u-x)*(left-x) and (left-x)*(right-u) < 0 and abs(u-x) < w:
            path = ()
        c.create_line(x, y, *path, u, v, fill=highlight if wire == selection else wire_color,
                      width=4 if wire == selection else 2, tags=f"wire:{i}")
    if isinstance(selection, tuple):
        c.tag_raise(f"wire:{sheet.wires.index(selection)}")
    for pin, (x, y) in pins.items():
        c.create_oval(x-6, y-6, x+6, y+6, fill=highlight if pin == pending else wire_color,
                      outline=paper, tags="pin:" + pin)
    c.configure(cursor="crosshair" if pending or tool else "arrow")
    return pins
