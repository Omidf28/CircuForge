"""One bounded, window-local timeline of committed editor snapshots."""
from collections import deque
from typing import Generic, TypeVar

T = TypeVar("T")


class EditHistory(Generic[T]):
    def __init__(self, limit: int):
        self.past: deque[T] = deque(maxlen=limit)
        self.future: deque[T] = deque(maxlen=limit)
        self._group = None

    def reset(self):
        self._group = None
        self.past.clear()
        self.future.clear()

    def remember(self, previous: T, *, group=None):
        # Multiple valid keystrokes in the same field share a starting point.
        if group is None or group is not self._group:
            self.past.append(previous)
        self._group = group
        self.future.clear()

    def step(self, current: T, *, redo: bool) -> T:
        source, target = (self.future, self.past) if redo else (self.past, self.future)
        if not source:
            return current
        self._group = None
        target.append(current)
        return source.pop()

    def states(self, current: T) -> tuple[T, ...]:
        return (*self.past, current, *reversed(self.future))

    def restore(self, states: tuple[T, ...], cursor: int) -> None:
        """Rebuild both stacks in place. The editor already owns states[cursor]."""
        if not 0 <= cursor < len(states) or len(states) > self.past.maxlen + 1:
            raise ValueError("Invalid edit history length or cursor")
        self.reset()
        self.past.extend(states[:cursor])
        self.future.extend(reversed(states[cursor + 1:]))

    def jump(self, current: T, index: int) -> T:
        """Move the cursor without committing intermediate states to the editor."""
        if not 0 <= index <= len(self.past) + len(self.future):
            raise IndexError("History step is no longer available")
        while len(self.past) != index:
            current = self.step(current, redo=index > len(self.past))
        return current


def bind_history(window, undo, redo):
    """Keep local text editing and other editor windows independent."""
    def key(event, action):
        if event.widget.winfo_class() in {"Entry", "Text", "TEntry", "Spinbox", "TSpinbox", "TCombobox"}:
            return
        action()
        return "break"

    for sequence, callback in (("<Control-z>", undo), ("<Control-y>", redo), ("<Control-Shift-Z>", redo)):
        window.bind(sequence, lambda event, fn=callback: key(event, fn))
