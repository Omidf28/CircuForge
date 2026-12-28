"""Mouse gestures for routing and reshaping RC copper on the board canvas."""

from math import dist
from tkinter import BooleanVar, StringVar, ttk

from circuforge.domain.board_placement import MAX_TRACKS, MAX_VIAS, ManualCopper, Track
from circuforge.domain.manual_routing import clearance_issue, net_issue, on_pad, pins, point_gap, snapshot
from circuforge.domain.rc_router import route_layout
from circuforge.domain.smart_routing import suggest
from circuforge.domain.shove import shove, optimize, length
from circuforge.domain.trace_shortcuts import shortcuts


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
        self.via_indices = []
        self.steps = []
        # A draft redo is a saved bend (including any shove), or None for a via.
        self.redo_steps = []
        self.smart = BooleanVar(editor)
        tools = ttk.Frame(self.bar)
        tools.pack(fill="x")
        self.fabrication = ttk.Button(tools, text="Export ZIP…", width=-1, command=editor.export_fabrication)
        self.fabrication.pack(side="right")
        self.viewer = ttk.Button(tools, text="Gerber / DFM", width=-1, command=editor.open_gerber)
        self.viewer.pack(side="right")
        self.plane = BooleanVar(editor)
        self.plane_toggle = ttk.Checkbutton(tools, text="GND plane", variable=self.plane,
                                            command=self.toggle_plane)
        self.plane_toggle.pack(side="left")
        ttk.Button(tools, text="Net lock", width=-1, command=self.toggle_lock).pack(side="left")
        ttk.Button(tools, text="Optimize", width=-1, command=self.optimize_routes).pack(side="left")
        self.lock_status = StringVar(editor)
        ttk.Label(tools, textvariable=self.lock_status, wraplength=92).pack(side="left", padx=3)
        actions = ttk.Frame(self.bar)
        actions.pack(fill="x")
        modes = ttk.Frame(actions)
        modes.pack(side="left")
        self.push = BooleanVar(editor)
        for label, variable in (("Smart 45°", self.smart), ("Shove", self.push)):
            ttk.Checkbutton(modes, text=label, variable=variable,
                            command=self._mode_changed).pack(anchor="w")
        for label, action in (("Back", self.back), ("Via", self.via), ("Cancel", self.cancel),
                              ("Clear net", self.clear_net), ("Start blank", self.blank),
                              ("Auto route", self.reset)):
            ttk.Button(actions, text=label, width=-1, command=action).pack(side="left", padx=2)
        editor.canvas.bind("<Motion>", self.motion)
        editor.canvas.bind("<BackSpace>", lambda event: self.back() if self.enabled.get() else None)

    def _mode_changed(self):
        if self.path:
            self._preview(None)

    @property
    def via_point(self):
        return self.path[self.via_indices[-1]] if self.via_indices else None

    @property
    def layer(self):
        return "B.Cu" if len(self.via_indices) % 2 else "F.Cu"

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
        self.steps.clear()
        self.redo_steps.clear()
        self.editor._refresh_history_buttons()
        self.via_indices.clear()
        self.drag = self.base = self.net = None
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

    def toggle_plane(self):
        e = self.editor
        if self.path or self.drag:
            self.plane.set(e.layout.ground_plane)
            e.notice.set("Finish or cancel the stroke before changing the plane.")
            return
        e._remember(e.layout)
        e._set_layout(e.layout.with_ground_plane(self.plane.get()))
        e.notice.set("B.Cu ground plane enabled for routed export." if self.plane.get()
                     else "Ground plane disabled.")

    def refresh_locks(self):
        copper = self.editor.layout.copper
        self.plane.set(self.editor.layout.ground_plane)
        self.lock_status.set("Locked: " + (", ".join(copper.locked_nets) if copper and copper.locked_nets else "none"))

    def toggle_lock(self):
        net = self.editor.active_net
        copper = self._snapshot()
        if not copper or not any(t.net == net for t in copper.tracks):
            self.editor.notice.set("Choose a routed net first.")
            return
        locks = set(copper.locked_nets)
        locks.symmetric_difference_update({net})
        self._commit(ManualCopper(tracks=copper.tracks, vias=copper.vias, locked_nets=tuple(sorted(locks))))

    def optimize_routes(self):
        copper = self._snapshot()
        if self.path or self.drag or not copper or route_layout(self.editor.layout, rules=self.editor.rules).error:
            self.editor.notice.set("Finish a complete, valid route before optimizing.")
            return
        result = optimize(self.editor.layout, copper, self.editor.rules)
        if copper != result:
            self._commit(result)
        self.editor.notice.set(f"Copper length: {length(copper):.3f} → {length(result):.3f} mm")

    def _locked(self, net=None):
        copper = self.editor.layout.copper
        if copper and copper.locked_nets and (net is None or net in copper.locked_nets):
            self.editor.notice.set("Unlock the protected net before editing.")
            return True
        return False

    def reset(self):
        if self._locked():
            return
        self._commit(None)

    def blank(self):
        if self._locked():
            return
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
        if not self._locked(net):
            self._commit(copper.without(net))

    def _pin(self, point):
        for name, pad in pins(self.editor.layout).items():
            if (abs(point[0]-pad.x_mm) <= pad.width_mm/2 and
                    abs(point[1]-pad.y_mm) <= pad.height_mm/2):
                return name, pad
        return None

    def _visible(self, t):
        copper = self.editor.layout.copper
        return self.editor.active_net in (None, t.net) and not (copper and t.net in copper.locked_nets)

    def _joints(self, copper):
        pads = pins(self.editor.layout).values()
        joints = {}
        for i, t in enumerate(copper.tracks):
            if not self._visible(t):
                continue
            for point in (t.start, t.end):
                if (t.net, point) in copper.vias:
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
            if self._locked(pad.net):
                return
            if e.active_net not in (None, pad.net):
                e.notice.set(f"Select {pad.net} or All nets to start here.")
                return
            self.net = pad.net
            # Keep a partially drawn VOUT tree while the third pad is being added.
            self.base = copper if net_issue(e.layout, copper, self.net) else copper.without(self.net)
            self.original = self.base
            self.path = [(pad.x_mm, pad.y_mm)]
            e._refresh_history_buttons()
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
            return ManualCopper(tracks=tuple(tracks), vias=self.base.vias, locked_nets=self.base.locked_nets)
        tracks = list(self.base.tracks)
        layer = "F.Cu"
        points = self.path + ([point] if point is not None else [])
        for i, (a, b) in enumerate(zip(points, points[1:])):
            if i in self.via_indices:
                layer = "B.Cu" if layer == "F.Cu" else "F.Cu"
            tracks.append(Track(net=self.net, layer=layer, start=a, end=b))
        vias = self.base.vias + tuple((self.net, self.path[i]) for i in self.via_indices)
        return ManualCopper(tracks=tuple(tracks), vias=vias, locked_nets=self.base.locked_nets)

    def _push_preview(self, point):
        fixed = self._proposal(None)
        start = self.path[-1]
        paths = shortcuts(start, point) if self.smart.get() else [(start, point)]
        for path in paths:
            points = [(round(x, 6), round(y, 6)) for x, y in path]
            added = tuple(Track(net=self.net, layer=self.layer, start=a, end=b)
                          for a, b in zip(points, points[1:]) if a != b)
            if added and (result := shove(self.editor.layout, fixed, added, self.editor.rules)):
                self.added_count = len(added)
                return result
        return None

    def _preview(self, point, pin=None):
        e = self.editor
        e.canvas.delete("copper-draft")
        issue = ""
        if pin:
            name, pad = pin
            point = pad.x_mm, pad.y_mm
            if pad.net != self.net:
                issue = f"{name} belongs to {pad.net}, not {self.net}."
            elif self.layer == "B.Cu" and not pad.drill_mm:
                issue = "B.Cu must finish on a through-hole pad."
            elif point == self.path[0]:
                issue = "Finish on a different pad."
        elif point is not None:
            point = e._snap(*point)
        try:
            self.added_count = 0
            proposal = None
            if self.path and self.push.get() and point is not None and not issue:
                proposal = self._push_preview(point)
            if proposal is None and self.path and self.smart.get() and point is not None and not issue:
                fixed = self._proposal(None)
                path = suggest(e.layout, fixed, e.rules, self.net, self.layer, self.path[-1], point)
                if path:
                    added = tuple(Track(net=self.net, layer=self.layer, start=a, end=b)
                                  for a, b in zip(path, path[1:]))
                    proposal = ManualCopper(tracks=fixed.tracks + added, vias=fixed.vias,
                                            locked_nets=fixed.locked_nets)
                else:
                    proposal = self._proposal(point)
                    issue = clearance_issue(e.layout, proposal, e.rules) or "No clear 45° path. Add a bend."
            if proposal is None:
                proposal = self._proposal(point)
        except ValueError:
            e.notice.set("Stay inside the board and use at most 64 segments.")
            return None
        issue = issue or clearance_issue(e.layout, proposal, e.rules)
        scale = e._transform()[0]
        shifted = set()
        for t in proposal.tracks:
            if t in (self.original if self.path else self.base).tracks:
                continue
            color = "#ff536b" if issue else ("#77d8ff" if t.layer == "B.Cu" else "#57f7bd")
            if self.path and t.net != self.net and not issue:
                shifted.add(t.net)
                color = "#ffc857"
            e.canvas.create_line(*e._canvas_xy(*t.start), *e._canvas_xy(*t.end), width=max(3, scale*e.rules.width_mm),
                                 fill=color, capstyle="round", tags=("copper-draft", "conflict" if issue else "clear"))
        for i in self.via_indices:
            x, y = e._canvas_xy(*self.path[i])
            r = max(3, scale*e.rules.via_mm/2)
            e.canvas.create_oval(x-r, y-r, x+r, y+r, outline="#ffe19a", width=2, tags=("copper-draft",))
        action = "Release to apply" if self.drag else f"{self.layer} · Click to continue"
        if shifted:
            action = "Shove " + ", ".join(sorted(shifted)) + " · " + action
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
                self.steps.append((len(self.path), self.base))
                if self.added_count:
                    # The suffix holds the previous legs and this click's new legs.
                    count = len(self.path) - 1 + self.added_count
                    self.base = ManualCopper(tracks=proposal.tracks[:-count], vias=self.base.vias,
                                             locked_nets=self.base.locked_nets)
                offset = len(self.base.tracks) + len(self.path) - 1
                self.path.extend(t.end for t in proposal.tracks[offset:])
                self.redo_steps.clear()
                self.editor._refresh_history_buttons()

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
        if len(self.path) < 2 or len(self.path)-1 in self.via_indices:
            self.editor.notice.set("Place a new bend first.")
            return
        if len(self.via_indices) + len(self.base.vias) >= MAX_VIAS:
            self.editor.notice.set(f"Use at most {MAX_VIAS} vias per board.")
            return
        self.via_indices.append(len(self.path)-1)
        if self._preview(None) is None:
            warning = self.editor.notice.get()
            self.via_indices.pop()
            self._preview(None)
            self.editor.notice.set(warning)
        else:
            self.redo_steps.clear()
            self.editor._refresh_history_buttons()
            self.editor.notice.set(f"{self.layer} · Click another bend or a matching pad.")

    def back(self):
        if len(self.path) < 2:
            self.cancel()
            return
        if len(self.path)-1 in self.via_indices:
            self.redo_steps.append(None)
            self.via_indices.pop()
        else:
            length, previous = self.steps.pop()
            self.redo_steps.append((self.path[length:], self.base))
            self.base = previous
            del self.path[length:]
        self._preview(None)
        self.editor._refresh_history_buttons()

    def forward(self):
        if not self.path or not self.redo_steps:
            return
        step = self.redo_steps.pop()
        if step is None:
            self.via_indices.append(len(self.path)-1)
        else:
            self.steps.append((len(self.path), self.base))
            points, self.base = step
            self.path.extend(points)
        if self._preview(None) is None:
            # A changed clearance rule can make a previous draft invalid.
            warning = self.editor.notice.get()
            self.back()
            self.editor.notice.set(warning)
        self.editor._refresh_history_buttons()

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
        proposal = ManualCopper(tracks=tuple(tracks), vias=copper.vias, locked_nets=copper.locked_nets)
        if issue := clearance_issue(e.layout, proposal, e.rules):
            e.notice.set(f"Blocked · {issue}")
        else:
            self._commit(proposal)
