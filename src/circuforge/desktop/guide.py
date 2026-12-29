"""Short directions for the currently visible tool group."""


PARTS = {
    "R": ("Resistor", "مقاومت"), "C": ("Capacitor", "خازن"),
    "L": ("Inductor", "سلف"), "D": ("Diode", "دیود"),
    "Q": ("BJT", "ترانزیستور"), "M": ("MOSFET", "ماسفت"), "U": ("Op amp", "تقویت کننده عملیاتی"),
    "J": ("Header", "کانکتور"), "P": ("+5 V rail", "تغذیه"),
}

TIPS = {
    "Draw": ("F full sheet   ·   Drag a wire up or down   ·   N name network   ·   W arrange wires   ·   Orange ring = open pin",
             "برای دیدن کل صفحه F را بزن. سیم را بالا یا پایین بکش. نام شبکه با N و مرتب‌سازی با W انجام می‌شود."),
    "capacity": ("Simulation only. This board supports up to 20 parts.",
                 "این برد حداکثر ۲۰ قطعه می‌پذیرد. شبیه‌سازی همچنان در دسترس است."),
    "Test": ("AC plots gain and phase. Transient shows waves over time. Meter measures voltage, current and power.",
             "پاسخ فرکانسی را با ابزار اول، شکل موج را با اسیلوسکوپ و ولتاژ و جریان را با مولتی‌متر ببین."),
    "PCB": ("Place parts and run Autoroute. Return to Test, then Meter for a heat map of the routed board.",
            "قطعات را بچین و مسیرکشی خودکار را اجرا کن. سپس در بخش آزمایش، مولتی‌متر را برای بررسی دما باز کن."),
    "unsupported": ("Boards support up to 20 parts, excluding inductors and op-amps. Use Test for this circuit.",
                    "برد حداکثر ۲۰ قطعه می‌پذیرد. سلف و آپ‌امپ هنوز فوت‌پرینت ندارند. این مدار را در بخش آزمایش بررسی کن."),
    "routed": ("Copper is ready. Run Meter in Test, then open Temperature and power limits → Heating / 3D.",
               "مسیرکشی انجام شد. در بخش آزمایش، مولتی‌متر را باز کن و از تنظیمات دما به نقشهٔ حرارتی برو."),
}
