"""Screen-local placement editor for the reference RC board."""

from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from circuforge.domain.board_placement import (
    BOARD_HEIGHT_MM, BOARD_LAYERS, BOARD_WIDTH_MM, FOOTPRINTS, BoardLayout, Placement,
    courtyard, geometry_issues, load_layout, placed_pads, reference_layout, save_layout,
)
from circuforge.synthesis.kicad_board import export_reference_board
from circuforge.synthesis.kicad_project import (
    export_reference_project, load_kicad_project_placement, load_reference_rc_passives,
)


PLACEMENT_HISTORY_LIMIT = 50
BOARD_TITLE = "CircuForge · Reference RC board"


class BoardEditor(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=12)
        self.layout = reference_layout()
        self._saved_layout: BoardLayout | None = self.layout
        self.selected = tk.StringVar(self, value="J1")
        self.x = tk.StringVar(self)
        self.y = tk.StringVar(self)
        self.angle = tk.StringVar(self)
        self.notice = tk.StringVar(self)
        self.geometry_notice = tk.StringVar(self)
        self.drag_offset: tuple[float, float] | None = None
        self._drag_start: BoardLayout | None = None
        self._undo: deque[BoardLayout] = deque(maxlen=PLACEMENT_HISTORY_LIMIT)
        self._redo: deque[BoardLayout] = deque(maxlen=PLACEMENT_HISTORY_LIMIT)
        self.preview = None

        self.file_actions = ttk.Frame(self)
        self.file_actions.pack(fill="x")
        for label, action in (("Open layout…", self.open_layout), ("Import KiCad…", self.import_pcb),
                              ("Save layout as…", self.save_layout)):
            ttk.Button(self.file_actions, text=label, command=action).pack(side="left", padx=(0, 6))
        ttk.Button(self.file_actions, text="3D preview…", command=self.open_preview).pack(side="left")

        exports = ttk.Frame(self)
        exports.pack(fill="x", pady=(6, 0))
        ttk.Button(exports, text="Export PCB…", command=self.export_pcb).pack(side="left", padx=(0, 6))
        ttk.Button(exports, text="Export KiCad project…", command=self.export_project).pack(side="left")
        self.undo_button = ttk.Button(exports, text="Undo", command=self.undo)
        self.undo_button.pack(side="left", padx=(12, 6))
        self.redo_button = ttk.Button(exports, text="Redo", command=self.redo)
        self.redo_button.pack(side="left")

        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=6)
        ttk.Label(controls, text="Part").pack(side="left")
        selector = ttk.Combobox(controls, textvariable=self.selected, values=tuple(FOOTPRINTS), width=4, state="readonly")
        selector.pack(side="left", padx=5)
        selector.bind("<<ComboboxSelected>>", self._refresh)
        for label, value in (("X (mm)", self.x), ("Y (mm)", self.y)):
            ttk.Label(controls, text=label).pack(side="left", padx=(6, 2))
            entry = ttk.Entry(controls, textvariable=value, width=8)
            entry.pack(side="left")
            entry.bind("<Return>", self.apply_position)
        ttk.Button(controls, text="Move", command=self.apply_position).pack(side="left", padx=5)
        ttk.Button(controls, text="Rotate 90°", command=self.rotate).pack(side="left")
        ttk.Label(controls, textvariable=self.angle).pack(side="left", padx=5)

        self.canvas = tk.Canvas(self, width=630, height=390, background="#eef1f4", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._draw)
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        board_info = ttk.Frame(self)
        board_info.pack(fill="x", pady=(6, 0))
        ttk.Label(board_info, text="Dashed lines show net connections.").pack(side="left")
        ttk.Label(board_info, text=f"40 × 25 mm · {BOARD_LAYERS} layers · top side").pack(side="right")
        ttk.Label(self, textvariable=self.geometry_notice, wraplength=540).pack(anchor="w")
        ttk.Label(self, textvariable=self.notice, wraplength=540).pack(anchor="w")
        self._refresh()

    @property
    def active_part(self) -> Placement:
        return next(part for part in self.layout.placements if part.ref == self.selected.get())

    def _refresh(self, event=None):
        part = self.active_part
        self.x.set(f"{part.x_mm:g}")
        self.y.set(f"{part.y_mm:g}")
        self.angle.set(f"{part.rotation_deg}°")
        self.geometry_notice.set(" · ".join(geometry_issues(self.layout)) or "Placement geometry fits the board.")
        self._refresh_title()
        self._refresh_history_buttons()
        self._draw()

    def _refresh_title(self):
        suffix = " · Unsaved changes" if self.layout != self._saved_layout else ""
        self.winfo_toplevel().title(BOARD_TITLE + suffix)

    def _refresh_history_buttons(self):
        self.undo_button.state(("!disabled" if self._undo else "disabled",))
        self.redo_button.state(("!disabled" if self._redo else "disabled",))

    def _transform(self) -> tuple[float, float, float]:
        width = max(self.canvas.winfo_width(), 60)
        height = max(self.canvas.winfo_height(), 60)
        scale = min((width - 40) / BOARD_WIDTH_MM, (height - 40) / BOARD_HEIGHT_MM)
        return scale, (width - BOARD_WIDTH_MM * scale) / 2, (height - BOARD_HEIGHT_MM * scale) / 2

    def _draw(self, event=None):
        canvas = self.canvas
        canvas.delete("all")
        scale, left, top = self._transform()

        def xy(x, y):
            return left + x * scale, top + y * scale

        canvas.create_rectangle(*xy(0, 0), *xy(BOARD_WIDTH_MM, BOARD_HEIGHT_MM),
                                fill="#184b3d", outline="#10372c")
        endpoints: dict[str, list[tuple[float, float]]] = {}
        for part in self.layout.placements:
            for pad in placed_pads(part):
                endpoints.setdefault(pad.net, []).append(xy(pad.x_mm, pad.y_mm))
        for points in endpoints.values():
            for point in points[1:]:
                canvas.create_line(*points[0], *point, fill="#94c2b9", dash=(4, 4))

        for part in self.layout.placements:
            x1, y1, x2, y2 = courtyard(part)
            active = part.ref == self.selected.get()
            canvas.create_rectangle(*xy(x1, y1), *xy(x2, y2), outline="#fde68a" if active else "#bac7c3",
                                    fill="#2c5e50", width=2 if active else 1)
            for index, pad in enumerate(placed_pads(part), 1):
                pad_box = (*xy(pad.x_mm - pad.width_mm / 2, pad.y_mm - pad.height_mm / 2),
                           *xy(pad.x_mm + pad.width_mm / 2, pad.y_mm + pad.height_mm / 2))
                draw = canvas.create_oval if pad.drill_mm and index != 1 else canvas.create_rectangle
                draw(*pad_box, outline="", fill="#f3c76e")
                if pad.drill_mm:
                    radius = pad.drill_mm / 2
                    canvas.create_oval(*xy(pad.x_mm - radius, pad.y_mm - radius),
                                       *xy(pad.x_mm + radius, pad.y_mm + radius), fill="#102823", outline="")
            canvas.create_text(*xy((x1 + x2) / 2, y1 - 1), text=part.ref, fill="#ffffff")

    def _board_point(self, event) -> tuple[float, float]:
        scale, left, top = self._transform()
        return (event.x - left) / scale, (event.y - top) / scale

    def _start_drag(self, event):
        self._end_drag()
        x, y = self._board_point(event)
        for part in reversed(self.layout.placements):
            x1, y1, x2, y2 = courtyard(part)
            if x1 <= x <= x2 and y1 <= y <= y2:
                self.selected.set(part.ref)
                self.drag_offset = part.x_mm - x, part.y_mm - y
                self._drag_start = self.layout
                self._refresh()
                break

    def _drag(self, event):
        if self.drag_offset is not None:
            x, y = self._board_point(event)
            dx, dy = self.drag_offset
            self._move(round(x + dx, 2), round(y + dy, 2), self.active_part.rotation_deg)

    def _end_drag(self, event=None):
        start = self._drag_start
        self.drag_offset = None
        self._drag_start = None
        if start is not None and start != self.layout:
            self._remember(start)
            self._refresh_history_buttons()

    def _remember(self, previous: BoardLayout):
        self._undo.append(previous)
        self._redo.clear()

    def _move(self, x, y, angle):
        try:
            part = Placement(ref=self.active_part.ref, x_mm=x, y_mm=y, rotation_deg=angle)
        except ValueError:
            self.notice.set("Use finite coordinates from −1000 to 1000 mm.")
            return
        layout = self.layout.place(part)
        if self._drag_start is None and layout != self.layout:
            self._remember(self.layout)
        self.notice.set("")
        self._set_layout(layout)

    def _set_layout(self, layout: BoardLayout):
        self.layout = layout
        self._refresh()
        if self.preview is not None and self.preview.winfo_exists():
            self.preview.set_layout(layout)

    def undo(self):
        self._end_drag()
        if self._undo:
            self._redo.append(self.layout)
            self.notice.set("")
            self._set_layout(self._undo.pop())

    def redo(self):
        self._end_drag()
        if self._redo:
            self._undo.append(self.layout)
            self.notice.set("")
            self._set_layout(self._redo.pop())

    def open_preview(self):
        from circuforge.desktop.board_preview import BoardPreview

        if self.preview is not None and self.preview.winfo_exists():
            self.preview.winfo_toplevel().lift()
            return
        window = tk.Toplevel(self)
        window.title("CircuForge · RC board 3D preview")
        window.geometry("760x580")
        window.minsize(480, 400)
        self.preview = BoardPreview(window, self.layout)
        self.preview.pack(fill="both", expand=True)

    def apply_position(self, event=None):
        self._end_drag()
        try:
            x, y = float(self.x.get()), float(self.y.get())
        except ValueError:
            self.notice.set("Enter numeric coordinates in millimetres.")
            return
        self._move(x, y, self.active_part.rotation_deg)

    def rotate(self):
        self._end_drag()
        part = self.active_part
        self._move(part.x_mm, part.y_mm, (part.rotation_deg + 90) % 360)

    def open_layout(self):
        self._open_layout(load_layout, (("CircuForge layout", "*.json"),), imported=False)

    def import_pcb(self):
        self._open_layout(
            load_kicad_project_placement,
            (("KiCad files", ("*.kicad_pcb", "*.zip")), ("KiCad PCB", "*.kicad_pcb"), ("Project ZIP", "*.zip")),
            imported=True,
        )

    def _open_layout(self, loader, filetypes, *, imported: bool):
        path = filedialog.askopenfilename(parent=self, filetypes=filetypes)
        if not path:
            return
        try:
            layout = loader(Path(path))
        except (OSError, ValueError) as exc:
            action = "import KiCad file" if imported else "open layout"
            self.notice.set(f"Could not {action}. {exc}")
            return
        if self.confirm_leave():
            self.drag_offset = None
            self._drag_start = None
            self._undo.clear()
            self._redo.clear()
            self._saved_layout = None if imported else layout
            self._set_layout(layout)
            if imported:
                self.notice.set(f"Imported {Path(path).name}. Save the layout as JSON to keep editing later.")
            else:
                self.notice.set(f"Opened {Path(path).name}")

    def save_layout(self) -> bool:
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".json", confirmoverwrite=False,
                                            filetypes=(("CircuForge layout", "*.json"),))
        if not path:
            return False
        try:
            save_layout(self.layout, Path(path))
        except OSError as exc:
            self.notice.set(f"Could not save layout. {exc}")
            return False
        self._saved_layout = self.layout
        self._refresh_title()
        self.notice.set(f"Saved {Path(path).name}")
        return True

    def confirm_leave(self) -> bool:
        if self.layout == self._saved_layout:
            return True
        save = messagebox.askyesnocancel(
            "Unsaved board layout",
            "Save the layout changes before leaving?",
            parent=self.winfo_toplevel(),
            default=messagebox.CANCEL,
        )
        return self.save_layout() if save else save is False

    def close(self):
        if self.confirm_leave():
            self.winfo_toplevel().destroy()

    def export_pcb(self):
        self._export("PCB", ".kicad_pcb", "KiCad PCB", export_reference_board)

    def export_project(self):
        self._export(
            "KiCad project", ".zip", "KiCad project archive",
            lambda layout, path: export_reference_project(load_reference_rc_passives(), layout, path),
        )

    def _export(self, name, extension, filetype, writer):
        if issues := geometry_issues(self.layout):
            self.notice.set("Resolve placement geometry before export. " + ". ".join(issues))
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=extension,
                                            confirmoverwrite=False, initialfile=f"rc-lowpass{extension}",
                                            filetypes=((filetype, f"*{extension}"),))
        if not path:
            return
        try:
            writer(self.layout, Path(path))
        except (OSError, ValueError) as exc:
            self.notice.set(f"Could not export {name}. {exc}")
        else:
            self.notice.set(f"Exported {Path(path).name}")


def build_editor(window) -> BoardEditor:
    window.geometry("760x570")
    window.minsize(630, 460)
    editor = BoardEditor(window)
    editor.pack(fill="both", expand=True)
    window.protocol("WM_DELETE_WINDOW", editor.close)
    return editor


def main():
    window = tk.Tk()
    build_editor(window)
    window.mainloop()


if __name__ == "__main__":
    main()
