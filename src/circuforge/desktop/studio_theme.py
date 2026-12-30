"""Session-local styles for the design workspace. Instrument scales stay independent."""
from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk


@dataclass(frozen=True)
class Palette:
    page: str
    panel: str
    field: str
    text: str
    muted: str
    accent: str
    warning: str
    line: str
    button: str
    hover: str
    blue: str


LIGHT = Palette("#f1f5f9", "#ffffff", "#f4f8fa", "#172b42", "#50657a", "#076c67",
                "#ab410e", "#bfd1d9", "#e7eef4", "#d4e4ee", "#315fa8")
DARK = Palette("#0e1724", "#192638", "#111e2e", "#edf5fc", "#b2c5d8", "#63e2cd",
               "#ffb677", "#425a70", "#263a50", "#354f69", "#92bcff")
ACTION = "#076c67"

# Centre lines in a 20-unit square. Render at the current Tk font scale.
_PATHS = {
    "T": ((5,2,15,2,15,18,5,18,5,2), (1,6,5,6), (1,14,5,14), (15,6,19,6), (15,14,19,14)),
    "W": ((1,13,4,13,4,10,16,10,16,16,4,16,4,13), (10,1,10,9), (7,6,10,9,13,6)),
    "S": ((1,13,5,13,15,5), (15,13,19,13)),
    "B": ((1,14,6,14), (14,14,19,14), (4,9,16,9), (10,3,10,9)),
    "R": ((1,10,4,10,6,5,9,15,12,5,15,15,17,10,19,10),),
    "C": ((1,10,8,10), (8,3,8,17), (12,3,12,17), (12,10,19,10)),
    "L": ((1,13,1,9,2,6,6,6,7,9,7,13,7,9,8,6,12,6,13,9,13,13,13,9,14,6,18,6,19,9,19,13),),
    "D": ((1,10,6,10), (6,4,6,16,14,10,6,4), (14,4,14,16), (14,10,19,10)),
    "M": ((1,10,7,10), (7,4,7,16), (10,3,10,17), (16,1,16,5,10,5), (10,15,16,15,16,19)),
    "Q": ((1,10,7,10), (7,4,7,16), (16,1,16,4,7,9), (7,11,16,16,16,19),
          (11,16,16,16,14,12)),
    "U": ((4,2,4,18,17,10,4,2), (1,6,4,6), (1,14,4,14), (17,10,20,10),
          (6,8,10,8), (8,6,8,10), (6,12,10,12)),
    "J": ((4,2,16,2,16,18,4,18,4,2), (8,6,12,6), (8,10,12,10), (8,14,12,14)),
    "P": ((3,5,17,5), (10,5,10,18)),
    "new": ((5,2,12,2,16,6,16,18,5,18,5,2), (12,2,12,6,16,6), (8,12,13,12), (10.5,9.5,10.5,14.5)),
    "open": ((2,15,2,4,8,4,10,6,17,6,17,9), (2,16,5,9,19,9,16,16,2,16)),
    "save": ((3,2,14,2,18,6,18,18,3,18,3,2), (7,2,7,7,13,7,13,2), (7,18,7,11,14,11,14,18)),
    "undo": ((8,4,3,9,8,14), (3,9,12,9,15,10,17,13,17,16)),
    "board": ((2,3,18,3,18,17,2,17,2,3), (5,8,9,8,11,6,15,6), (5,14,8,14,11,11,15,11)),
    "draw": ((2,10,5,10,7,5,10,15,13,5,15,10,18,10),),
    "cube": ((2,6,10,2,18,6,18,14,10,18,2,14,2,6,10,10,18,6), (10,10,10,18)),
    "test": ((2,3,18,3,18,17,2,17,2,3), (4,11,7,11,9,6,12,14,14,10,16,10)),
    "tools": ((2,3,18,3,18,17,2,17,2,3), (12,3,12,17), (14,7,16,7), (14,10,16,10)),
}


