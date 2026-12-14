"""Mouse gestures for routing and reshaping RC copper on the board canvas."""

from math import dist
from tkinter import BooleanVar, ttk

from circuforge.domain.board_placement import MAX_TRACKS, ManualCopper, Track
from circuforge.domain.manual_routing import clearance_issue, net_issue, on_pad, pins, point_gap, snapshot
from circuforge.domain.rc_router import route_layout


class CopperEditor:
    def __init__(self, editor, controls):
        self.editor = editor
        self.enabled = BooleanVar(editor)
        self.toggle = ttk.Checkbutton(controls, text="Route", variable=self.enabled, command=self.activate)
        self.toggle.pack(side="right")
        self.bar = ttk.Frame(editor)
        self.path = []
        self.drag = None
        self.base = None
        self.net = None
        self.via_point = None
        for label, action in (("Back", self.back), ("Via", self.via), ("Cancel", self.cancel),
                              ("Clear net", self.clear_net), ("Start blank", self.blank),
                              ("Auto route", self.reset)):
            ttk.Button(self.bar, text=label, width=-1, command=action).pack(side="left", padx=2)
        editor.canvas.bind("<Motion>", self.motion)
        editor.canvas.bind("<BackSpace>", lambda event: self.back() if self.enabled.get() else None)

    def activate(self):
        e = self.editor
        self.cancel()
        if self.enabled.get():
            e._end_drag()
            e.size_panel.pack_forget()
            e.hole_panel.pack_forget()
            e.keepout_panel.pack_forget()
            e.show_copper.set(True)
            self.bar.pack(before=e.canvas, fill="x", pady=(0, 4))
            e.canvas.focus_set()
            e.notice.set("Click pads and bends to route · Drag copper to reshape · Right-click a bend to remove")
        else:
            self.bar.pack_forget()
        e._refresh_net()

    def close(self):
        if self.enabled.get():
            self.enabled.set(False)
            self.activate()

    def cancel(self):
        self.path.clear()
        self.drag = self.base = self.net = self.via_point = None
        self.editor.canvas.delete("copper-draft")
        self.editor.notice.set("")

    def _snapshot(self):
        e = self.editor
        if e.layout.copper is not None:
            return e.layout.copper
        route = route_layout(e.layout, rules=e.rules)
        if len(route.traces) > MAX_TRACKS:
            return None
        return snapshot(route)

    def _commit(self, copper):
        e = self.editor
        self.cancel()
        layout = e.layout.with_copper(copper)
        if layout != e.layout:
            e._remember(e.layout)
            e._set_layout(layout)
        if copper is None:
            e.notice.set("Automatic routing restored. Undo brings back the manual draft.")
        else:
            e.notice.set("Manual copper · Undo restores the previous route.")

    def reset(self):
        self._commit(None)

    def blank(self):
        self._commit(ManualCopper())

    def clear_net(self):
        net = self.editor.active_net
        if net is None:
            self.editor.notice.set("Choose VIN, VOUT or GND in the Net list first.")
            return
        copper = self._snapshot()
        if copper is None:
            self.editor.notice.set("Too many automatic segments. Choose Start blank to route manually.")
            return
        self._commit(copper.without(net))

    def _pin(self, point):
        for name, pad in pins(self.editor.layout).items():
            if (abs(point[0]-pad.x_mm) <= pad.width_mm/2 and
                    abs(point[1]-pad.y_mm) <= pad.height_mm/2):
                return name, pad
        return None

    def _visible(self, t):
        return self.editor.active_net in (None, t.net)

    def _joints(self, copper):
        pads = pins(self.editor.layout).values()
        joints = {}
        for i, t in enumerate(copper.tracks):
            if not self._visible(t):
                continue
            for point in (t.start, t.end):
                if copper.via and point == copper.via[1]:
                    continue
                if any(p.net == t.net and on_pad(point, p) for p in pads):
                    continue
                joints.setdefault((t.net, t.layer, point), []).append(i)
        return joints

    def handles(self, xy):
        if self.enabled.get() and (copper := self._snapshot()) is not None:
            for _, _, point in self._joints(copper):
                x, y = xy(*point)
                self.editor.canvas.create_oval(x-4, y-4, x+4, y+4, fill="#fff6bf", outline="#4b3828",
                                               tags=("track-handle",))

    def _pick(self, copper, point):
        radius = 7 / self.editor._transform()[0]
        candidates = [(dist(point, p), p, indices) for (_, _, p), indices in self._joints(copper).items()]
        if candidates:
            gap, p, indices = min(candidates)
            if gap <= radius:
                return p, indices
        lines = [(point_gap(point, t.start, t.end), i) for i, t in enumerate(copper.tracks) if self._visible(t)]
        if lines:
            gap, i = min(lines)
            if gap <= radius:
                return None, [i]
        return None

    def press(self, event):
        e = self.editor
        point = e._board_point(event)
        pin = self._pin(point)
        if self.path:
            self._extend(point, pin)
            return
        copper = self._snapshot()
        if copper is None:
            e.notice.set("Too many automatic segments. Choose Start blank to route manually.")
            return
        if pin:
            name, pad = pin
            if e.active_net not in (None, pad.net):
                e.notice.set(f"Select {pad.net} or All nets to start here.")
                return
            self.net = pad.net
            # Keep a partially drawn VOUT tree while the third pad is being added.
            self.base = copper if net_issue(e.layout, copper, self.net) else copper.without(self.net)
            self.path = [(pad.x_mm, pad.y_mm)]
            e.notice.set(f"{name} · {pad.net} · Click bends, then another {pad.net} pad. Esc cancels.")
            return
        self.drag = self._pick(copper, point)
        if self.drag:
            self.base = copper
        else:
            e.notice.set("Start on a pad or drag an existing line or bend.")

    def _proposal(self, point):
        if self.drag:
            old, indices = self.drag
            tracks = list(self.base.tracks)
            if old is None:
                i = indices[0]
                t = tracks[i]
                tracks[i:i+1] = [Track(net=t.net, layer=t.layer, start=t.start, end=point),
                                 Track(net=t.net, layer=t.layer, start=point, end=t.end)]
            else:
                for i in indices:
                    t = tracks[i]
                    tracks[i] = Track(net=t.net, layer=t.layer, start=point if t.start == old else t.start,
                                      end=point if t.end == old else t.end)
            return ManualCopper(tracks=tuple(tracks), via=self.base.via)
        tracks = list(self.base.tracks)
        layer = "F.Cu"
        points = self.path + ([point] if point is not None else [])
        for a, b in zip(points, points[1:]):
            if a == self.via_point:
                layer = "B.Cu"
            tracks.append(Track(net=self.net, layer=layer, start=a, end=b))
        via = (self.net, self.via_point) if self.via_point else self.base.via
        return ManualCopper(tracks=tuple(tracks), via=via)

    def _preview(self, point, pin=None):
        e = self.editor
        e.canvas.delete("copper-draft")
        issue = ""
        if pin:
            name, pad = pin
            point = pad.x_mm, pad.y_mm
            if pad.net != self.net:
                issue = f"{name} belongs to {pad.net}, not {self.net}."
            elif self.via_point and not pad.drill_mm:
                issue = "B.Cu must finish on a through-hole pad."
            elif point == self.path[0]:
                issue = "Finish on a different pad."
        elif point is not None:
            point = e._snap(*point)
        try:
            proposal = self._proposal(point)
        except ValueError:
            e.notice.set("Stay inside the board and use at most 64 segments.")
            return None
        issue = issue or clearance_issue(e.layout, proposal, e.rules)
        scale = e._transform()[0]
        for t in proposal.tracks:
            if t in self.base.tracks:
                continue
            color = "#ff536b" if issue else ("#77d8ff" if t.layer == "B.Cu" else "#57f7bd")
            e.canvas.create_line(*e._canvas_xy(*t.start), *e._canvas_xy(*t.end), width=max(3, scale*e.rules.width_mm),
                                 fill=color, capstyle="round", tags=("copper-draft", "conflict" if issue else "clear"))
        if self.via_point:
            x, y = e._canvas_xy(*self.via_point)
            r = max(3, scale*e.rules.via_mm/2)
            e.canvas.create_oval(x-r, y-r, x+r, y+r, outline="#ffe19a", width=2, tags=("copper-draft",))
        action = "Release to apply" if self.drag else "Click to continue"
        e.notice.set(f"Blocked · {issue}" if issue else f"{action} · Clearance OK · Esc cancels")
        return None if issue else proposal

    def motion(self, event):
        if self.path or self.drag:
            point = self.editor._board_point(event)
            self._preview(point, self._pin(point) if self.path else None)

    def _extend(self, point, pin):
        proposal = self._preview(point, pin)
        if proposal is not None:
            if pin:
                self._commit(proposal)
            else:
                self.path.append(self.editor._snap(*point))

    def release(self, event):
        if not self.drag:
            return
        if event is None or not self.editor.canvas.find_withtag("copper-draft"):
            self.cancel()
            return
        proposal = self._preview(self.editor._board_point(event))
        if proposal is not None:
            self._commit(proposal)
        else:
            self.drag = self.base = None
            self.editor.canvas.delete("copper-draft")

    def via(self):
        if len(self.path) < 2 or self.via_point or self.base.via:
            self.editor.notice.set("Place a bend first. Only one via is supported.")
            return
        self.via_point = self.path[-1]
        if self._preview(None) is None:
            self.via_point = None
        else:
            self.editor.notice.set("B.Cu · Finish on a matching J1 pad.")

    def back(self):
        if len(self.path) < 2:
            self.cancel()
            return
        if self.path[-1] == self.via_point:
            self.via_point = None
        else:
            self.path.pop()
        self._preview(None)

    def remove(self, event):
        if self.path or self.drag:
            self.cancel()
            return
        e = self.editor
        copper = self._snapshot()
        if copper is None:
            return
        hit = self._pick(copper, e._board_point(event))
        if not hit or len(hit[1]) != 2:
            e.notice.set("Right-click a two-segment bend to remove it.")
            return
        p, (i, j) = hit
        a, b = copper.tracks[i], copper.tracks[j]
        joined = Track(net=a.net, layer=a.layer, start=a.end if a.start == p else a.start,
                       end=b.end if b.start == p else b.start)
        tracks = list(copper.tracks)
        tracks[i] = joined
        tracks.pop(j)
        proposal = ManualCopper(tracks=tuple(tracks), via=copper.via)
        if issue := clearance_issue(e.layout, proposal, e.rules):
            e.notice.set(f"Blocked · {issue}")
        else:
            self._commit(proposal)
