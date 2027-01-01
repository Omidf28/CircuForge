"""Editable jumper sandbox for the active schematic."""
import time
import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import proj3d

from circuforge.desktop.breadboard_probe import ProbeStrip
from circuforge.desktop.breadboard_controls import BenchControls
from circuforge.desktop.breadboard_parts import PartBar
from circuforge.desktop.breadboard_stream import BenchStream
from circuforge.desktop.breadboard_scene import draw_breadboard, drop_anchor, fit, pick_mount, socket_at
from circuforge.desktop.figure_canvas import EmbeddedFigureCanvas
from circuforge.desktop.led_playback import ON_AMPS
from circuforge.desktop.live_controls import led_summary, live_drive, playback_time, pulse_window
from circuforge.domain.breadboard import Breadboard, PALETTE, Rail
from circuforge.domain.breadboard_file import BreadboardFile, socket
from circuforge.domain.diodes import led_refs


class BreadboardView:
    def __init__(self, editor):
        self.editor = editor
        self.session = editor.session
        saved = editor.breadboard_file
        self.origin_sheet = (editor.breadboard_origin or editor.sheet) if saved else editor.sheet
        self.board = saved.restore() if saved else Breadboard(editor.sheet, empty=True)
        self.pending = self.selected = self.timer = self.capture = None
        self.generation = 0
        self.window = window = tk.Toplevel(editor.window)
        window.title("CircuForge   /   Breadboard")
        window.geometry("1100x710")
        bar = ttk.Frame(window, padding=8)
        bar.pack(fill="x")
        for title, action in (("Top", lambda: self.view(90)), ("3D", lambda: self.view(58)),
                              ("Undo", self.undo), ("Redo", self.redo), ("Clear wires", self.clear)):
            ttk.Button(bar, text=title, command=action).pack(side="left", padx=2)
        self.run = ttk.Button(bar, text="Run ngspice", command=self.simulate)
        ttk.Button(bar, text="From schematic", command=self.reload).pack(side="left")
        self.run.pack(side="right")
        self.stream = BenchStream(self, bar)
        self.apply = ttk.Button(bar, text="Apply to schematic", command=self.commit)
        self.apply.pack(side="right", padx=6)
        self.part_bar = PartBar(self)
        self.part_bar.pack(fill="x")
        tools = ttk.Frame(window, padding=(8, 0))
        tools.pack(fill="x")
        self.moving = None
        self.mode = tk.StringVar(window, "Wire")
        for name in ("Wire", "Move", "Live", "V+", "V−", "Current"):
            ttk.Radiobutton(tools, text=name, variable=self.mode, value=name,
                            command=self.change_mode).pack(side="left", padx=5)
        ttk.Button(tools, text="Clear probes", command=self.clear_probes).pack(side="left")
        self.color_name = tk.StringVar(window)
        self.color = ttk.Combobox(tools, values=("Auto", *PALETTE), width=9, state="readonly",
                                  textvariable=self.color_name)
        self.color.current(0)
        self.color.pack(side="right")
        self.color.bind("<<ComboboxSelected>>", self.recolor)
        ttk.Label(tools, text="Wire color  ").pack(side="right")
        self.status = tk.StringVar(window)
        self.save_status = tk.StringVar(window)
        self.retry = ttk.Button(tools, textvariable=self.save_status, command=self.autosave)
        self.retry.pack(side="right", padx=6)
        self.reading = tk.StringVar(window)
        ttk.Label(window, textvariable=self.status, padding=6).pack(side="bottom", fill="x")
        ttk.Label(window, textvariable=self.reading, padding=6).pack(side="bottom", fill="x")
        side = ttk.Frame(window, padding=6)
        side.pack(side="right", fill="y")
        ttk.Label(side, text="JUMPERS", anchor="w").pack(fill="x")
        box = ttk.Frame(side)
        box.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(box)
        scroll.pack(side="right", fill="y")
        self.listing = tk.Listbox(box, width=24, exportselection=False, font=("Consolas", 10),
                                  yscrollcommand=scroll.set)
        self.listing.pack(fill="both", expand=True)
        scroll.configure(command=self.listing.yview)
        self.listing.bind("<<ListboxSelect>>", self.select)
        ttk.Button(side, text="Remove selected", command=self.remove).pack(fill="x")
        ttk.Label(side, wraplength=190, text="A–E and F–J are separate. "
                  "Drag a wire or click two sockets. Right-click to unplug. "
                  "Continuous keeps time while you drag W, click S or hold B. "
                  "Use V+ or Current to probe.").pack(fill="x", pady=8)
        ttk.Label(side, wraplength=190, text="Apply replaces schematic parts and wires and clears "
                  "changed routing. Save .cforge to keep unfinished work.").pack(fill="x")
        self.hint = tk.StringVar(window, "Hover over a socket to identify its terminal.")
        ttk.Label(window, textvariable=self.hint, padding=6).pack(fill="x")
        self.probe = ProbeStrip(ttk.Frame(window))
        self.probe.master.pack(side="bottom", fill="x")
        fig = Figure(figsize=(8, 4.5), facecolor="#e4eef3")
        self.axes = fig.add_axes((0, 0, 1, 1), projection="3d", facecolor="#e4eef3")
        self.axes.view_init(65, -90)
        self.canvas = EmbeddedFigureCanvas(fig, master=window)
        self.controls = BenchControls(self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("motion_notify_event", self.hover)
        self.canvas.mpl_connect("button_press_event", self.press)
        self.canvas.mpl_connect("button_release_event", self.release)
        self.canvas.mpl_connect("resize_event", lambda _: fit(self.axes))
        self.drag = None
        window.bind("<Escape>", lambda _: self.cancel())
        window.bind("<Delete>", lambda _: self.remove())
        window.bind("<Control-z>", lambda _: self.undo())
        window.bind("<Control-y>", lambda _: self.redo())
        window.bind("<Destroy>", self.cleanup)
        self.refresh(autosave=False)
        if not saved:
            editor.breadboard_baseline = self.snapshot()
        if saved:
            self.color.set(saved.color)
            self.probe.positive = socket(saved.positive) if saved.positive else None
            self.probe.negative = socket(saved.negative)
            self.probe.current = saved.current
            self.axes.view_init(saved.elevation, saved.azimuth)
            self.draw()
            if editor.breadboard_capture is not None:
                self.show_capture(editor.breadboard_capture)
                self.status.set("Saved capture   ·   Run ngspice for a fresh measurement")
        self.saved(editor.save_error, initial=True)

    def saved(self, error, *, initial=False):
        self.camera = self.axes.elev, self.axes.azim
        if self.session:
            self.retry.configure(state="normal" if error else "disabled")
            self.save_status.set("Save failed · retry" if error else
                                 "Autosave on" if initial else "Autosaved")
        else:
            self.retry.pack_forget()

    def autosave(self):
        if self.session and self.editor.breadboard is self:
            self.editor.record()

    def reload(self):
        try:
            board = Breadboard(self.editor.sheet, empty=True)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.origin_sheet = self.editor.sheet
        self.session = self.editor.session
        self.board._replace(board.links, board.colors, board.mounts, board.source)
        self.refresh()

    def snapshot(self):
        return BreadboardFile.capture(
            self.board, origin=self.origin_sheet,
            positive=str(self.probe.positive) if self.probe.positive else None,
            negative=str(self.probe.negative), current=self.probe.current,
            color=self.color_name.get(), elevation=float(self.axes.elev), azimuth=float(self.axes.azim))

    def save(self):
        from circuforge.desktop.portable_files import export
        if export(self.editor) is not None:
            self.status.set(self.editor.notice.get())

    def blank(self):
        self.mode.set("Wire")
        self.board.start_over()
        self.refresh()
        self.status.set("Choose J1 → Place part → click a socket for pin 1. Undo restores the old board.")

    def cancel(self):
        self.controls.cancel()
        if self.mode.get() == "Place":
            self.mode.set("Wire")
        self.reset_selection()

    def change_mode(self):
        self.controls.cancel()
        self.reset_selection()
        self.status.set({
            "Wire": "Select a jumper to change its color or connect two free sockets.",
            "Move": "Drag a component. Connected wires travel with it.",
            "Live": "Drag W left or right · Click S to toggle · Hold B to press · Esc cancels a drag",
            "V+": "Click a strip to measure its voltage relative to V− (default GND).",
            "V−": "Click a reference strip, then select V+ for the signal.",
            "Current": "Pick a terminal strip to measure current into that component pin.",
        }[self.mode.get()])

    def clear_probes(self):
        self.controls.cancel()
        self.probe.reset()
        self.mode.set("Wire")
        self.reset_selection()
        self.autosave()

    def recolor(self, _event=None):
        if self.selected:
            self.board.recolor(self.selected, self.color.get())
            self.draw()
        self.autosave()

    def sample(self, hole):
        try:
            self.board.pin(hole)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.probe.select(self.mode.get(), hole)
        self.draw()
        self.autosave()
        if self.stream.active:
            if self.stream.last is not None:
                self.probe.display(self.board, self.stream.last)
            return
        if self.probe.positive is None:
            self.status.set(f"Reference {hole}   ·   Select V+ and click the signal strip.")
        elif self.capture is None:
            if self.editor.simulate_button.instate(["!disabled"]):
                self.simulate()
        else:
            self.probe.display(self.board, self.capture)

    def view(self, elevation):
        self.axes.view_init(elevation, -90)
        self.canvas.draw_idle()
        self.autosave()

    def hover(self, event):
        if self.controls.held:
            self.controls.move(event)
            return
        if self.moving:
            widget = self.canvas.get_tk_widget()
            widget.delete("drop-preview")
            try:
                anchor = self.anchor(event)
                layout = self.board.proposed_move(self.moving.ref, anchor)
                target = next(m for m in layout.mounts if m.ref == self.moving.ref)
                projection = self.axes.get_proj()
                for hole in target.holes:
                    point = proj3d.proj_transform(*hole.xy, 0, projection)
                    x, y = self.axes.transData.transform(point[:2])
                    y = self.canvas.figure.bbox.height - y
                    widget.create_oval(x-7, y-7, x+7, y+7, outline="#00cd89", width=3,
                                       tags="drop-preview")
                self.hint.set(f"{self.moving.ref}    ·    Place first lead at {anchor}")
            except ValueError as exc:
                x, y = event.x, self.canvas.figure.bbox.height - event.y
                widget.create_oval(x-7, y-7, x+7, y+7, outline="#ee4040", width=3,
                                   tags="drop-preview")
                self.hint.set(str(exc))
            return
        # Orthographic artists can extend beyond Matplotlib's square axes
        # rectangle on a wide canvas. Pick against the projected board.
        if event.canvas is self.canvas:
            hole = socket_at(self.axes, event.x, event.y)
            if hole:
                pin = self.board.strips.get(hole.strip, "Unused strip")
                state = "Covered" if hole in self.board.covered else "Free"
                if any(hole in link for link in self.board.links):
                    state = "Jumper"
                value = self.values.get(pin.split(".")[0], "")
                if isinstance(hole, Rail):
                    bank = "+5 V" if hole.positive else "GND"
                    pin = ("P1.1" if hole.positive else "J1.3")
                    if pin not in self.board.pins:
                        bank, pin = "Disconnected", "NC"
                else:
                    bank = "A–E" if hole.row < 5 else "F–J"
                self.hint.set(f"{hole}    ·    {pin}  {value}    ·    {bank}    ·    {state}")

    def anchor(self, event):
        return drop_anchor(self.axes, self.moving.holes[0],
                           event.x - self.origin_x, event.y - self.origin_y)

    def release(self, event):
        if self.controls.held and event.button == 1:
            self.controls.release()
            return
        if self.camera != (self.axes.elev, self.axes.azim):
            self.autosave()
        if self.moving and event.button == 1:
            try:
                self.board.move(self.moving.ref, self.anchor(event))
                self.refresh()
            except ValueError as exc:
                self.status.set(str(exc))
            finally:
                self.moving = None
                self.canvas.get_tk_widget().delete("drop-preview")
            return
        start, self.drag = self.drag, None
        if event.button != 1 or not start or self.pending != start:
            return
        end = socket_at(self.axes, event.x, event.y)
        if end and end != start:
            self.connect(end)

    def connect(self, hole):
        try:
            self.board.insert(self.pending, hole, self.color.get())
        except ValueError as exc:
            self.status.set(str(exc).splitlines()[0])
        else:
            self.refresh()

    def press(self, event):
        self.drag = None
        if event.button not in (1, 3):
            return
        if self.mode.get() == "Live":
            self.controls.press(event)
            return
        if self.mode.get() == "Move" and event.button == 1:
            self.moving = pick_mount(self.axes, self.board, event.x, event.y)
            if self.moving:
                self.axes.button_pressed = None
                self.origin_x, self.origin_y = event.x, event.y
            return
        hole = socket_at(self.axes, event.x, event.y)
        if not hole:
            return
        self.axes.button_pressed = None
        if self.mode.get() == "Place":
            if event.button == 1:
                self.part_bar.place(hole)
            else:
                self.mode.set("Wire")
                self.reset_selection()
            return
        if self.mode.get() != "Wire":
            if event.button == 1:
                self.sample(hole)
            return
        link = next((w for w in self.board.links if hole in w), None)
        if link:
            self.selected, self.pending = link, None
            if event.button == 3:
                self.remove()
            else:
                self.listing.selection_clear(0, "end")
                index = self.board.links.index(link)
                self.listing.selection_set(index)
                self.listing.see(index)
                self.select()
            return
        if event.button == 3:
            self.reset_selection()
            return
        try:
            pin = self.board.pin(hole)
            if hole in self.board.covered:
                raise ValueError(f"{hole} is covered. Use a free socket in the {pin} strip.")
            if self.pending == hole:
                self.reset_selection()
            elif self.pending is None:
                self.pending, self.selected = hole, None
                self.drag = hole
                self.listing.selection_clear(0, "end")
                self.status.set(f"From {hole} ({pin})   ·   Choose another strip or press Esc")
                self.draw()
            else:
                self.connect(hole)
        except ValueError as exc:
            self.status.set(str(exc).splitlines()[0])

    def select(self, _event=None):
        if self.listing.curselection():
            index = self.listing.curselection()[0]
            self.selected, self.pending = self.board.links[index], None
            changed = self.color.get() != self.board.colors[index]
            self.color.set(self.board.colors[index])
            self.status.set(self.listing.get(index) + "   ·   Delete to remove")
            self.draw()
            if changed:
                self.autosave()

    def reset_selection(self):
        self.canvas.get_tk_widget().delete("drop-preview")
        self.moving = self.drag = None
        self.pending = self.selected = None
        self.listing.selection_clear(0, "end")
        self.check()
        self.draw()

    def remove(self):
        if self.selected:
            self.board.unplug(self.selected)
            self.refresh()

    def clear(self):
        self.board.clear()
        self.refresh()

    def undo(self):
        self.board.step()
        self.refresh()

    def redo(self):
        self.board.step(redo=True)
        self.refresh()

    def check(self):
        try:
            nets = self.board.drawing().nets()
        except ValueError as exc:
            self.status.set(str(exc).replace("before exporting", "before simulation"))
            self.run.configure(state="disabled")
            self.apply.configure(state="disabled")
            return False
        self.run.configure(state="disabled" if self.editor.run_panel is self else "normal")
        self.apply.configure(state="normal" if self.board.drawing() != self.origin_sheet else "disabled")
        self.status.set(f"{len(self.board.links)} jumpers   ·   {len(set(nets.values()))} nets   ·   Ready")
        return True

    def refresh(self, *, autosave=True, keep_probes=False):
        self.controls.discard()
        if self.stream.active:
            self.stream.change()
        self.values = {p.ref: p.value for p in self.board.source.parts}
        self.part_bar.refresh()
        self.canvas.get_tk_widget().delete("drop-preview")
        self.moving = self.drag = None
        self.generation += 1
        self.stop()
        if not keep_probes:
            self.probe.reset()
        self.pending = self.selected = None
        self.listing.delete(0, "end")
        for a, b in self.board.links:
            self.listing.insert("end", f"{a!s:3} {self.board.pin(a):5} {b!s:3} {self.board.pin(b)}")
        self.check()
        self.draw()
        if autosave:
            self.autosave()

    def draw(self):
        self.controls.artists.clear()
        self.lamps = draw_breadboard(self.axes, self.board, selected=self.selected,
                                     pending=self.pending, probes=self.probe.markers,
                                     controls=self.controls.artists)
        self.controls.paint()
        self.canvas.draw_idle()

    def current(self):
        if (self.editor.sheet != self.origin_sheet or self.editor.session is not self.session
                or self.editor.has_pending_value()):
            self.status.set("The drawing changed. Choose From schematic to reload it, then Undo to recover the draft.")
            return False
        return self.check()

    def commit(self):
        if not self.current():
            return
        sheet = self.board.drawing()
        self.origin_sheet = self.board.source = sheet
        self.editor.change(lambda: sheet)
        self.check()
        self.status.set("Parts and wiring applied. Save .cforge for a portable copy.")

    def simulate(self):
        if self.stream.active:
            return
        self.controls.cancel_pending()
        if not self.current():
            self.reading.set("")
            return
        held = self.controls.held
        self.stop(keep_capture=held is not None)
        try:
            drawing = self.board.drawing()
            if held:
                drawing = drawing.edit(held.ref, value=self.controls.value)
            if self.editor.simulate(live_drive(self.editor, drawing), panel=self, meter=True,
                                    sheet=drawing, preview=True):
                self.running = self.generation
                self.running_preview = held is not None
                self.run.configure(state="disabled")
                self.reading.set("Running ngspice…")
            else:
                self.status.set(self.editor.notice.get())
        except ValueError as exc:
            self.status.set(str(exc))

    def finish(self, event):
        if self.stream.active:
            self.stream.finish(event)
            return
        if self.running != self.generation:
            self.check()
            return
        self.check()
        if event.error:
            self.reading.set(str(event.error)[:120])
            return
        preview = self.running_preview
        self.show_capture(event.measurement, preview=preview)
        if not preview:
            self.autosave()

    def show_capture(self, data, *, preview=False):
        self.playing = data
        if not preview:
            self.capture = data
        self.origin = time.monotonic()
        amps = {ref: data.current(ref + ".1") for ref in led_refs(data.sheet)}
        out = data.voltage("J1.2")
        ref = next(iter(amps), "OUT")
        hz, self.start, self.end = pulse_window(data.time_s, amps.get(ref, out),
                                                 ON_AMPS if amps else 2.5)
        rate = f"{hz:.3f} Hz" if hz else "No steady pulses"
        if amps and np.max(amps[ref]) < ON_AMPS:
            rate = "OFF"
        detail = led_summary(data.time_s, amps[ref]) if amps else (
            f"OUT   {min(out):.3f} to {max(out):.3f} V")
        prefix = "Preview   ·   " if preview else ""
        if self.mode.get() == "Live":
            settings = "   ".join(f"{p.ref} {p.value}" for p in data.sheet.parts if p.ref[0] in "WSB")
            if settings:
                prefix += settings[:54] + "   ·   "
        self.reading.set(f"{prefix}{ref}   {rate}    ·    {detail}")
        self.probe.display(self.board, data)
        if amps:
            self.tick()

    def tick(self):
        t = playback_time(time.monotonic()-self.origin, self.start, self.end)
        for ref, lamp in self.lamps.items():
            amps = self.playing.current(ref + ".1")
            if lamp.illuminate(np.interp(t, self.playing.time_s, amps) >= ON_AMPS):
                self.canvas.draw_idle()
        self.timer = self.window.after(30, self.tick)

    def stop(self, *, keep_capture=False):
        self.probe.hide_signal()
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer = None
        self.playing = None
        if not keep_capture:
            self.capture = None
        self.reading.set("")
        for lamp in getattr(self, "lamps", {}).values():
            if lamp.illuminate(False):
                self.canvas.draw_idle()

    def cleanup(self, event):
        if event.widget is self.window:
            self.stream.detach()
            self.controls.discard()
            if self.timer is not None:
                self.window.after_cancel(self.timer)
            self.canvas._cancel_pending_draw(None)
            self.editor.breadboard = None
            self.editor.breadboard_file = self.snapshot()
            self.editor.breadboard_capture = self.capture
            self.editor.breadboard_origin = self.origin_sheet
