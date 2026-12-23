"""Onion skins for Transform Masks and motion trails, drawn over the canvas."""
import json

from krita import Krita

from . import mask as masks
from . import pixels
from .qt import *
from .shift_trace import ShiftTrace
from .trail_edit import TrailEditor

ANNOTATION = "animator_tools_trail_points"
TRAIL_COLORS = ("#ffb300", "#26c6da", "#ec407a", "#9ccc65", "#ab47bc", "#ff7043")
BEFORE, AFTER = QColor("#ff5252"), QColor("#40c4ff")


class Overlay(QWidget):
    """A transparent widget on top of the canvas. It never changes the document."""

    picked = pyqtSignal()

    def __init__(self, canvas_widget, view, ui, settings, undo):
        super().__init__(canvas_widget)
        self.canvas_widget, self.view = canvas_widget, view
        self.ui, self.settings = ui, settings
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.picking = False
        self._pass_mouse(True)
        self.mask = self.motion = None
        self.motions = {}
        self.motion_changed = True
        self.contents = {}
        self.points = {}
        self.state = None
        self.message = ""
        self._ghosts = None
        document = view.document()
        try:
            self.points = json.loads(bytes(document.annotation(ANNOTATION)).decode())
        except ValueError:
            pass
        canvas_widget.installEventFilter(self)
        self.reload_timer = QTimer(self, singleShot=True, interval=250)
        self.reload_timer.timeout.connect(self.reload_pixels)
        self.model = ui.model
        for signal in (self.model.dataChanged, self.model.rowsInserted,
                       self.model.rowsRemoved):
            signal.connect(self._curves_changed)
        self.trail_editor = TrailEditor(self, undo)
        self.shift_trace = ShiftTrace(self)
        self.resize(canvas_widget.size())
        self.hide()

    def close_overlay(self):
        try:
            self.canvas_widget.removeEventFilter(self)
            for signal in (self.model.dataChanged, self.model.rowsInserted,
                           self.model.rowsRemoved):
                signal.disconnect(self._curves_changed)
            self.hide()
            self.trail_editor.close()
            self.shift_trace.close()
            self.setParent(None)
            self.deleteLater()
        except (RuntimeError, TypeError):
            pass

    def _pass_mouse(self, on):
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, on)

    def eventFilter(self, _, event):
        kind = event.type()
        if kind == QEvent.Type.Resize:
            self.resize(event.size())
        elif kind in (QEvent.Type.MouseButtonRelease, QEvent.Type.TabletRelease):
            # The end of a stroke may have changed the layer's pixels.
            self.reload_timer.start()
        elif kind in (QEvent.Type.Wheel, QEvent.Type.MouseMove,
                      QEvent.Type.TabletMove):
            QTimer.singleShot(0, self.refresh)
        return False

    # ---- state --------------------------------------------------------------

    def active(self):
        return self._needs_mask() or self.settings["shift_trace"]

    def _needs_mask(self):
        return self.settings["ghosts"] or self.settings["trail"] or self.picking

    def reload_pixels(self):
        self.contents.clear()
        self.state = None
        self.refresh()

    def _curves_changed(self, *_):
        self.motion_changed = True
        self.state = None

    def settings_changed(self):
        self.state = None
        self.refresh()

    def _matrix(self):
        """Image pixels to widget pixels."""
        to_flake, _ = self.view.flakeToImageTransform().inverted()
        return to_flake * self.view.flakeToCanvasTransform()

    def refresh(self):
        """Repaint if anything that is shown has changed. Cheap when nothing did."""
        try:
            document = self.view.document()
            if not self.active() or document is None or self.ui.is_playing():
                self.hide()
                self.trail_editor.input.hide()
                self.shift_trace.input.hide()
                self.state = None
                return
            node = document.activeNode()
            mask = masks.find_mask(node)
            m = self._matrix()
            state = (mask.uniqueId().toString() if mask else "",
                     node.uniqueId().toString() if node else "",
                     document.currentTime(), document.fullClipRangeStartTime(),
                     document.fullClipRangeEndTime(), self.size().width(),
                     self.size().height(), m.m11(), m.m12(), m.m21(), m.m22(),
                     m.m31(), m.m32(), self.trail_editor.state(mask),
                     self.shift_trace.state())
            if state == self.state and self.isVisible():
                return
            self.state = state
            self._update(document, node, mask)
            self.message = self.trail_editor.place() or self.message
            self.shift_trace.update(document, node)
            self.show()
            self.raise_()
            self.update()
        except RuntimeError:
            self.hide()  # The view was closed.

    def _update(self, document, node, mask):
        self.document, self.mask, self.motion = document, mask, None
        self._ghosts = None
        self.message = ""
        if not self._needs_mask():
            return
        if mask is None:
            self.message = "Select a layer with a Transform Mask"
            return
        key = mask.uniqueId().toString()
        # Krita lists only the curves of the selected node. So the motion is read
        # while the mask is selected and remembered while its layer is.
        if node.uniqueId() == mask.uniqueId():
            start = document.fullClipRangeStartTime()
            end = max(document.fullClipRangeEndTime(), document.currentTime(), start)
            known = self.motions.get(key)
            if (self.motion_changed or known is None
                    or (known.start, known.end) != (start, end)):
                self.motions[key] = masks.MaskMotion(mask, self.ui, start, end)
                self.motion_changed = False
        self.motion = self.motions.get(key)
        self.outer = masks.outer_transform(mask)
        if self.motion is None:
            self.message = "Select the Transform Mask once to load its motion"
        elif not self.motion.supported:
            self.message = "Only the Free transform mode of a Transform Mask is supported"
            self.motion = None

    # ---- trail points -------------------------------------------------------

    def start_picking(self):
        self.picking = True
        self._pass_mouse(False)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.settings_changed()

    def stop_picking(self):
        self.picking = False
        self._pass_mouse(True)
        self.unsetCursor()
        self.settings_changed()
        self.picked.emit()

    def mousePressEvent(self, event):
        if self.picking and event.button() == Qt.MouseButton.LeftButton and self.motion:
            to_image, ok = (self._local_to_image(self.document.currentTime())
                            * self._matrix()).inverted()
            if ok:
                p = to_image.map(event_pos(event))
                self.points.setdefault(self.mask.uniqueId().toString(), []).append(
                    [p.x(), p.y()])
                self._save_points()
        event.accept()
        self.stop_picking()

    def clear_points(self):
        if self.mask is not None:
            self.points.pop(self.mask.uniqueId().toString(), None)
            self._save_points()
            self.settings_changed()

    def _save_points(self):
        self.document.setAnnotation(ANNOTATION, "Animator Tools motion trail points",
                                    QByteArray(json.dumps(self.points).encode()))

    # ---- painting -----------------------------------------------------------

    def _local_to_image(self, time):
        return self.motion.matrix(time) * self.outer

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        try:
            self.shift_trace.paint(painter)
            if self.motion is not None:
                self.outer = masks.outer_transform(self.mask)
                if self.settings["ghosts"]:
                    if self._ghosts is None:
                        self._ghosts = self._render_ghosts()
                    painter.drawImage(0, 0, self._ghosts)
                if self.settings["trail"] or self.picking:
                    self._paint_trail(painter)
                    self.trail_editor.paint(painter)
            text = self.message or self.shift_trace.message
            if self.picking and self.motion is not None:
                text = "Click the point to follow"
            if text:
                self._paint_message(painter, text)
        finally:
            painter.end()

    def _paint_message(self, painter, text):
        self.paint_label(painter, text, QPoint(12, 12))

    def paint_label(self, painter, text, corner):
        rect = painter.fontMetrics().boundingRect(text).adjusted(-10, -6, 10, 6)
        rect.moveTopLeft(corner)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 170))
        painter.drawRoundedRect(rect, 5, 5)
        painter.setPen(QColor("white"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def ghost_times(self):
        """[(frame, distance 1..n)] of the ghosts, farthest first."""
        now, s = self.document.currentTime(), self.settings
        start, end = self.motion.start, self.motion.end
        if s["ghost_keys"]:
            keys = sorted(self.motion.keys)
            before = [t for t in keys if t < now][::-1]
            after = [t for t in keys if t > now]
        else:
            step = max(1, s["ghost_step"])
            before = list(range(now - step, start - 1, -step))
            after = list(range(now + step, end + 1, step))
        result = [(t, i + 1) for i, t in enumerate(before[:s["ghost_before"]])]
        result += [(t, i + 1) for i, t in enumerate(after[:s["ghost_after"]])]
        return sorted(result, key=lambda item: -item[1])

    def _content(self, time, tint):
        layer = self.mask.parentNode()
        key = pixels.active_key(layer, time)
        ident = (layer.uniqueId().toString(), key)
        if (ident, None) not in self.contents:
            if len(self.contents) > 60:
                self.contents.clear()
            self.contents[ident, None] = pixels.read_layer(self.document, layer, key)
        content = self.contents[ident, None]
        if tint is None or content is None:
            return content
        name = tint.name()
        if (ident, name) not in self.contents:
            self.contents[ident, name] = content.tinted(tint, 0.8)
        return self.contents[ident, name]

    def _render_ghosts(self):
        ratio = self.devicePixelRatioF()
        image = QImage(int(self.width() * ratio), int(self.height() * ratio),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(0)
        now, view = self.document.currentTime(), self._matrix()
        inner = masks.inner_transform(self.mask)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        strength = self.settings["ghost_opacity"] / 100
        for time, distance in self.ghost_times():
            content = self._content(time, BEFORE if time < now else AFTER)
            if content is None:
                continue
            count = self.settings["ghost_before" if time < now else "ghost_after"]
            painter.setOpacity(strength * (1 - (distance - 1) / (count + 1)))
            painter.setTransform(inner * self._local_to_image(time) * view)
            content.draw(painter)
        # Leave the current drawing uncovered, so that the ghosts look behind it.
        content = self._content(now, None)
        if content is not None:
            painter.setOpacity(1)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_DestinationOut)
            painter.setTransform(inner * self._local_to_image(now) * view)
            content.draw(painter)
        painter.end()
        return image

    def trail_points(self):
        """[(color, point)] in untransformed layer coordinates, pivot first."""
        points = [self.motion.pivot]
        points += [QPointF(*p)
                   for p in self.points.get(self.mask.uniqueId().toString(), [])]
        return [(QColor(TRAIL_COLORS[i % len(TRAIL_COLORS)]), p)
                for i, p in enumerate(points)]

    def trail_paths(self):
        """[(color, point, [(frame, position on the canvas widget)])]"""
        now, reach = self.document.currentTime(), self.settings["trail_range"]
        first, last = self.motion.start, self.motion.end
        if reach:
            first, last = max(first, now - reach), min(last, now + reach)
        view = self._matrix()
        frames = [(t, self._local_to_image(t) * view) for t in range(first, last + 1)]
        return [(color, point, [(t, m.map(point)) for t, m in frames])
                for color, point in self.trail_points()]

    def _paint_trail(self, painter):
        now = self.document.currentTime()
        for color, _, path in self.trail_paths():
            line = QPolygonF([p for _, p in path])
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 0, 0, 120), 3.5))
            painter.drawPolyline(line)
            painter.setPen(QPen(color, 1.8))
            painter.drawPolyline(line)
            for t, p in path:
                is_key = t in self.motion.keys
                painter.setPen(QPen(QColor(0, 0, 0, 160), 1))
                painter.setBrush(QColor("white") if is_key else color)
                size = 4.0 if is_key else 2.0
                painter.drawEllipse(p, size, size)
            for t, p in path:
                if t == now:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(QColor("white"), 2))
                    painter.drawEllipse(p, 7, 7)
                    painter.setPen(QPen(color, 1.5))
                    painter.drawEllipse(p, 8.5, 8.5)
