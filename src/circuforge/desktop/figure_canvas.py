"""Matplotlib canvas owned by a Tk window."""

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


class EmbeddedFigureCanvas(FigureCanvasTkAgg):
    def __init__(self, figure, *, master):
        super().__init__(figure, master=master)
        self.mpl_connect("close_event", self._cancel_pending_draw)

    def _cancel_pending_draw(self, _event):
        # Matplotlib's figure manager normally does this. These canvases are
        # embedded directly, so the owning window can close without a manager.
        if self._idle_draw_id is not None:
            self.get_tk_widget().after_cancel(self._idle_draw_id)
            self._idle_draw_id = None
