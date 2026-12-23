"""Dragging the points of the motion trail. The position curves follow."""
from dataclasses import dataclass, replace

from . import kritaui as k
from .canvas_input import CanvasInput
from .qt import *

KEY_HIT, FRAME_HIT = 8, 5
CHANNELS = ("pos_x", "pos_y")


# ---- curves, without Krita ----------------------------------------------------

@dataclass(frozen=True)
class Key:
    """A key of a curve. The tangents are offsets from it: (frames, value)."""
    value: float
    interpolation: int
    mode: int = k.SMOOTH
    left: tuple = (0.0, 0.0)
    right: tuple = (0.0, 0.0)


def _neighbors(keys, time):
    """The last key at or before a frame, and the first one after it."""
    before = [t for t in keys if t <= time]
    after = [t for t in keys if t > time]
    return max(before, default=None), min(after, default=None)


def _segment(keys, a, b):
    """Control points of a Bezier segment. As Krita does, keep time from running back."""
    length = b - a
    (rx, ry), (lx, ly) = keys[a].right, keys[b].left
    if rx < 0:
        rx = ry = 0.0
    elif rx > length:
        rx, ry = length, ry * length / rx
    if lx > 0:
        lx = ly = 0.0
    elif lx < -length:
        lx, ly = -length, ly * length / -lx
    va, vb = keys[a].value, keys[b].value
    return (a, va), (a + rx, va + ry), (b + lx, vb + ly), (b, vb)


def _mix(p, q, u):
    return p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u


def _split(points, u):
    """De Casteljau: the control points of both halves of a cubic."""
    p0, p1, p2, p3 = points
    a, b, c = _mix(p0, p1, u), _mix(p1, p2, u), _mix(p2, p3, u)
    d, e = _mix(a, b, u), _mix(b, c, u)
    return (p0, a, d, _mix(d, e, u)), (_mix(d, e, u), e, c, p3)


def _parameter(points, time, tolerance):
    low, high = 0.0, 1.0
    while True:
        u = (low + high) / 2
        x = _split(points, u)[0][3][0]
        if abs(x - time) <= tolerance or high - low < 1e-12:
            return u
        if x < time:
            low = u
        else:
            high = u


def evaluate(keys, time):
    """The value of a curve at a frame, as Krita calculates it."""
    a, b = _neighbors(keys, time)
    if a is None:
        return keys[b].value
    if b is None or a == time or keys[a].interpolation == k.CONSTANT:
        return keys[a].value
    if keys[a].interpolation == k.LINEAR:
        return keys[a].value + (keys[b].value - keys[a].value) * (time - a) / (b - a)
    points = _segment(keys, a, b)
    # Krita stops its search at this distance from the frame.
    return _split(points, _parameter(points, time, 0.05))[0][3][1]


def insert_key(keys, time):
    """The same curve with one more key. Its shape does not change."""
    if time in keys:
        return dict(keys)
    a, b = _neighbors(keys, time)
    result = dict(keys)
    if a is None or b is None:
        # Outside the keys the curve is flat.
        near = keys[b if a is None else a]
        third = abs(time - (b if a is None else a)) / 3
        result[time] = Key(near.value, near.interpolation,
                           left=(-third, 0.0), right=(third, 0.0))
    elif keys[a].interpolation == k.BEZIER:
        points = _segment(keys, a, b)
        first, second = _split(points, _parameter(points, time, 1e-6))

        def offset(p, q):
            return p[0] - q[0], p[1] - q[1]
        result[a] = replace(keys[a], right=offset(first[1], first[0]))
        result[b] = replace(keys[b], left=offset(second[2], second[3]))
        result[time] = Key(first[3][1], k.BEZIER, left=offset(first[2], first[3]),
                           right=offset(second[1], second[0]))
    else:
        result[time] = Key(evaluate(keys, time), keys[a].interpolation)
    return result


def move_key(keys, time, delta):
    """The curve after its value at a frame was moved. Adds a key if there is none."""
    result = insert_key(keys, time)
    result[time] = replace(result[time], value=result[time].value + delta)
    return result


