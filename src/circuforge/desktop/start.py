"""Task launcher with local, optional Persian descriptions."""
import tkinter as tk
from tkinter import ttk

BG, INK, MUTED, TEAL = "#f1f5f9", "#172b42", "#50657a", "#087f79"


def _symbol(c, kind, accent, palette):
    """Small original line diagrams, independent of icon fonts and image files."""
    c.delete("all")
    c.configure(bg=palette.panel)
    if kind == "Filter":
        c.create_line(4, 4, 4, 43, 100, 43, fill="#acbecb")
        c.create_line(6, 9, 37, 9, 47, 10, 55, 14, 95, 39, smooth=True, width=3, fill=accent)
        c.create_line(55, 14, 55, 43, dash=(3, 3), fill=palette.muted)
        c.create_oval(51, 10, 59, 18, fill=palette.panel, outline=accent, width=2)
    elif kind == "Schematic":
        c.create_line(5, 14, 22, 14, 27, 7, 35, 21, 43, 7, 51, 21, 56, 14, 99, 14,
                      width=2, fill=accent)
        c.create_line(77, 14, 77, 26, fill=accent, width=2)
        for y in (26, 32):
            c.create_line(65, y, 89, y, fill=accent, width=2)
        c.create_line(77, 32, 77, 43, 5, 43, fill=accent, width=2)
        c.create_oval(74, 11, 80, 17, fill=accent, outline="")
    else:
        c.create_rectangle(4, 4, 98, 44, outline=accent, width=2)
        for y in (15, 32):
            c.create_line(16, y, 42, y, 53, y-7, 84, y-7, fill=accent, width=2)
            for x, v in ((16, y), (84, y-7)):
                c.create_oval(x-4, v-4, x+4, v+4, fill=palette.panel, outline=accent, width=2)
    return c


class StartPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.columnconfigure((0, 1, 2), weight=1, uniform="task")
        self.guides = []
        self.symbols = {}
        self.buttons = {}
        self.title = tk.Label(self, text="What would you like to do?", bg=BG, fg=INK,
                              font=("Segoe UI", 17, "bold"))
        self.title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
        tasks = (
            ("Filter", "Design an RC filter", "Set a cutoff or enter R and C. Check the measured frequency response.",
             "فرکانس قطع یا مقدار مقاومت و خازن را وارد کن و پاسخ فرکانسی فیلتر را ببین.",
             "Open filter designer", app.show_filter),
            ("Schematic", "Build a circuit", "Edit a two-stage filter or choose New for a blank sheet. Wire, simulate and lay out your own PCB.",
             "مدار آماده را ویرایش کن یا با گزینهٔ جدید از صفر شروع کن. قطعات را وصل کن و برد خودت را بساز.",
             "Open schematic", app.open_schematic),
            ("Board", "Practice PCB layout", "Use the fixed reference RC board to try routing, 3D inspection and manufacturing exports.",
             "روی برد نمونهٔ ثابت، مسیرکشی، نمایش سه‌بعدی و خروجی ساخت را تمرین کن.",
             "Open reference board", app.open_reference_board))
        for i, (key, title, en, fa, action, command) in enumerate(tasks):
            card = tk.Frame(self, bg="white", padx=17, pady=14)
            card.grid(row=1, column=i, sticky="nsew", padx=(0 if not i else 6, 0 if i == 2 else 6))
            symbol = tk.Canvas(card, width=104, height=48, highlightthickness=0)
            symbol.pack(anchor="w")
            self.symbols[key] = symbol
            tk.Label(card, text=title, font=("Segoe UI", 13, "bold"), fg=INK,
                     bg="white").pack(anchor="w", pady=(8, 3))
            desc = tk.Label(card, fg=MUTED, bg="white", wraplength=258, font=("Segoe UI", 10))
            desc.pack(fill="x")
            self.guides.append((desc, en, fa))
            button = ttk.Button(card, text=action, command=command, style="Task.TButton")
            button.pack(side="bottom", fill="x", pady=(20, 0))
            self.buttons[key] = button
        self.examples = tk.Label(self, bg=BG, fg=INK, font=("Segoe UI", 11, "bold"))
        self.examples.grid(row=2, column=0, columnspan=3, sticky="w", pady=(14, 5))
        for i, (name, label, mode) in enumerate((
                ("Two-stage RC", "RC ladder   /   Frequency response", "Test"),
                ("Half-wave rectifier", "Diode   /   Oscilloscope", "Test"),
                ("Resistor overload", "Overload   /   PCB heat map", "PCB"))):
            button = ttk.Button(self, text=label, command=lambda n=name, m=mode: app.open_schematic(n, m))
            button.grid(row=3, column=i, sticky="ew", padx=(0 if not i else 6, 0 if i == 2 else 6))
            self.buttons[name] = button
        self.saved = tk.Frame(self, bg=BG)
        self.saved.grid(row=4, column=0, columnspan=3, sticky="w", pady=(18, 0))
        tk.Label(self.saved, text="Saved RC results", fg=INK, bg=BG,
                 font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 12))
        self.language(False)

    def paint_symbols(self, palette):
        for key, accent in (("Filter", palette.accent), ("Schematic", palette.blue), ("Board", palette.warning)):
            _symbol(self.symbols[key], key, accent, palette)

    def language(self, persian):
        self.title.configure(text="از کجا شروع کنیم؟" if persian else "What would you like to do?")
        self.examples.configure(text="شروع با مدار آماده" if persian else "Try a working example")
        for label, en, fa in self.guides:
            label.configure(text=fa if persian else en, anchor="e" if persian else "w",
                            justify="right" if persian else "left")
