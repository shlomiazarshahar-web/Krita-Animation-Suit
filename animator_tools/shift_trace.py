"""Shift & Trace: move the neighboring drawings aside to draw between them.

Only pictures of the drawings are moved, on top of the canvas. The drawings
themselves are never changed, and the shifts are not saved with the document.
"""
import math

from . import mask as masks
from . import pixels
from .canvas_input import CanvasInput
from .qt import *

BEFORE, AFTER = QColor("#ff5252"), QColor("#40c4ff")
HANDLE = 8       # Radius of the rotation handle.
HANDLE_GAP = 26  # Its distance from the box.
MAX_BLANKS = 5   # Blank drawings to skip while looking for a neighbor.


def moved(shift, dx, dy):
    return shift * QTransform.fromTranslate(dx, dy)


def rotated(shift, center, degrees):
    """Turn a shifted drawing around a point of the canvas."""
    turn = QTransform()
    turn.rotate(degrees)
    return (shift * QTransform.fromTranslate(-center.x(), -center.y()) * turn
            * QTransform.fromTranslate(center.x(), center.y()))


def angle(center, point):
    return math.degrees(math.atan2(point.y() - center.y(), point.x() - center.x()))


def layer_transform(layer):
    """The Transform Masks on a layer and its groups, at the current frame."""
    result = QTransform()
    while layer is not None:
        for child in layer.childNodes():
            if masks.is_transform_mask(child) and child.visible():
                result = result * child.finalAffineTransform()
        layer = layer.parentNode()
    return result