# ---- curves in Krita ----------------------------------------------------------

def read_keys(ui, row):
    def pair(point):
        return (point.x(), point.y()) if point is not None else (0.0, 0.0)
    return {t: Key(ui.get(row, t, k.SCALAR_VALUE), ui.get(row, t, k.INTERPOLATION),
                   ui.get(row, t, k.TANGENTS_MODE), pair(ui.get(row, t, k.LEFT_TANGENT)),
                   pair(ui.get(row, t, k.RIGHT_TANGENT))) for t in ui.key_times(row)}


def write_keys(ui, row, before, after):
    """Write what differs."""
    for time, key in sorted(after.items()):
        old = before.get(time)
        # A new key gets its value first, because that is what creates it.
        for name, role in (("value", k.SCALAR_VALUE), ("interpolation", k.INTERPOLATION),
                           ("mode", k.TANGENTS_MODE), ("left", k.LEFT_TANGENT),
                           ("right", k.RIGHT_TANGENT)):
            value = getattr(key, name)
            if old is None or getattr(old, name) != value:
                ui.set(row, time, role,
                       QPointF(*value) if isinstance(value, tuple) else value)


# ---- the tool -----------------------------------------------------------------

class TrailEditor:
    """Lets the user drag the trail that an Overlay draws."""

    def __init__(self, overlay, undo):
        self.overlay, self.undo, self.ui = overlay, undo, overlay.ui
        self.input = CanvasInput(overlay.canvas_widget, self)
        self.input.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dots = []
        self.hovered = self.dragged = None
        self.curves = self.edited = None

    def close(self):
        self.input.hide()
        self.input.setParent(None)
        self.input.deleteLater()

    def _rows(self):
        """{channel: [rows]} of the position curves that have keys."""
        rows = {name: [] for name in CHANNELS}
        for row in self.ui.rows():
            name = (self.ui.get(row, 0, k.CHANNEL_ID) or "").replace("transform_", "", 1)
            if name in rows and self.ui.key_times(row):
                rows[name].append(row)
        return rows

    def state(self, mask):
        """What the handles depend on, apart from what the overlay checks itself."""
        if mask is None or not self.overlay.settings["trail_edit"]:
            return None
        return self._locked(mask), mask.visible()

    def _locked(self, node):
        while node is not None:
            if node.locked():
                return True
            node = node.parentNode()
        return False

    def _problem(self):
        """Why the trail can't be edited, or an empty string."""
        overlay = self.overlay
        if overlay.document.activeNode().uniqueId() != overlay.mask.uniqueId():
            return "Select the Transform Mask to edit its trail"
        if self._locked(overlay.mask):
            return "The Transform Mask or its layer is locked"
        if not overlay.mask.visible():
            return "The Transform Mask is hidden"
        counts = [len(rows) for rows in self._rows().values()]
        if 0 in counts:
            return "The mask has no position keys. Press S to set one"
        if max(counts) > 1:
            return "Select only one Transform Mask to edit its trail"
        return ""

    def place(self):
        """Put the handles on the trail. Returns a message when there can be none."""
        self.input.cancel()
        self.hovered = self.dragged = self.edited = None
        overlay = self.overlay
        if not overlay.settings["trail_edit"] or overlay.motion is None or overlay.picking:
            self.input.hide()
            return ""
        problem = self._problem()
        if problem:
            self.input.hide()
            return problem
        self.dots = []
        region, visible = QRegion(), QRectF(overlay.rect()).adjusted(-9, -9, 9, 9)
        for i, (_, _, path) in enumerate(overlay.trail_paths()):
            for time, pos in path:
                if visible.contains(pos):
                    size = KEY_HIT if time in overlay.motion.keys else FRAME_HIT
                    self.dots.append((i, time, pos, size))
                    region = region.united(QRect(int(pos.x()) - size, int(pos.y()) - size,
                                                 2 * size + 1, 2 * size + 1))
        if region.isEmpty():
            self.input.hide()
        else:
            self.input.cover(region)
        return ""

    def _dot_at(self, pos):
        """The nearest dot. A key is preferred to the frames around it."""
        best = None
        for i, time, dot, size in self.dots:
            distance = QLineF(dot, pos).length()
            if distance <= size * 1.5:
                rank = (size != KEY_HIT, distance)
                if best is None or rank < best[0]:
                    best = rank, (i, time)
        return best[1] if best else None

    # ---- pointer ------------------------------------------------------------

    def hover(self, pos):
        hovered = self._dot_at(pos) if pos is not None else None
        if hovered != self.hovered:
            self.hovered = hovered
            self.overlay.update()

    def press(self, pos, _):
        overlay = self.overlay
        found = self._dot_at(pos)
        if found is None:
            return False
        # The transform tool may hold a change that is not in the curves yet.
        k.settle(overlay.document)
        if overlay.motion_changed:
            overlay.refresh()
            found = self._dot_at(pos)
        if found is None or overlay.motion is None or self._problem():
            return False
        self.hovered = self.dragged = found
        self.motion = overlay.motion
        self.point = overlay.trail_points()[found[0]][1]
        self.rows = {name: rows[0] for name, rows in self._rows().items()}
        self.curves = {name: read_keys(self.ui, row) for name, row in self.rows.items()}
        # The offset between the pointer and the middle of the dot stays the same.
        self.grab = self._dot_position() - pos
        return True

    def _dot_position(self):
        overlay, time = self.overlay, self.dragged[1]
        return (overlay._local_to_image(time) * overlay._matrix()).map(self.point)

    def drag(self, pos, modifiers):
        overlay, time = self.overlay, self.dragged[1]
        matrix = self.motion.matrix(time)
        old = matrix.map(self.point)
        to_canvas = overlay.outer * overlay._matrix()
        target = pos + self.grab
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            start = to_canvas.map(old)
            if abs(target.x() - start.x()) > abs(target.y() - start.y()):
                target.setY(start.y())
            else:
                target.setX(start.x())
        inverse, ok = to_canvas.inverted()
        if not ok:
            return
        # The position is the last step of the mask's transform, so moving it by
        # a distance moves every point of the layer by that distance.
        delta = inverse.map(target) - old
        self.edited = {name: move_key(self.curves[name], time, change)
                       for name, change in zip(CHANNELS, (delta.x(), delta.y()))}
        times = [time]
        for keys in self.edited.values():
            before = [t for t in keys if t < time]
            after = [t for t in keys if t > time]
            times += [max(before, default=self.motion.start),
                      min(after, default=self.motion.end)]
        overlay.motion = self.motion.with_curves(
            {name: (lambda t, keys=keys: evaluate(keys, t))
             for name, keys in self.edited.items()}, min(times), max(times))
        overlay.motion.keys.add(time)
        overlay.update()

    def release(self, moved):
        edited, self.edited, self.dragged = self.edited, None, None
        if moved and edited is not None:
            def write():
                for name, row in self.rows.items():
                    write_keys(self.ui, row, self.curves[name], edited[name])
            with self.undo:
                self.ui.edit_curves(write)
        self.overlay.settings_changed()

    # ---- painting -----------------------------------------------------------

    def paint(self, painter):
        """Mark the dot under the pointer and name its frame."""
        found = self.dragged or self.hovered
        if found is None:
            return
        index, time = found
        color, _, path = self.overlay.trail_paths()[index]
        pos = dict(path).get(time)
        if pos is None:
            return
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0, 160), 4))
        painter.drawEllipse(pos, 7, 7)
        painter.setPen(QPen(color, 2))
        painter.drawEllipse(pos, 7, 7)
        text = "Frame %d" % time
        if time not in self.overlay.motion.keys:
            text += " (drag to add a key)"
        self.overlay.paint_label(painter, text, pos.toPoint() + QPoint(14, -30))
