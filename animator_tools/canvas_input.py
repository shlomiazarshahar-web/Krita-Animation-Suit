"""Takes the mouse and the pen from Krita, on a part of the canvas."""
from .qt import *

CLICK = 3  # Pixels that the pointer may move in a click.


class CanvasInput(QWidget):
    """An invisible widget over the canvas. Its mask is the area that it takes.

    Everything it does not use goes on to Krita: other buttons, the wheel, and the
    pointer when nothing is dragged. The handler has the methods press(pos, modifiers),
    which returns whether a drag starts, drag(pos, modifiers), release(moved) and
    hover(pos), where the position is None after the pointer has left.
    """

    def __init__(self, canvas_widget, handler):
        super().__init__(canvas_widget)
        self.handler = handler
        self.start = None
        self.moved = False
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TabletTracking)
        self.hide()

    def cover(self, region=None):
        """Take the pointer in a region of the canvas, or in all of it."""
        self.resize(self.parentWidget().size())
        if region is None:
            self.clearMask()
        else:
            self.setMask(region)
        self.show()
        self.raise_()

    def cancel(self):
        self.start = None

    def _press(self, event, pos):
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        event.accept()
        self.moved = False
        self.start = pos if self.handler.press(pos, event.modifiers()) else None

    def _move(self, event, pos):
        if self.start is None:
            self.handler.hover(pos)
            event.ignore()
            return
        event.accept()
        if (pos - self.start).manhattanLength() > CLICK:
            self.moved = True
        if self.moved:
            self.handler.drag(pos, event.modifiers())

    def _release(self, event):
        if self.start is None or event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        event.accept()
        self.start = None
        self.handler.release(self.moved)

    def mousePressEvent(self, event):
        self._press(event, event_pos(event))

    def mouseDoubleClickEvent(self, event):
        self._press(event, event_pos(event))

    def mouseMoveEvent(self, event):
        self._move(event, event_pos(event))

    def mouseReleaseEvent(self, event):
        self._release(event)

    def tabletEvent(self, event):
        # An ignored pen event would go on to the canvas, and Krita would paint.
        kind = event.type()
        pos = event.position() if QT6 else event.posF()
        if kind == QEvent.Type.TabletPress:
            self._press(event, pos)
        elif kind == QEvent.Type.TabletMove:
            self._move(event, pos)
        elif kind == QEvent.Type.TabletRelease:
            self._release(event)

    def leaveEvent(self, _):
        if self.start is None:
            self.handler.hover(None)
