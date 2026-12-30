"""Direct manipulation of front-side controls on an orthographic assembly."""
import time
from tkinter import ttk

import numpy as np

from circuforge.desktop.led_playback import ON_AMPS
from circuforge.desktop.live_controls import live_drive, playback_time, pulse_window
from circuforge.desktop.package_mesh import hit_height, package_surfaces
from circuforge.desktop.portable_files import matching_results


def pick_control(axes, sheet, x, y):
    """Use the nearest actual package, including occlusion by other parts."""
    if np.sin(np.radians(axes.elev)) <= .01:
        return None
    matrix = axes.get_proj()
    projection = axes.transData.get_affine().get_matrix()[:2] @ matrix[[0, 1, 3]] / matrix[3, 3]
    inverse = np.linalg.inv(projection[:, :2])
    origin = inverse @ (np.array([x, y]) - projection[:, 3])
    slope = -inverse @ projection[:, 2]
    best, selected = 0., None
    for part in sheet.parts:
        control = part.ref[0] in "WSB"
        height = hit_height(part.footprint, origin, slope, state=part.value if control else None)
        if height > best:
            best, selected = height, part if control else None
    return selected


class BoardControls:
    def __init__(self, board):
        self.board, self.editor = board, board.editor
        self.sheet = self.editor.sheet
        self.canvas = board.figure_canvas
        self.drag = self.pending = self.timer = self.data = None
        self.request = 0
        self.running = None
        self.levels = {}
        self.handlers = [self.canvas.mpl_connect(name, callback) for name, callback in (
            ("button_press_event", self.press), ("motion_notify_event", self.move),
            ("button_release_event", self.release))]
        self.focus = self.canvas.get_tk_widget().bind("<FocusOut>", self.release, add="+")
        bar = board.light_bar
        ttk.Button(bar, text="Run", command=self.queue).pack(side="left")
        self.status = ttk.Label(bar, text="Drag W left/right   ·   Click S   ·   Hold B")
        self.status.pack(side="left", padx=6)
        self.rate = ttk.Label(bar)
        self.rate.pack(side="right")
        data = matching_results(self.editor).get("Transient")
        if data is not None:
            self.play(data)

    def press(self, event):
        if (event.button != 1 or event.inaxes is not self.board.axes
                or self.drag or self.board.job is not None):
            return
        part = pick_control(self.board.axes, self.sheet, event.x, event.y)
        if part is None:
            return
        # Prevent the same left drag from orbiting the camera.
        self.board.axes.button_pressed = None
        self.canvas.get_tk_widget().focus_set()
        if part.ref.startswith("S"):
            self.commit(part, "Open" if part.value == "Closed" else "Closed")
        elif part.ref.startswith("B"):
            self.drag = part
            self.animate(part, "Pressed")
            self.queue()
        else:
            self.drag = part
            self.start_x = event.x
            self.value = part.value

    def move(self, event):
        if not self.drag or not self.drag.ref.startswith("W") or event.x is None:
            return
        percent = int(self.drag.value[:-1]) + round((event.x - self.start_x) / 2)
        value = f"{min(100, max(0, percent))}%"
        if value != self.value:
            self.value = value
            self.animate(self.drag, value)

    def release(self, event):
        if not self.drag or getattr(event, "button", 1) != 1:
            return
        part, self.drag = self.drag, None
        if part.ref.startswith("B"):
            self.animate(part, "Released")
            self.queue()
        else:
            self.commit(part, self.value)

    def commit(self, part, value):
        self.status.configure(text=f"{part.ref}   {value}")
        if value != part.value:
            self.sheet = self.sheet.edit(part.ref, value=value)
            self.editor.commit_board(self.board.active_route(), sheet=self.sheet)
        self.queue()

    def animate(self, part, state):
        surfaces = package_surfaces(part.footprint, state=state)
        artist = self.board.packages[part.ref][0]
        artist.set_verts([face for surface in surfaces for face in surface.faces])
        self.status.configure(text=f"{part.ref}   {state}")
        self.canvas.draw_idle()

    def repaint(self):
        if self.drag:
            self.animate(self.drag, "Pressed" if self.drag.ref.startswith("B") else self.value)
        self.board.illuminate(self.levels)

    def queue(self):
        self.request += 1
        self.stop_trace()
        self.rate.configure(text="Measuring…")
        if self.pending is not None:
            self.board.after_cancel(self.pending)
        self.pending = self.board.after(1, self.start)

    def start(self):
        self.pending = None
        if self.editor.simulate_button.instate(["disabled"]):
            self.pending = self.board.after(60, self.start)
            return
        sheet = self.sheet
        for part in self.sheet.parts:
            if part.ref.startswith("B"):
                state = "Pressed" if self.drag == part else "Released"
                if part.value != state:
                    sheet = sheet.edit(part.ref, value=state)
        try:
            if self.editor.simulate(live_drive(self.editor), panel=self, sheet=sheet):
                self.running = self.request
                return
            message = self.editor.notice.get()
        except ValueError as exc:
            message = str(exc)
        self.rate.configure(text="No capture")
        self.status.configure(text=message[:75])

    def finish(self, event):
        if self.running != self.request or self.sheet != self.editor.sheet:
            return
        if event.error:
            self.rate.configure(text="No capture")
            self.status.configure(text=str(event.error)[:75])
            return
        data = event.measurement
        if data.sheet == self.sheet:
            self.editor.measurements["Transient"] = data
            self.editor.record()
        self.play(data)

    def play(self, data):
        self.data = data
        amps = data.led_amps or {}
        ref = next(iter(amps), "OUT")
        signal = amps.get(ref, data.vout)
        threshold = ON_AMPS if amps else 2.5
        hz, self.begin, self.end = pulse_window(data.time_s, signal, threshold)
        state = "OFF" if max(signal) < threshold else "No steady pulse"
        self.rate.configure(text=f"{ref}   {hz:.3f} Hz" if hz else f"{ref}   {state}")
        self.origin = time.monotonic()
        if amps:
            self.tick()

    def tick(self):
        t = playback_time(time.monotonic() - self.origin, self.begin, self.end)
        states = {ref: bool(np.interp(t, self.data.time_s, amps) >= ON_AMPS)
                  for ref, amps in self.data.led_amps.items()}
        if states != self.levels:
            self.levels = states
            self.board.illuminate(states)
        self.timer = self.board.after(25, self.tick)

    def stop_trace(self, *, clear=True):
        if self.timer is not None:
            self.board.after_cancel(self.timer)
            self.timer = None
        self.data = None
        if clear and self.levels:
            self.board.illuminate(dict.fromkeys(self.levels, False))
            self.levels = {}

    def close(self):
        if self.pending is not None:
            self.board.after_cancel(self.pending)
        self.stop_trace(clear=False)
        for token in self.handlers:
            self.canvas.mpl_disconnect(token)
        self.canvas.get_tk_widget().unbind("<FocusOut>", self.focus)
