"""Zoom and pan of the curves docker with the mouse, as in Maya's Graph Editor."""
from . import kritaui as k
from .qt import *

WHEEL_STEP = 1.2  # For one notch of a mouse wheel.
KEY_STEP = 1.3
DOUBLE = 100  # Pixels of a drag that double the size.


class CurveZoom(QObject):
    """Works in Krita's own curves view and in the normalized one.

    Krita uses the wheel to move the view up and down, so the middle button does that.
    """

    def __init__(self, ui, normalized, parent=None):
        super().__init__(parent)
        self.ui, self.normalized = ui, normalized
        self.view = ui.curves.viewport()
        self.times = ui.time_header.viewport()
        self.values = ui.values_header.viewport()
        self.button = None
        for widget in (self.view, self.times, self.values):
            widget.installEventFilter(self)

    def zoom(self, time_factor, value_factor, place=None):
        """Zoom around a place in the view, or around its center."""
        if place is None:
            place = QPointF(self.view.width() / 2, self.view.height() / 2)
        if time_factor != 1:
            self.ui.scale_time(time_factor, place.x())
        if value_factor != 1:
            if self.normalized.enabled:
                self.normalized.scale_values(value_factor, place.y())
            else:
                self.ui.scale_values(value_factor, place.y())

    def step(self, inward):
        """One step of the buttons and keys."""
        if not any(self.ui.is_visible(row) for row in self.ui.rows()):
            return "There are no visible curves to zoom"
        factor = KEY_STEP if inward else 1 / KEY_STEP
        self.zoom(factor, factor)
        return None

    def eventFilter(self, target, event):
        kind = event.type()
        if kind == QEvent.Type.Wheel:
            self._wheel(target, event)
            return True
        if target != self.view:
            return False
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            if self.button is not None:
                return True
            alt = event.modifiers() & Qt.KeyboardModifier.AltModifier
            others = event.buttons() & ~event.button()
            if not others and (event.button() == Qt.MouseButton.MiddleButton
                               or alt and event.button() == Qt.MouseButton.RightButton):
                self.button = event.button()
                self.start = self.last = event_pos(event)
                self.axis = None
                return True
        elif self.button is not None:
            if kind == QEvent.Type.MouseMove:
                self._drag(event)
                return True
            if kind == QEvent.Type.MouseButtonRelease:
                if event.button() == self.button:
                    self.button = None
                return True
        return False

    def _wheel(self, target, event):
        # While a key is dragged, Krita counts the drag in pixels of the old zoom.
        if event.buttons():
            return
        # Alt turns the wheel sideways in Qt.
        turn = event.angleDelta().y() or event.angleDelta().x()
        factor = WHEEL_STEP ** (turn / 120)
        keys = event.modifiers()
        time_only = target == self.times or keys & Qt.KeyboardModifier.ControlModifier
        values_only = target == self.values or keys & Qt.KeyboardModifier.ShiftModifier
        self.zoom(1 if values_only else factor, 1 if time_only else factor,
                  event.position())

    def _drag(self, event):
        pos = event_pos(event)
        x, y = pos.x() - self.last.x(), pos.y() - self.last.y()
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            # Keep to the direction in which the drag began.
            if self.axis is None:
                whole = pos - self.start
                if whole.manhattanLength() < QApplication.startDragDistance():
                    return
                self.axis = "x" if abs(whole.x()) > abs(whole.y()) else "y"
            x, y = (x, 0) if self.axis == "x" else (0, y)
        else:
            self.axis = None
        self.last = pos
        if self.button == Qt.MouseButton.RightButton:
            self.zoom(2 ** (x / DOUBLE), 2 ** (-y / DOUBLE), self.start)
            return
        self.ui.pan_time(-x)
        if self.normalized.enabled:
            self.normalized.pan_values(y)
        else:
            self.ui.pan_values(y)