class ShiftTrace:
    """Draws the two neighbors for an Overlay, and moves them with the pointer."""

    def __init__(self, overlay):
        self.overlay, self.settings = overlay, overlay.settings
        self.input = CanvasInput(overlay.canvas_widget, self)
        self.shifts = {}     # (layer, key shown, neighbor's key): QTransform
        self.contents = {}   # key: Content of the layer that is shown
        self.shown = None    # (layer, key shown)
        self.history = -1
        self.neighbors = []  # [(key, color)], the previous one first
        self.selected = 0
        self.message = ""
        self.image = None
        self.layer = self.action = None

    def close(self):
        self.input.hide()
        self.input.setParent(None)
        self.input.deleteLater()

    # ---- state --------------------------------------------------------------

    def _history(self):
        view = self.overlay.ui.history
        return view.currentIndex().row() if view is not None else -1

    def state(self):
        """What the picture depends on, apart from what the overlay checks itself."""
        if not self.settings["shift_trace"]:
            return None
        # A stroke, an undo or a redo may have changed a drawing.
        return self._history()

    def update(self, document, node):
        self.message, self.image, self.neighbors = "", None, []
        self.document, self.layer = document, None
        self.input.cancel()
        self.action = None
        if not self.settings["shift_trace"]:
            self.contents.clear()
            self.shown = None
            self.input.hide()
            return
        self.message = self._load(document, node)
        if self.neighbors and self.settings["shift_move"]:
            self.input.cover()
            self.input.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.input.hide()

    def _load(self, document, node):
        """Find and read the neighbors. Returns a message when there are none."""
        if node is None or node.type() != "paintlayer":
            return "Shift & Trace: select a paint layer"
        if not node.animated():
            return "Shift & Trace: the layer has no drawings on the timeline"
        if node.colorModel() != "RGBA" or node.colorDepth() not in ("U8", "U16"):
            return "Shift & Trace works on RGB layers of 8 or 16 bits"
        now = document.currentTime()
        key = pixels.active_key(node, now)
        shown = node.uniqueId().toString(), key
        history = self._history()
        if shown != self.shown or history < self.history:
            self.contents.clear()
        else:
            self.contents.pop(key, None)
        self.shown, self.history, self.layer = shown, history, node
        last = max(document.fullClipRangeEndTime(), document.animationLength(), now)
        for times, color in ((range((key or 0) - 1, -1, -1), BEFORE),
                             (range(now + 1, last + 1), AFTER)):
            neighbor = self._neighbor(times)
            if neighbor is not None:
                self.neighbors.append((neighbor, color))
        self.selected = min(self.selected, max(len(self.neighbors) - 1, 0))
        if not self.neighbors:
            return "Shift & Trace: there is no drawing before or after this one"
        return ""

    def _neighbor(self, times):
        """The nearest key that is not blank."""
        blanks = 0
        for time in times:
            if self.layer.hasKeyframeAtTime(time):
                content = self._content(time)
                if content is not None and content.image is not None:
                    return time
                blanks += 1
                if blanks == MAX_BLANKS:
                    break
        return None

    def _content(self, key):
        if key not in self.contents:
            self.contents[key] = pixels.read_layer(self.document, self.layer, key)
        return self.contents[key]

    def reset(self):
        """Put both neighbors back. Returns a message when nothing was shifted."""
        ids = [self._id(key) for key, _ in self.neighbors]
        if not any(i in self.shifts for i in ids):
            return "The drawings are not shifted"
        for i in ids:
            self.shifts.pop(i, None)
        self._changed()
        return None

    def _changed(self):
        self.image = None
        self.overlay.update()

    # ---- geometry -----------------------------------------------------------

    def _id(self, key):
        return self.shown + (key,)

    def shift(self, index):
        return self.shifts.get(self._id(self.neighbors[index][0]), QTransform())

    def _to_canvas(self):
        return layer_transform(self.layer) * self.overlay._matrix()

    def _rect(self, index):
        content = self._content(self.neighbors[index][0])
        size = content.image.size()
        return QRectF(content.x, content.y, size.width() * content.scale,
                      size.height() * content.scale)

    def _box(self, index, view):
        return (self.shift(index) * view).map(QPolygonF(self._rect(index)))

    def _handle(self, index, view):
        """The rotation handle: outside the middle of the box's top edge."""
        top_left, top_right, bottom_right, bottom_left = list(self._box(index, view))[:4]
        top, bottom = (top_left + top_right) / 2, (bottom_left + bottom_right) / 2
        line = QLineF(bottom, top)
        if line.length() < 1:
            return top - QPointF(0, HANDLE_GAP)
        return line.pointAt(1 + HANDLE_GAP / line.length())

    def _hit(self, index, view, pos):
        """2 on the drawing's pixels, 1 inside its box, 0 outside."""
        if not self._box(index, view).containsPoint(pos, Qt.FillRule.OddEvenFill):
            return 0
        back, ok = (self.shift(index) * view).inverted()
        content = self._content(self.neighbors[index][0])
        if ok:
            point = back.map(pos)
            x = int((point.x() - content.x) / content.scale)
            y = int((point.y() - content.y) / content.scale)
            # A thin line is hard to hit exactly.
            for dx in range(-4, 5, 2):
                for dy in range(-4, 5, 2):
                    if (content.image.rect().contains(x + dx, y + dy)
                            and content.image.pixelColor(x + dx, y + dy).alpha() > 40):
                        return 2
        return 1

    # ---- pointer ------------------------------------------------------------

    def hover(self, pos):
        pass

    def press(self, pos, modifiers):
        view = self._to_canvas()
        back, ok = view.inverted()
        if not ok:
            return False
        rotate = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        self.other = None
        if QLineF(pos, self._handle(self.selected, view)).length() <= HANDLE * 1.6:
            rotate = True
        else:
            hits = [self._hit(i, view, pos) for i in range(len(self.neighbors))]
            best = max(range(len(hits)), key=lambda i: (hits[i], i == self.selected))
            if hits[best]:
                self.selected = best
                # A click where both drawings lie goes on to the other one.
                others = [i for i, hit in enumerate(hits) if hit and i != best]
                self.other = others[0] if others else None
        self.back, self.start = back, back.map(pos)
        self.first = self.shift(self.selected)
        self.center = self.first.map(self._rect(self.selected).center())
        self.action = "rotate" if rotate else "move"
        self.overlay.update()
        return True

    def drag(self, pos, modifiers):
        point = self.back.map(pos)
        if self.action == "rotate":
            degrees = angle(self.center, point) - angle(self.center, self.start)
            if modifiers & Qt.KeyboardModifier.ShiftModifier:
                degrees = round(degrees / 15) * 15
            shift = rotated(self.first, self.center, degrees)
        else:
            d = point - self.start
            if modifiers & Qt.KeyboardModifier.ShiftModifier:
                d = QPointF(d.x(), 0) if abs(d.x()) > abs(d.y()) else QPointF(0, d.y())
            shift = moved(self.first, d.x(), d.y())
        self.shifts[self._id(self.neighbors[self.selected][0])] = shift
        self._changed()

    def release(self, was_moved):
        if not was_moved and self.other is not None:
            self.selected = self.other
        self.action = None
        self.overlay.update()

    # ---- painting -----------------------------------------------------------

    def paint(self, painter):
        if not self.neighbors:
            return
        view = self._to_canvas()
        if self.image is None:
            self.image = self._render(view)
        painter.drawImage(0, 0, self.image)
        if self.settings["shift_move"]:
            for i in range(len(self.neighbors)):
                self._paint_box(painter, i, view)

    def _render(self, view):
        ratio = self.overlay.devicePixelRatioF()
        image = QImage(int(self.overlay.width() * ratio),
                       int(self.overlay.height() * ratio),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(0)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(self.settings["shift_opacity"] / 100)
        for i, (key, color) in enumerate(self.neighbors):
            name = key, color.name()
            if name not in self.contents:
                self.contents[name] = self._content(key).tinted(color, 0.8)
            painter.setTransform(self.shift(i) * view)
            self.contents[name].draw(painter)
        # The current drawing stays uncovered, as if it lies on top.
        content = self._content(self.shown[1])
        if content is not None:
            painter.setOpacity(1)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_DestinationOut)
            painter.setTransform(view)
            content.draw(painter)
        painter.end()
        return image

    def _paint_box(self, painter, index, view):
        key, color = self.neighbors[index]
        selected = index == self.selected
        box = self._box(index, view)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0, 120), 3 if selected else 2))
        painter.drawPolygon(box)
        style = Qt.PenStyle.SolidLine if selected else Qt.PenStyle.DashLine
        painter.setPen(QPen(color, 1.5 if selected else 1, style))
        painter.drawPolygon(box)
        if selected:
            corners = list(box)
            handle = self._handle(index, view)
            painter.drawLine(QLineF((corners[0] + corners[1]) / 2, handle))
            painter.setPen(QPen(QColor(0, 0, 0, 160), 1))
            painter.setBrush(color)
            painter.drawEllipse(handle, HANDLE, HANDLE)
            self.overlay.paint_label(painter, "Frame %d" % key,
                                     handle.toPoint() + QPoint(HANDLE + 14, -10))
