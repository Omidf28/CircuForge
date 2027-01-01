"""Direct interaction with the breadboard's mounted controls."""
from circuforge.desktop.breadboard_scene import pick_mount
from circuforge.desktop.package_mesh import package_surfaces


class BenchControls:
    """A held button or dial preview never changes the stored drawing."""

    def __init__(self, view):
        self.view = view
        self.held = None
        self.pending = None
        self.artists = {}
        self.focus_handler = view.canvas.get_tk_widget().bind("<FocusOut>", self.cancel, add="+")

    def press(self, event):
        view = self.view
        if self.held or event.button != 1:
            return
        mount = pick_mount(view.axes, view.board, event.x, event.y)
        if not mount or mount.ref[0] not in "WSB":
            return
        view.axes.button_pressed = None
        view.canvas.get_tk_widget().focus_set()
        value = view.values[mount.ref]
        if mount.ref.startswith("S"):
            self.commit(mount.ref, "Open" if value == "Closed" else "Closed")
            return
        self.held = mount
        self.start = event.x
        self.value = value
        if mount.ref.startswith("B"):
            self.preview("Pressed")
        else:
            view.status.set(f"{mount.ref}   {value}   ·   Drag left or right, then release")

    def move(self, event):
        if not self.held or not self.held.ref.startswith("W") or event.x is None:
            return
        initial = int(self.view.values[self.held.ref][:-1])
        percent = min(100, max(0, initial + round((event.x - self.start) / 2)))
        value = f"{percent}%"
        if value != self.value:
            self.preview(value, delay=180)

    def paint(self):
        if self.held:
            surfaces = package_surfaces(self.held.body, state=self.value)
            self.artists[self.held.ref].set_verts([face for s in surfaces for face in s.faces])
            self.view.canvas.draw_idle()

    def preview(self, value, delay=1):
        self.value = value
        self.paint()
        self.queue(delay)
        note = "Release to set · Esc to cancel" if self.held.ref.startswith("W") else "Hold to press"
        self.view.status.set(f"{self.held.ref}   {value}   ·   {note}")

    def discard(self):
        self.cancel_pending()
        self.held = None

    def cancel_pending(self):
        if self.pending is not None:
            self.view.window.after_cancel(self.pending)
            self.pending = None

    def cancel(self, _event=None):
        if not self.held:
            return
        view = self.view
        self.value = view.values[self.held.ref]
        self.paint()
        self.discard()
        if view.stream.active:
            view.stream.change()
            view.check()
            return
        view.generation += 1
        view.stop(keep_capture=True)
        if view.capture is not None:
            view.show_capture(view.capture)
        view.check()

    def release(self):
        ref = self.held.ref
        if ref.startswith("B") or self.value == self.view.values[ref]:
            self.cancel()
            if ref.startswith("B") and self.view.capture is None and not self.view.stream.active:
                self.queue()
            return
        self.commit(ref, self.value)

    def commit(self, ref, value):
        view = self.view
        try:
            view.board.set_value(ref, value)
        except ValueError as exc:
            self.cancel()
            view.status.set(str(exc).splitlines()[0])
            return
        if view.stream.active:
            view.refresh(keep_probes=True)
            return
        trace = view.playing
        reuse = trace is not None and trace.sheet == view.board.drawing()
        view.refresh(keep_probes=True, autosave=not reuse)
        if reuse:
            view.show_capture(trace)
            view.autosave()
        elif view.check():
            self.queue()
        else:
            return
        view.status.set(f"{ref}   {value}   ·   Undo to revert")

    def queue(self, delay=1):
        view = self.view
        if view.stream.active:
            view.stream.change()
            return
        self.cancel_pending()
        if not view.check():
            return
        view.generation += 1
        view.stop(keep_capture=True)
        view.reading.set("Measuring…")
        self.pending = view.window.after(delay, self.start_run)

    def start_run(self):
        view = self.view
        self.pending = None
        if view.editor.simulate_button.instate(["disabled"]):
            self.pending = view.window.after(60, self.start_run)
            return
        view.simulate()
