"""Compact placement and property controls for the virtual breadboard."""
from tkinter import ttk

from circuforge.domain.diodes import DIODES
from circuforge.domain.schematic import CONTROLS, DEFAULTS

LIBRARY = {
    "Signal ports J1": "J", "+5 V supply": "P", "NE555": "T",
    "Resistor": "R", "Capacitor": "C", "LED / diode": "D",
    "Potentiometer": "W", "Switch": "S", "Push button": "B",
}


class PartBar(ttk.Frame):
    def __init__(self, view):
        super().__init__(view.window, padding=(8, 4))
        self.view = view
        self.part = ttk.Combobox(self, width=18, state="readonly")
        self.part.pack(side="left")
        self.part.bind("<<ComboboxSelected>>", self.choose)
        self.value = ttk.Combobox(self, width=13)
        self.value.pack(side="left", padx=5)
        self.action = ttk.Button(self, command=self.apply)
        self.action.pack(side="left")
        self.remove = ttk.Button(self, text="Remove part", command=self.delete)
        self.remove.pack(side="left", padx=4)
        ttk.Button(self, text="Save .cforge…", command=view.save).pack(side="right")
        ttk.Button(self, text="Blank board", command=view.blank).pack(side="right", padx=5)

    def refresh(self):
        self.items = {p.ref: p for p in self.view.board.source.parts}
        self.part.configure(values=(*LIBRARY, *self.items))
        if self.part.get() not in (*LIBRARY, *self.items):
            self.part.current(0)
        self.choose()

    def choose(self, _event=None):
        name = self.part.get()
        part = self.items.get(name)
        kind = name[0] if part else LIBRARY[name]
        choices = tuple(DIODES) if kind == "D" else CONTROLS.get(kind, ())
        self.value.configure(values=choices, state="readonly" if choices else
                             "disabled" if kind in "JPT" else "normal")
        self.value.set(part.value if part else "Red LED" if kind == "D" else DEFAULTS[kind])
        self.action.configure(text="Set value" if part else "Place part")
        self.remove.configure(state="normal" if part else "disabled")
        if self.view.mode.get() == "Place":
            self.view.mode.set("Wire")
            self.view.change_mode()

    def apply(self):
        ref = self.part.get()
        if ref in LIBRARY:
            self.view.mode.set("Place")
            self.view.reset_selection()
            self.view.status.set(f"{ref}   ·   Click pin 1 on a free strip. NE555 starts on row F.")
        else:
            self.edit(self.view.board.set_value, ref, self.value.get().strip())

    def place(self, hole):
        kind = LIBRARY[self.part.get()]
        self.edit(self.view.board.add_part, kind, hole, self.value.get().strip())

    def delete(self):
        self.edit(self.view.board.remove_part, self.part.get())

    def edit(self, operation, *args):
        try:
            ref = operation(*args)
        except ValueError as exc:
            message = exc.errors()[0]["msg"] if hasattr(exc, "errors") else str(exc)
            self.view.status.set(message)
            return
        self.view.mode.set("Wire")
        if ref:
            self.part.set(ref)
        self.view.refresh()
