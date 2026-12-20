"""Windowed entry point for the standalone Windows distribution."""
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback


def smoke_test() -> dict:
    import tkinter as tk
    from circuforge import __version__
    from circuforge.desktop.app import DesktopApp
    from circuforge.desktop.board_editor import build_editor
    from circuforge.domain.specs import CircuitCandidate, DesignSpec
    from circuforge.simulation.metrics import cutoff_hz
    from circuforge.simulation.ngspice import Ngspice

    with tempfile.TemporaryDirectory() as directory:
        root = tk.Tk()
        root.withdraw()
        try:
            DesktopApp(root, output_root=Path(directory))
            board = tk.Toplevel(root)
            board.withdraw()
            build_editor(board)
            root.update_idletasks()
            if root.winfo_ismapped() or board.winfo_ismapped():
                raise RuntimeError("Test window must remain withdrawn")
        finally:
            root.destroy()
    result = Ngspice().simulate(DesignSpec(), CircuitCandidate())
    measured = cutoff_hz(result.response)
    if not 1590 < measured < 1593:
        raise RuntimeError(f"Unexpected RC cutoff {measured}")
    return {"version": __version__, "cutoff_hz": measured, "simulator": result.executable}


def main():
    # Set before importing application modules. An explicit desktop selection
    # continues to take precedence over the environment and the bundled copy.
    simulator = Path(__file__).parent / "Spice64" / "bin" / "ngspice_con.exe"
    os.environ.setdefault("CIRCUFORGE_NGSPICE", str(simulator))
    if len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        with Path(sys.argv[2]).open("x", encoding="utf-8") as report:
            try:
                json.dump(smoke_test(), report)
            except Exception:
                json.dump({"error": traceback.format_exc()}, report)
                return 1
        return 0
    from circuforge.desktop.app import main as desktop
    return desktop()


if __name__ == "__main__":
    raise SystemExit(main())
