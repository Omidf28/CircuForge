"""Shared pin, symbol and wire geometry for editing and read-only probes."""
from circuforge.desktop.wire_layout import draw_wires
from circuforge.desktop.studio_theme import LIGHT
from circuforge.domain.diodes import DIODES
from circuforge.domain.schematic import COLS, ROWS, DRAW_COLS, DRAW_ROWS

INK, GREEN, ORANGE = "#132c3b", "#087868", "#c14b13"
W, H = 144, 112


def cell_size(canvas):
    return max(W, canvas.winfo_width() // COLS), max(H, canvas.winfo_height() // ROWS)


def rotate_symbol(canvas, part, pins, x, y):
    """Rotate the symbol about its centre and keep the terminal identities."""
    def point(u, v):
        for _ in range(part.turns):
            u, v = x-(v-y), y+(u-x)
        return u, v

    for pin in part.pins:
        pins[pin] = point(*pins[pin])
    for item in canvas.find_withtag("part:" + part.ref):
        coords = iter(canvas.coords(item))
        canvas.coords(item, *(n for u, v in zip(coords, coords) for n in point(u, v)))
        if canvas.type(item) == "arc":
            canvas.itemconfigure(item, start=-90*part.turns)
        elif canvas.type(item) == "text" and part.turns % 2:
            canvas.itemconfigure(item, angle=-90 if part.turns == 1 else 90)


def wire_path(a, b, w, h, index):
    """Escape a vertical terminal into the row gutter before changing columns."""
    def escape(x, y):
        dx, dy = x % w - w//2, y % h - h//2
        if abs(dx) > abs(dy):
            return [(x + (12 if dx > 0 else -12), y)]
        gutter = (y//h + int(dy > 0))*h
        # Keep the outermost edge inside the grid.
        gutter = min(max(2, gutter), DRAW_ROWS*h-2)
        return [(x, gutter), ((x//w)*w + (w-6 if dx > 0 else 6), gutter)]

    left, right = escape(*a), escape(*b)
    x, y = left[-1]
    u, v = right[-1]
    if (len(left) == len(right) == 1 and y == v and abs(a[0]-b[0]) < w
            and (b[0]-a[0])*(x-a[0]) > 0 and (x-a[0])*(u-b[0]) < 0):
        return a+b
    lane = max(a[1]//h, b[1]//h)*h + 4 + (index % 3)*3
    points = [a, *left, (x, lane), (u, lane), *reversed(right), b]
    return tuple(n for pair in points for n in pair)


def draw_schematic(c, sheet, selection=None, pending=None, tool=None, *, palette=None, group=(), editing=False, preview=None):
    ink, wire_color, highlight = INK, GREEN, ORANGE
    paper, grid, border = "white", "#b4ccd5", "#d7e4eb"
    if palette:
        ink, wire_color, highlight = palette.text, palette.accent, palette.warning
        paper, grid, border = palette.panel, palette.muted, palette.line
        c.configure(bg=palette.field, highlightbackground=border)
    c.delete("all")
    w, h = cell_size(c)
    c.create_rectangle(1, 1, DRAW_COLS*w-1, DRAW_ROWS*h-1, outline=border, dash=(4, 4))
    for col in range(DRAW_COLS):
        for row in range(DRAW_ROWS):
            x, y = col*w + w//2, row*h + h//2
            c.create_oval(x-2, y-2, x+2, y+2, fill=grid, outline="")
    pins = {}
    for part in sheet.parts:
        x, y = part.col*w + w//2, part.row*h + h//2
        selected = part.ref == selection or part.ref in group
        tag = "part:" + part.ref
        color = highlight if selected else ink
        c.create_rectangle(x-51, y-45, x+51, y+45, fill=paper,
                           outline=color if selected else border, tags=tag)
        if part.ref == "J1":
            c.create_text(x-33, y, text="J1", fill=color, tags=tag)
            for i, pin in enumerate(part.pins):
                py = y + (i-1)*28
                pins[pin] = x+51, py
                c.create_text(x+12, py, text=part.terminals[i], fill=color, tags=tag)
        elif part.ref == "P1":
            pins["P1.1"] = x+51, y
            c.create_text(x, y-15, text="P1", fill=color, tags=tag)
            c.create_text(x, y+9, text="+5 V DC", fill=wire_color, tags=tag)
        elif part.ref.startswith("T"):
            c.create_text(x, y-10, text=part.ref, fill=color, tags=tag)
            c.create_text(x, y+10, text="555", fill=wire_color, tags=tag)
            for i, (pin, name) in enumerate(zip(part.pins, part.terminals, strict=True)):
                side = -1 if i < 4 else 1
                py = y + ((i if i < 4 else 7-i)-1.5)*21
                pins[pin] = x+51*side, py
                c.create_text(x+32*side, py, text=name, font=("Segoe UI", 8), fill=color, tags=tag)
        elif part.ref.startswith("W"):
            a, wiper, b = part.pins
            pins[a], pins[wiper], pins[b] = (x-51,y), (x,y-45), (x+51,y)
            c.create_line(x-51,y,x-22,y,x-16,y-8,x-8,y+8,x,y-8,x+8,y+8,x+16,y-8,x+22,y,x+51,y,
                          fill=color, width=2, tags=tag)
            c.create_line(x,y-45,x-20+.4*int(part.value[:-1]),y-6,arrow="last",fill=color,width=2,tags=tag)
            c.create_text(x-29,y-26,text=part.ref,fill=color,tags=tag)
            c.create_text(x,y+25,text="100k  "+part.value,fill=wire_color,tags=tag)
        elif part.ref[0] in ("Q", "M", "U"):
            amp = part.ref.startswith("U")
            offsets = ((-51, -11), (-51, 11), (51, 0)) if amp else ((51, -15), (-51, 0), (51, 15))
            if part.powered_amp:
                # Keep both rail exits and labels clear of the output.
                offsets += ((28, 45), (28, -45))
            centre = x-17 if part.powered_amp else x
            value = part.value.removeprefix("Op amp ") if part.powered_amp else part.value
            c.create_text(centre, y-32, text=part.ref, fill=color, tags=tag)
            c.create_text(centre, y+32, text=value, fill=wire_color, tags=tag)
            for pin, label, (dx, dy) in zip(part.pins, part.terminals, offsets, strict=True):
                pins[pin] = x+dx, y+dy
                tx, ty = (dx, dy*.64) if abs(dy) > abs(dx) else (dx*.64, dy)
                if label == "OUT":
                    tx = 29
                c.create_text(x+tx, y+ty, text=label, fill=color, tags=tag)
            if amp:
                c.create_polygon(x-18, y-21, x-18, y+21, x+14, y,
                                 fill="", outline=color, width=2, tags=tag)
            elif part.ref.startswith("M"):
                c.create_line(x-21, y, x-9, y, fill=color, width=2, tags=tag)
                c.create_line(x-9, y-13, x-9, y+13, fill=color, width=2, tags=tag)
                for offset in (-11, 0, 11):
                    c.create_line(x-3, y+offset-4, x-3, y+offset+4, fill=color, width=3, tags=tag)
                for sign in (-1, 1):
                    c.create_line(x-3, y+11*sign, x+15, y+11*sign, x+15, y+15*sign,
                                  fill=color, width=2, tags=tag)
                c.create_line(x-3, y, x+15, y, arrow="first" if part.value == "NMOS" else "last",
                              fill=color, width=2, tags=tag)
                c.create_line(x+15, y, x+15, y+11, fill=color, width=2, tags=tag)
            else:
                c.create_line(x-8, y-15, x-8, y+15, width=3, fill=color, tags=tag)
                c.create_line(x-21, y, x-8, y, width=2, fill=color, tags=tag)
                for sign in (-1, 1):
                    c.create_line(x-8, y+sign*5, x+15, y+sign*15, width=2,
                                  arrow=("first" if part.value == "PNP" else "last") if sign == 1 else "none",
                                  fill=color, tags=tag)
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
                diode = DIODES[part.value]
                if diode.color:
                    c.create_oval(x-46, y+16, x-32, y+30, outline=diode.color, fill="#263a48",
                                  width=2, tags=(tag, "led:" + part.ref))
                    for dx in (0, 8):
                        c.create_line(x+4+dx, y-8, x+14+dx, y-18, fill=color, width=2,
                                      arrow="last", arrowshape=(5, 6, 2), tags=tag)
                elif diode.breakdown_v:
                    for sign in (-1, 1):
                        c.create_line(x+10, y+sign*12, x+10+sign*7, y+sign*16,
                                      fill=color, width=2, tags=tag)
                elif part.value == "Schottky":
                    for sign in (-1, 1):
                        c.create_line(x+10, y+sign*12, x+10+sign*6, y+sign*12,
                                      x+10+sign*6, y+sign*8, fill=color, width=2, tags=tag)
                for dx, label in zip((-34, 34), part.terminals, strict=True):
                    c.create_text(x+dx, y-12, text=label, fill=color, tags=tag)
            elif part.ref[0] in "SB":
                for sign in (-1, 1):
                    c.create_line(x+sign*51,y,x+sign*16,y,fill=color,width=2,tags=tag)
                if part.ref.startswith("S"):
                    end = y if part.value == "Closed" else y-16
                    c.create_line(x-16,y,x+16,end,fill=color,width=2,tags=tag)
                else:
                    bar = y if part.value == "Pressed" else y-9
                    c.create_line(x-17,bar,x+17,bar,fill=color,width=2,tags=tag)
                    c.create_line(x,bar-9,x,bar,fill=color,width=2,tags=tag)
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
        if part.turns:
            rotate_symbol(c, part, pins, x, y)
    if editing:
        draw_wires(c, sheet, pins, w, h, selection, palette or LIGHT, preview)
    else:
        for i, wire in enumerate(sheet.wires):
            a, b = wire
            c.create_line(*wire_path(pins[a], pins[b], w, h, i),
                          fill=highlight if wire == selection else wire_color,
                          width=4 if wire == selection else 2, tags=f"wire:{i}")
    if isinstance(selection, tuple):
        c.tag_raise(f"wire:{sheet.wires.index(selection)}")
    for pin, (x, y) in pins.items():
        c.create_oval(x-6, y-6, x+6, y+6, fill=highlight if pin == pending else wire_color,
                      outline=paper, tags="pin:" + pin)
    c.configure(cursor="crosshair" if pending or tool else "arrow")
    return pins