class StudioTheme:
    def __init__(self, root):
        self.root = root
        self.style = ttk.Style(root)
        self.colors = LIGHT
        self._images = {}
        self.configure()

    def icon(self, name):
        from PIL import Image, ImageDraw, ImageTk
        color = self.colors.text
        if name in ("R", "C", "L"):
            color = self.colors.accent
        elif name in ("Q", "M", "D", "U"):
            color = self.colors.blue
        elif name in ("P", "J"):
            color = self.colors.warning
        size = max(16, round(self.root.winfo_fpixels("13p")))
        key = name, color, size
        if key in self._images:
            return self._images[key]
        img = Image.new("RGBA", (80, 80))
        pen = ImageDraw.Draw(img)
        if name == "moon":
            pen.ellipse((9, 9, 70, 70), fill=color)
            pen.ellipse((28, 0, 79, 51), fill=(0, 0, 0, 0))
        elif name == "sun":
            pen.ellipse((23, 23, 57, 57), outline=color, width=6)
            for x, y in ((0, 1), (1, 0), (1, 1), (-1, 1)):
                for sign in (-1, 1):
                    scale = sign * (.71 if x and y else 1)
                    pen.line([(40+x*r*scale, 40+y*r*scale) for r in (25, 36)], fill=color, width=6)
        else:
            for path in _PATHS["undo" if name == "redo" else name]:
                pen.line([v*4 for v in path], fill=color, width=6, joint="curve")
            if name == "redo":
                img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        icon = ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS), master=self.root)
        self._images[key] = icon
        return icon

    def toggle(self):
        self.colors = DARK if self.colors is LIGHT else LIGHT
        self.configure()

    def configure(self):
        p, s = self.colors, self.style
        for kind in ("TFrame", "TLabel", "TCheckbutton", "TNotebook", "TSeparator"):
            s.configure("Studio."+kind, background=p.panel, foreground=p.text, bordercolor=p.line)
        s.map("Studio.TCheckbutton", background=[("active", p.button)],
              foreground=[("disabled", p.muted)], indicatorbackground=[("selected", p.accent), ("!selected", p.field)])
        for kind in ("TButton", "TMenubutton", "TNotebook.Tab"):
            name = "Studio."+kind
            s.configure(name, background=p.button, foreground=p.text, bordercolor=p.line,
                        lightcolor=p.button, darkcolor=p.button, focuscolor=p.accent, arrowcolor=p.text)
            s.map(name, background=[("selected", ACTION), ("pressed", p.hover), ("active", p.hover)],
                  foreground=[("disabled", p.muted), ("selected", "white"), ("!disabled", p.text)])
        for kind in ("TEntry", "TCombobox"):
            name = "Studio."+kind
            s.configure(name, fieldbackground=p.field, foreground=p.text, insertcolor=p.text,
                        arrowcolor=p.text, background=p.button, bordercolor=p.line, lightcolor=p.field,
                        darkcolor=p.field, selectbackground=ACTION, selectforeground="white")
            s.map(name, fieldbackground=[("disabled", p.panel), ("readonly", p.field)],
                  foreground=[("disabled", p.muted), ("!disabled", p.text)],
                  bordercolor=[("focus", p.accent)], background=[("active", p.hover)])

    def apply(self, widget):
        """Style only the registered workspace, skipping independent result windows."""
        if widget.winfo_toplevel() is widget:
            return
        p = self.colors
        if isinstance(widget, ttk.Widget):
            kind = widget.winfo_class()
            if kind in ("TFrame", "TLabel", "TCheckbutton", "TNotebook", "TSeparator",
                        "TButton", "TMenubutton", "TEntry", "TCombobox") and not widget.cget("style"):
                widget.configure(style="Studio."+kind)
            if isinstance(widget, ttk.Label):
                color = str(widget.cget("foreground"))
                if color in ("#087868", LIGHT.accent, DARK.accent):
                    widget.configure(foreground=p.accent)
                elif color in ("#40576c", LIGHT.muted, DARK.muted):
                    widget.configure(foreground=p.muted)
            if hasattr(widget, "studio_icon"):
                name = widget.studio_icon
                if name == "theme":
                    name = "sun" if p is DARK else "moon"
                    widget.configure(text="Light   F7" if p is DARK else "Dark   F7")
                widget.configure(image=self.icon(name), compound="left")
        elif isinstance(widget, (tk.Frame, tk.Label, tk.Canvas)):
            background = str(widget.cget("background"))
            if background in ("white", LIGHT.panel, DARK.panel, LIGHT.page, DARK.page):
                widget.configure(background=p.page if background in (LIGHT.page, DARK.page) else p.panel)
                if isinstance(widget, tk.Label):
                    widget.configure(foreground=p.text if str(widget.cget("fg")) in
                                     (LIGHT.text, DARK.text) else p.muted)
        elif isinstance(widget, tk.Listbox):
            widget.configure(bg=p.field, fg=p.text, selectbackground=ACTION,
                             selectforeground="white", highlightbackground=p.line)
        for child in widget.winfo_children():
            self.apply(child)

    def paint_plot(self, canvas):
        """Change artist colours in place, retaining zoom and the stored measurement."""
        p = self.colors
        canvas.figure.set_facecolor(p.panel)
        lines = {"Measured ngspice": p.accent, "Target cutoff": p.muted,
                 "Measured cutoff": p.warning, "Feasible boundary": p.accent,
                 "Target interval": p.muted, "Predicted cutoff range": p.blue}
        for axis in canvas.figure.axes:
            axis.set_facecolor(p.panel)
            axis.tick_params(which="both", colors=p.muted, grid_color=p.muted)
            for spine in axis.spines.values():
                spine.set_color(p.line)
            for text in (axis.xaxis.label, axis.yaxis.label, axis.title, *axis.texts):
                text.set_color(p.muted)
            for artist in (*axis.lines, *axis.patches):
                if artist.get_label() in lines:
                    artist.set_color(lines[artist.get_label()])
            for artist in axis.collections:
                artist.set_facecolor(p.warning if artist.get_label() == "Selected pair exceeds target" else p.accent)
            legend = axis.get_legend()
            if legend:
                for text, sample in zip(legend.get_texts(), legend.legend_handles):
                    text.set_color(p.text)
                    if text.get_text() in lines:
                        sample.set_color(lines[text.get_text()])
        canvas.draw_idle()


def icon_button(parent, icon, **kwargs):
    button = ttk.Button(parent, **kwargs)
    button.studio_icon = icon
    return button
