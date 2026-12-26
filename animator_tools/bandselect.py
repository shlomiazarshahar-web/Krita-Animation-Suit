"""Click and drag on an empty spot of Krita's own curves view selects the keys inside."""
from . import kritaui as k
from .qt import *

HANDLE = 16  # Krita grabs a tangent handle from this distance.


class BandSelect(QObject):
    """Krita ignores such a drag. The normalized view has a band of its own."""

    def __init__(self, ui, normalized, parent=None):
        super().__init__(parent)
        self.ui, self.normalized = ui, normalized
        self.viewport = ui.curves.viewport()
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, self.viewport)
        self.start = None
        self.kept = QItemSelection()
        self.space = False
        ui.curves.installEventFilter(self)
        self.viewport.installEventFilter(self)

    def eventFilter(self, target, event):
        kind = event.type()
        if kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            # With Space held, a drag moves the view.
            if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
                self.space = kind == QEvent.Type.KeyPress
            return False
        if kind == QEvent.Type.FocusOut:
            self.space = False
            return False
        if target != self.viewport or self.normalized.enabled:
            return False
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            self._cancel()
            if event.button() == Qt.MouseButton.LeftButton and not self.space:
                self._press(event)
            return False
        if self.start is None:
            return False
        if kind == QEvent.Type.MouseMove:
            pos = event_pos(event).toPoint()
            if self.band.isVisible() or ((pos - self.start).manhattanLength()
                                         >= QApplication.startDragDistance()):
                self.band.setGeometry(QRect(self.start, pos).normalized())
                self.band.show()
            # With Shift there may be a selection, which Krita would drag along.
            return True
        if (kind == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton):
            if self.band.isVisible():
                # Krita clears the selection on this release, so select after it.
                area = self.band.geometry()
                k.later(self.viewport, 0, lambda: self._select(area))
            self._cancel()
        return False

    def _cancel(self):
        self.start = None
        self.band.hide()

    def _press(self, event):
        pos = event_pos(event)
        index = self.ui.curves.indexAt(pos.toPoint())
        if index.isValid():
            # Krita drags the whole selection only by its current key.
            selection = self.ui.curves.selectionModel()
            if selection.isSelected(index):
                selection.setCurrentIndex(index, k.NO_UPDATE)
            return
        if self._on_handle(pos):
            return
        self.start = pos.toPoint()
        shift = event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        self.kept = QItemSelection(
            self.ui.curves.selectionModel().selection()) if shift else QItemSelection()

    def _center(self, row, time):
        rect = self.ui.curves.visualRect(self.ui.model.index(row, time))
        return QPointF(rect.x() + rect.width() / 2, rect.y() + rect.height() / 2)

    def _pixels_per_unit(self):
        """Height of a value of 1 on screen, or None if all keys have the same value."""
        low = high = None
        for row in self.ui.rows():
            for time in self.ui.key_times(row):
                point = (self.ui.get(row, time, k.SCALAR_VALUE), self._center(row, time).y())
                low = point if low is None else min(low, point)
                high = point if high is None else max(high, point)
        if low is None or high[0] - low[0] < 1e-6:
            return None
        return (low[1] - high[1]) / (high[0] - low[0])

    def _on_handle(self, pos):
        """Whether Krita takes this press as a grab of a selected key's handle."""
        selected = self.ui.selected_keys()
        if not selected:
            return False
        ui, scale = self.ui, self._pixels_per_unit()
        width = ui.time_header.defaultSectionSize()
        for row, times in selected.items():
            keys = ui.key_times(row)
            for time in times:
                place = keys.index(time)
                handles = []
                if place and ui.get(row, keys[place - 1], k.INTERPOLATION) == k.BEZIER:
                    handles.append(ui.get(row, time, k.LEFT_TANGENT))
                if ui.get(row, time, k.INTERPOLATION) == k.BEZIER:
                    handles.append(ui.get(row, time, k.RIGHT_TANGENT))
                for tangent in handles:
                    if tangent is None:
                        continue
                    away = self._center(row, time) - pos
                    x = abs(away.x() + tangent.x() * width)
                    # Without a known scale, leave the whole column to Krita.
                    y = 0 if scale is None else abs(away.y() - tangent.y() * scale)
                    if x + y < HANDLE + 1:
                        return True
        return False

    def _select(self, area):
        selection = QItemSelection(self.kept)
        last = None
        for row in self.ui.rows():
            if not self.ui.is_visible(row):
                continue
            for time in self.ui.key_times(row):
                if area.contains(self._center(row, time).toPoint()):
                    last = self.ui.model.index(row, time)
                    selection.select(last, last)
        model = self.ui.curves.selectionModel()
        if last is not None:
            model.setCurrentIndex(last, k.NO_UPDATE)
        model.select(selection, k.CLEAR_AND_SELECT)
        self.viewport.update()
