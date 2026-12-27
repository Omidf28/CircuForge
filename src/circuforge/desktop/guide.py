"""Short directions for the currently visible tool group."""


PARTS = {
    "R": ("Resistor", "مقاومت"), "C": ("Capacitor", "خازن"),
    "L": ("Inductor", "سلف"), "D": ("Diode", "دیود"),
    "Q": ("NPN", "ترانزیستور"), "U": ("Op amp", "تقویت کننده عملیاتی"),
    "J": ("Header", "کانکتور"), "P": ("+5 V rail", "تغذیه"),
}

TIPS = {
    "Draw": ("F shows all 10 × 8 cells. Drag to snap between pins. Orange rings mark unwired pins. Esc cancels.",
             "برای دیدن کل صفحه F را بزن. از پایه‌ای به پایهٔ دیگر بکش. حلقهٔ نارنجی یعنی پایه هنوز سیم ندارد."),
    "capacity": ("Simulation only. This board supports up to 20 parts.",
                 "این برد حداکثر ۲۰ قطعه می‌پذیرد. شبیه‌سازی همچنان در دسترس است."),
    "Test": ("AC plots gain and phase. Transient shows waves over time. Meter measures voltage, current and power.",
             "پاسخ فرکانسی را با ابزار اول، شکل موج را با اسیلوسکوپ و ولتاژ و جریان را با مولتی‌متر ببین."),
    "PCB": ("Place parts and run Autoroute. Return to Test, then Meter for a heat map of the routed board.",
            "قطعات را بچین و مسیرکشی خودکار را اجرا کن. سپس در بخش آزمایش، مولتی‌متر را برای بررسی دما باز کن."),
    "unsupported": ("Only resistors, capacitors and the J1 header have board footprints. Use Test for this circuit.",
                    "برد فعلاً فقط از مقاومت، خازن و کانکتور پشتیبانی می‌کند. این مدار را در بخش آزمایش بررسی کن."),
    "routed": ("Copper is ready. Run Meter in Test, then open Temperature and power limits → Heating / 3D.",
               "مسیرکشی انجام شد. در بخش آزمایش، مولتی‌متر را باز کن و از تنظیمات دما به نقشهٔ حرارتی برو."),
}
