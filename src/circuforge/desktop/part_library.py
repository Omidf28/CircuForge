"""Visual filter and pointer gestures for the typed schematic library."""
from tkinter import ttk

from circuforge.desktop.guide import PARTS
from circuforge.domain.diodes import DIODES
from circuforge.desktop.studio_theme import icon_button
from circuforge.domain.schematic import CONTROLS, DEFAULTS, OP_AMPS, TRANSISTORS

GROUPS = {"All parts": "".join(PARTS), "Passives": "RCL", "Semiconductors & ICs": "DQMU",
          "Ports & power": "JP", "Timers & controls": "TWSB"}
ALIASES = {"R": "ohm resistance", "C": "capacitance", "L": "coil inductance",
           "D": "زنر زینر شاتکی ال ای دی قرمز نارنجی زرد سبز آبی سفید",
           "M": "MOS FET n-channel p-channel ماس فت",
           "Q": "transistor", "U": "operational amplifier اپ امپ آپ امپ",
           "T": "timer astable", "W": "potentiometer variable resistor ولوم",
           "S": "SPST toggle", "B": "pushbutton momentary شستی",
           "J": "connector vin vout gnd هدر", "P": "power supply منبع"}
PRESETS = {"D": tuple(DIODES), "U": OP_AMPS, **TRANSISTORS, **CONTROLS,
           "R": ("100", "220", "470", "1k", "4.7k", "10k", "100k", "1M"),
           "C": ("10p", "1n", "10n", "100n", "1u", "10u", "100u"),
           "L": ("10u", "100u", "1m", "10m", "100m")}
UNITS = {"R": "Resistance (Ω)", "C": "Capacitance (F)", "L": "Inductance (H)",
         "D": "Diode model", "Q": "BJT model", "M": "MOSFET model", "U": "Op amp package",
         "W": "Wiper from A (100 kΩ)", "S": "Contact", "B": "Contact"}


def normalize(text):
    text = text.casefold().translate(str.maketrans("يك", "یک"))
    return "".join(c for c in text if not c.isspace() and c not in "-\u200c")


def matches(kind, query):
    needle = normalize(query)
    if needle.upper() in PARTS:
        return kind == needle.upper()
    return any(needle in normalize(label) for label in
               (*PARTS[kind], DEFAULTS[kind], ALIASES.get(kind, ""), *PRESETS.get(kind, ())))


def pin_summary(sheet, part):
    connected = {pin for wire in sheet.wires for pin in wire}
    count = sum(pin in connected for pin in part.pins)
    wired = f"{count}/{len(part.pins)} wired"
    if part.ref.startswith("T"):
        return f"1 GND   2 TRIG   3 OUT   4 RST\n5 CV   6 THR   7 DIS   8 VCC\n{wired}   ·   5 V"
    if part.powered_amp:
        labels = dict(zip(part.pins, part.terminals, strict=True))
        pads = "  ".join(f"{i} {labels[pin]}" for i, pin in enumerate(part.pad_pins, 1) if pin)
        return f"PCB pads   {pads}\n{wired}   ·   V− to GND   ·   V+ to P1"
    scope = "PCB" if part.supports_pcb else "Sim only"
    return f"{' / '.join(part.terminals)}   ·   {wired}   ·   {scope}"


class PartPicker(ttk.Frame):
    """The pressed button retains Tk's implicit pointer grab until release."""

    def __init__(self, parent, arm, preview, drop):
        super().__init__(parent)
        self.preview = preview
        self.drop = drop
        self.gesture = None
        self.dragging = False
        self.columnconfigure((0, 1), weight=1, uniform="part")
        self.group = ttk.Combobox(self, state="readonly", values=tuple(GROUPS), width=20)
        self.group.current(0)
        self.group.grid(row=0, columnspan=2, sticky="ew", pady=(0, 3))
        self.group.bind("<<ComboboxSelected>>", lambda _: self.filter(self.query))
        self.buttons = {}
        for kind, (title, _) in PARTS.items():
            button = self.buttons[kind] = icon_button(
                self, kind, text=f" {kind}  {title}", width=-9, command=lambda k=kind: arm(k))
            button.bind("<ButtonPress-1>", lambda e, k=kind: self.begin(k, e))
            button.bind("<B1-Motion>", self.move)
            button.bind("<ButtonRelease-1>", self.finish)
        self.reserve_width()
        self.empty = ttk.Label(self, text="No match. Try All parts.")
        self.filter("")

    def reserve_width(self):
        # Keep the schematic grid stable as the search results change.
        width = max(button.winfo_reqwidth() for button in self.buttons.values()) + 2
        self.columnconfigure((0, 1), minsize=width)

    def filter(self, query):
        self.cancel()
        self.query = query
        self.empty.grid_remove()
        count = 0
        for key, button in self.buttons.items():
            if key not in GROUPS[self.group.get()] or not matches(key, query):
                button.grid_remove()
                continue
            button.grid(row=1+count//2, column=count%2, sticky="ew", pady=1, padx=1)
            count += 1
        if not count:
            self.empty.grid(row=1, column=0, columnspan=2, pady=4)

    def begin(self, kind, event):
        self.cancel()
        self.gesture = kind, event.x_root, event.y_root
        self.buttons[kind].state(["pressed"])
        return "break"

    def move(self, event):
        if self.gesture:
            kind, x, y = self.gesture
            if self.dragging or max(abs(event.x_root-x), abs(event.y_root-y)) >= 5:
                self.dragging = True
                self.buttons[kind].configure(cursor="crosshair")
                self.preview(kind, event)
        return "break"

    def cancel(self):
        if self.gesture:
            button = self.buttons[self.gesture[0]]
            button.state(["!pressed"])
            button.configure(cursor="")
            self.gesture = None
            self.dragging = False
            self.preview(None, None)

    def finish(self, event):
        if self.gesture:
            self.move(event)
            kind = self.gesture[0]
            dragging = self.dragging
            self.cancel()
            if dragging:
                self.drop(kind, event)
            else:
                button = self.buttons[kind]
                if (0 <= event.x < button.winfo_width() and 0 <= event.y < button.winfo_height()):
                    button.invoke()
        return "break"
