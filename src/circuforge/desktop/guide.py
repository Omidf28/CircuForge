"""Short directions for the currently visible tool group."""
from tkinter import ttk


PARTS = {
    "R": ("Resistor", "مقاومت"), "C": ("Capacitor", "خازن"),
    "L": ("Inductor", "سلف"), "D": ("Diode", "دیود"),
    "Q": ("NPN", "ترانزیستور"), "U": ("Op amp", "تقویت کننده عملیاتی"),
    "J": ("Header", "کانکتور"), "P": ("+5 V rail", "تغذیه"),
}

TIPS = {
    "Draw": ("Click two pins to connect them. Drag a symbol to move it. Wire crossings do not join. Esc cancels.",
             "برای اتصال روی دو پایه کلیک کن. قطعه را با ماوس جابه‌جا کن. تقاطع سیم‌ها اتصال نیست."),
    "Test": ("AC plots gain and phase. Transient shows waves over time. Meter measures voltage, current and power.",
             "پاسخ فرکانسی را با ابزار اول، شکل موج را با اسیلوسکوپ و ولتاژ و جریان را با مولتی‌متر ببین."),
    "PCB": ("Place parts and run Autoroute. Return to Test, then Meter for a heat map of the routed board.",
            "قطعات را بچین و مسیرکشی خودکار را اجرا کن. سپس در بخش آزمایش، مولتی‌متر را برای بررسی دما باز کن."),
    "unsupported": ("Only resistors, capacitors and the J1 header have board footprints. Use Test for this circuit.",
                    "برد فعلاً فقط از مقاومت، خازن و کانکتور پشتیبانی می‌کند. این مدار را در بخش آزمایش بررسی کن."),
    "routed": ("Copper is ready. Run Meter in Test, then open Temperature and power limits → Heating / 3D.",
               "مسیرکشی انجام شد. در بخش آزمایش، مولتی‌متر را باز کن و از تنظیمات دما به نقشهٔ حرارتی برو."),
}


class PartPicker(ttk.Frame):
    def __init__(self, parent, arm):
        super().__init__(parent)
        self.columnconfigure((0, 1), weight=1, uniform="part")
        self.buttons = {}
        for kind, (title, _) in PARTS.items():
            self.buttons[kind] = ttk.Button(self, text=f"{kind}   {title}", width=11,
                                            command=lambda k=kind: arm(k))
        self.empty = ttk.Label(self, text="No match. Try R, C or diode.")
        self.filter("")

    def filter(self, query):
        query = " ".join(query.casefold().split())
        self.empty.grid_remove()
        count = 0
        exact = query.upper() in PARTS
        for key, button in self.buttons.items():
            title, fa = PARTS[key]
            match = query.upper() == key if exact else query in title.lower() or query in fa
            if not match:
                button.grid_remove()
                continue
            button.grid(row=count//2, column=count%2, sticky="ew", pady=1, padx=1)
            count += 1
        if not count:
            self.empty.grid(row=0, column=0, columnspan=2, pady=4)
