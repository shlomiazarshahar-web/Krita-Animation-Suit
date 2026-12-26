"""Normalized view of the curves docker: every curve is drawn on its own 0..1 range."""
import math

from . import kritaui as k
from .curves import read_keys, replace_keys, select_keys
from .qt import *

PADDING = 18
HIT = 9


class NormalizedView(QObject):
    """Takes over painting and left-button editing in Krita's curves view."""

    def __init__(self, ui, undo, document, parent=None):
        super().__init__(parent)
        self.ui, self.undo, self.document = ui, undo, document
        self.viewport = ui.curves.viewport()
        self.header = ui.values_header.viewport()
        self.enabled = False
        self.curves = None
        self.show_all()
        self.press = self.drag = self.band = None
        for signal in (ui.model.dataChanged, ui.model.rowsInserted,
                       ui.model.rowsRemoved):
            signal.connect(self._invalidate)

    def close(self):
        self.set_enabled(False)
        for signal in (self.ui.model.dataChanged, self.ui.model.rowsInserted,
                       self.ui.model.rowsRemoved):
            try:
                signal.disconnect(self._invalidate)
            except (TypeError, RuntimeError):
                pass

    def set_enabled(self, on):
        if on != self.enabled:
            self.enabled = on
            self.show_all()
            for widget in (self.viewport, self.header):
                (widget.installEventFilter if on else widget.removeEventFilter)(self)
                widget.update()

    def _invalidate(self, *_):
        self.curves = None

    # ---- geometry -----------------------------------------------------------

    def _load(self):
        """Read keys and value ranges of the visible curves."""
        self.curves = {}
        for row in self.ui.rows():
            times = self.ui.key_times(row)
            if not times or not self.ui.is_visible(row):
                continue
            get = self.ui.get
            keys = [(t, get(row, t, k.SCALAR_VALUE), get(row, t, k.INTERPOLATION),
                     get(row, t, k.LEFT_TANGENT) or QPointF(),
                     get(row, t, k.RIGHT_TANGENT) or QPointF()) for t in times]
            values = [get(row, t, k.SCALAR_VALUE)
                      for t in range(times[0], times[-1] + 1)]
            self.curves[row] = (keys, min(values), max(values),
                                get(row, 0, k.CURVE_COLOR))

    def _x(self, time):
        header = self.ui.time_header
        size = header.defaultSectionSize()
        return time * size - header.offset() + size / 2

    def _span(self, row):
        """Lowest value and height of a curve. A flat curve sits in the middle."""
        _, low, high, _ = self.curves[row]
        if high - low < 1e-6:
            size = max(abs(low) * 0.5, 1.0)
            return low - size / 2, size
        return low, high - low

    def _height(self):
        return max(self.viewport.height() - 2 * PADDING, 1)

    def _y(self, row, value):
        low, size = self._span(row)
        return self._level_y((value - low) / size)

    def _level_y(self, level):
        """Place of a level on the 0..1 scale."""
        return PADDING + (1 - (level - self.bottom) / self.shown) * self._height()

    def _levels(self):
        """The levels that get a line and a number."""
        step = 2.0 ** math.floor(math.log2(self.shown / 3))
        margin = PADDING / self._height() * self.shown
        first = math.ceil((self.bottom - margin) / step)
        last = math.floor((self.bottom + self.shown + margin) / step)
        return [i * step for i in range(first, last + 1)]

    def show_all(self):
        """Show the whole 0..1 range."""
        self.bottom, self.shown = 0.0, 1.0
        self._update()

    def scale_values(self, factor, y):
        """Zoom by a factor. The level at y, in pixels, stays in place."""
        place = 1 - (y - PADDING) / self._height()
        level = self.bottom + place * self.shown
        self.shown = min(max(self.shown / factor, 0.001), 100.0)
        self.bottom = level - place * self.shown
        self._update()

    def pan_values(self, pixels):
        """Move the curves down by a number of pixels."""
        self.bottom += pixels / self._height() * self.shown
        self._update()

    def _update(self):
        self.viewport.update()
        self.header.update()

    # ---- events -------------------------------------------------------------

    def eventFilter(self, target, event):
        kind = event.type()
        if target is self.header or target == self.header:
            if kind == QEvent.Type.Paint:
                self._paint_header()
                return True
            return False
        if kind == QEvent.Type.Paint:
            self._paint()
            return True
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            if event.button() == Qt.MouseButton.LeftButton:
                self._mouse_press(event)
                return True
        elif kind == QEvent.Type.MouseMove:
            if self.press is not None:
                self._mouse_move(event)
                return True
        elif kind == QEvent.Type.MouseButtonRelease:
            if self.press is not None and event.button() == Qt.MouseButton.LeftButton:
                self._mouse_release()
                return True
        return False

    def _key_at(self, pos):
        best, found = HIT, None
        for row, (keys, _, _, _) in self.curves.items():
            for key in keys:
                distance = (QPointF(self._x(key[0]), self._y(row, key[1]))
                            - pos).manhattanLength()
                if distance < best:
                    best, found = distance, (row, key[0])
        return found

    def _mouse_press(self, event):
        if self.curves is None:
            self._load()
        self.ui.curves.setFocus()
        pos = event_pos(event)
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        hit = self._key_at(pos)
        selection = self.ui.curves.selectionModel()
        self.press, self.drag, self.band = pos, None, None
        self.on_key, self.shift = hit is not None, shift
        if hit is None:
            if not shift:
                selection.clearSelection()
        else:
            index = self.ui.model.index(*hit)
            if not selection.isSelected(index):
                selection.select(index, k.SELECT if shift else k.CLEAR_AND_SELECT)
            selection.setCurrentIndex(index, k.NO_UPDATE)
        self.viewport.update()

    def _mouse_move(self, event):
        pos = event_pos(event)
        offset = pos - self.press
        if self.on_key:
            if (self.drag is None and offset.manhattanLength()
                    < QApplication.startDragDistance()):
                return
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if abs(offset.x()) > abs(offset.y()):
                    offset.setY(0)
                else:
                    offset.setX(0)
            self.drag = offset
        else:
            self.band = QRectF(self.press, pos).normalized()
        self.viewport.update()

    def _mouse_release(self):
        if self.drag is not None:
            self._move_keys(self.drag)
        elif self.band is not None:
            selection = QItemSelection()
            for row, (keys, _, _, _) in self.curves.items():
                for key in keys:
                    if self.band.contains(QPointF(self._x(key[0]),
                                                  self._y(row, key[1]))):
                        index = self.ui.model.index(row, key[0])
                        selection.select(index, index)
            self.ui.curves.selectionModel().select(selection, k.SELECT)
        self.press = self.drag = self.band = None
        self.viewport.update()

    def _drag_steps(self, offset):
        """Frames to move, and the change as a fraction of a curve's own range."""
        frames = round(offset.x() / self.ui.time_header.defaultSectionSize())
        return frames, -offset.y() / self._height() * self.shown

    def _move_keys(self, offset):
        ui = self.ui
        frames, amount = self._drag_steps(offset)
        selected = ui.selected_keys()
        if not selected:
            return
        frames = max(frames, -min(times[0] for times in selected.values()))
        changes = {}
        for row, times in selected.items():
            change = amount * self._span(row)[1]
            keys = read_keys(ui, row)
            moved = {t: keys.pop(t) for t in times}
            for t, key in moved.items():
                keys[t + frames] = key._replace(value=key.value + change)
            changes[row] = keys
        replace_keys(ui, self.undo, self.document(), changes)
        select_keys(ui, {row: [t + frames for t in times]
                         for row, times in selected.items()})

    # ---- painting -----------------------------------------------------------

    def _paint_header(self):
        painter = QPainter(self.header)
        color = self.header.palette().color(QPalette.ColorRole.ButtonText)
        for level in self._levels():
            y = self._level_y(level)
            painter.setPen(color)
            painter.drawText(QRectF(0, y - 9, self.header.width() - 16, 18),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             "%.4g" % level)
            painter.drawLine(QPointF(self.header.width() - 10, y),
                             QPointF(self.header.width(), y))
        painter.end()

    def _paint(self):
        if self.curves is None:
            self._load()
        ui, width, height = self.ui, self.viewport.width(), self.viewport.height()
        painter = QPainter(self.viewport)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        palette = self.viewport.palette()
        text = palette.color(QPalette.ColorRole.Text)
        grid = QColor(text)
        grid.setAlpha(30)
        painter.setPen(grid)
        size = ui.time_header.defaultSectionSize()
        time = max(0, int(ui.time_header.offset() / size) - 1)
        while self._x(time) <= width:
            painter.drawLine(QPointF(self._x(time), 0), QPointF(self._x(time), height))
            time += 1
        for level in self._levels():
            y = self._level_y(level)
            painter.drawLine(QPointF(0, y), QPointF(width, y))
        now = self.document().currentTime() if self.document() else 0
        painter.setPen(QColor("#ff9d3b"))
        painter.drawLine(QPointF(self._x(now), 0), QPointF(self._x(now), height))

        selected = ui.selected_keys()
        for row, (keys, _, _, color) in self.curves.items():
            shown = self._dragged(row, keys, selected.get(row, ()))
            painter.setPen(QPen(color, 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(self._path(row, shown))
            for t, value, _, _, _, chosen in shown:
                painter.setPen(QPen(QColor(0, 0, 0, 120), 1))
                painter.setBrush(QColor("white") if chosen else color)
                radius = 4.5 if chosen else 3.5
                painter.drawEllipse(QPointF(self._x(t), self._y(row, value)),
                                    radius, radius)
        if self.band is not None:
            highlight = palette.color(QPalette.ColorRole.Highlight)
            painter.setPen(highlight)
            highlight.setAlpha(50)
            painter.setBrush(highlight)
            painter.drawRect(self.band)
        painter.end()

    def _dragged(self, row, keys, chosen):
        """Keys as shown now, with an unfinished drag applied to the selected ones."""
        frames, change = 0, 0.0
        if self.drag is not None:
            frames, amount = self._drag_steps(self.drag)
            change = amount * self._span(row)[1]
        moved, still = {}, {}
        for t, value, mode, left, right in keys:
            if t in chosen:
                moved[t + frames] = (t + frames, value + change, mode, left, right, True)
            else:
                still[t] = (t, value, mode, left, right, False)
        still.update(moved)
        return [still[t] for t in sorted(still)]

    def _path(self, row, keys):
        path = QPainterPath()
        x, y = self._x, lambda value: self._y(row, value)
        path.moveTo(x(keys[0][0]), y(keys[0][1]))
        for (t0, v0, mode, _, right, _), (t1, v1, _, left, _, _) in zip(keys, keys[1:]):
            if mode == k.CONSTANT:
                path.lineTo(x(t1), y(v0))
                path.lineTo(x(t1), y(v1))
            elif mode == k.LINEAR:
                path.lineTo(x(t1), y(v1))
            else:
                # Krita shortens handles that reach past the other key.
                length = t1 - t0
                a = right if right.x() >= 0 else QPointF()
                b = left if left.x() <= 0 else QPointF()
                if a.x() > length:
                    a = a * (length / a.x())
                if b.x() < -length:
                    b = b * (length / -b.x())
                path.cubicTo(x(t0 + a.x()), y(v0 + a.y()), x(t1 + b.x()), y(v1 + b.y()),
                             x(t1), y(v1))
        return path
