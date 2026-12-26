"""Access to the parts of Krita's animation dockers that its Python API leaves out.

The dockers are ordinary Qt widgets, and their models answer to numeric roles.
The numbers below come from KisTimeBasedItemModel.h, KisAnimCurvesModel.h,
KisAnimTimelineFramesModel.h and KisAnimCurvesChannelsModel.h of Krita 5.3.5.
"""
from contextlib import contextmanager

from krita import Krita

from .qt import *

USER = 256
FRAME_EXISTS = USER + 105
KEY_EXISTS = USER + 106
FRAME_EDITABLE = USER + 108
FRAME_HAS_CONTENT = USER + 110
ACTIVE_LAYER = USER + 112
FRAME_COLOR = USER + 116

SCALAR_VALUE = USER + 213
INTERPOLATION = USER + 214
TANGENTS_MODE = USER + 215
LEFT_TANGENT = USER + 216
RIGHT_TANGENT = USER + 217
CURVE_COLOR = USER + 218
CURVE_VISIBLE = USER + 219
NEXT_KEY = USER + 221
CHANNEL_ID = USER + 222

TREE_CURVE_COLOR = USER + 1
TREE_CURVE_VISIBLE = USER + 2

# Sizes in pixels at zoom 1, from KisAnimTimelineTimeHeader.cpp and
# KisAnimCurvesValuesHeader.h, and the limits of a value's height. Krita has only the
# lower one. Far above the upper one, its numbers and grid get too coarse to use.
FRAME_WIDTH = 18
VALUE_HEIGHT = 32
MIN_VALUE_HEIGHT, MAX_VALUE_HEIGHT = 0.001 * VALUE_HEIGHT, 1000 * VALUE_HEIGHT

CONSTANT, LINEAR, BEZIER = 0, 1, 2
SHARP, SMOOTH = 0, 1

SELECT = QItemSelectionModel.SelectionFlag.Select
CLEAR_AND_SELECT = QItemSelectionModel.SelectionFlag.ClearAndSelect
NO_UPDATE = QItemSelectionModel.SelectionFlag.NoUpdate


def trigger(name):
    """Run a Krita action, also when Krita has not refreshed its enabled state yet."""
    action = Krita.instance().action(name)
    if action is None:
        return False
    was_enabled = action.isEnabled()
    if not was_enabled:
        action.setEnabled(True)
    action.trigger()
    return True


def settle(document):
    """Let queued image work finish, so that the models show the result."""
    document.waitForDone()
    QCoreApplication.sendPostedEvents()


def later(owner, milliseconds, call):
    """QTimer.singleShot, but without the call if the Qt object `owner` is deleted first.

    When a window closes, Krita deletes its widgets before the calls that still wait.
    """
    timer = QTimer(owner, singleShot=True, interval=milliseconds)
    timer.timeout.connect(call)
    timer.timeout.connect(timer.deleteLater)
    timer.start()


def _child(parent, class_name):
    for widget in parent.findChildren(QAbstractItemView):
        if widget.metaObject().className() == class_name:
            return widget
    return None


class AnimationUi:
    """The timeline, curves and undo history widgets of one Krita window."""

    def __init__(self, main_window):
        self.main_window = main_window
        curves = main_window.findChild(QDockWidget, "AnimationCurvesDocker")
        timeline = main_window.findChild(QDockWidget, "TimelineDocker")
        if curves is None or timeline is None:
            raise RuntimeError("Krita's animation dockers were not found")
        self.curves_docker = curves
        self.curves = _child(curves, "KisAnimCurvesView")
        self.time_header = _child(curves, "KisAnimTimelineTimeHeader")
        self.values_header = _child(curves, "KisAnimCurvesValuesHeader")
        self.timeline = _child(timeline, "KisAnimTimelineFramesView")
        self.tree = None
        for view in curves.findChildren(QTreeView):
            if view.model().metaObject().className() == "KisAnimCurvesChannelsModel":
                self.tree = view
        if None in (self.curves, self.time_header, self.values_header,
                    self.timeline, self.tree):
            raise RuntimeError("Krita's animation dockers have changed")
        self.model = self.curves.model()
        self.added_keys = False  # Read by UndoGroups.
        self.frame_box = None
        for box in curves.findChildren(QSpinBox):
            if box.prefix().startswith("#"):
                self.frame_box = box
        # The clip's first and last frame.
        self.clip_boxes = [box for box in timeline.findChildren(QSpinBox)
                           if box.maximum() == 10000]
        self.history = None
        docker = main_window.findChild(QDockWidget, "History")
        if docker is not None:
            for view in docker.findChildren(QAbstractItemView):
                if view.metaObject().className() == "KisUndoView":
                    self.history = view

    def is_playing(self):
        # Krita disables the frame register of the curves docker during playback.
        return (self.frame_box is not None and self.curves_docker.isEnabled()
                and not self.frame_box.isEnabled())

    def silence_clip(self, silent):
        """Keep Krita from adding an undo command when the clip's length changes."""
        for box in self.clip_boxes:
            box.blockSignals(silent)

    # ---- curves -------------------------------------------------------------

    def rows(self):
        return range(self.model.rowCount())

    def get(self, row, time, role):
        return self.model.index(row, time).data(role)

    def set(self, row, time, role, value):
        if role == SCALAR_VALUE and not self.get(row, time, KEY_EXISTS):
            self.added_keys = True
        return self.model.setData(self.model.index(row, time), value, role)

    @contextmanager
    def frames_up_to(self, last, view=None):
        """Makes the frames up to `last` exist in the model of the curves or timeline view.

        A model only has the frames up to the last key or the end of the animation, or
        as far as the user scrolled. It ignores all others. Scrolling adds frames, and
        scrolling back removes those that are still empty.
        """
        view = view or self.curves
        model, bar = view.model(), view.horizontalScrollBar()
        value, maximum = bar.value(), bar.maximum()
        try:
            place = 1000
            while model.columnCount() <= last and place < 10 ** 8:
                place *= 2
                bar.setMaximum(max(place, bar.maximum()))
                bar.setValue(place)
                QMetaObject.invokeMethod(view, "slotUpdateInfiniteFramesCount",
                                         Qt.ConnectionType.DirectConnection)
            yield
        finally:
            if bar.value() != value or bar.maximum() != maximum:
                bar.setValue(value)
                bar.setMaximum(maximum)

    def is_visible(self, row):
        return bool(self.get(row, 0, CURVE_VISIBLE))

    def key_times(self, row):
        times = [0] if self.get(row, 0, KEY_EXISTS) else []
        time = self.get(row, 0, NEXT_KEY)
        while time is not None and (not times or time > times[-1]):
            times.append(time)
            time = self.get(row, time, NEXT_KEY)
        return times

    def selected_keys(self):
        """{row: [key times]} for the keys selected in the curves view."""
        result = {}
        for index in self.curves.selectionModel().selectedIndexes():
            if index.data(KEY_EXISTS) and index.data(CURVE_VISIBLE):
                result.setdefault(index.row(), []).append(index.column())
        for times in result.values():
            times.sort()
        return result

    def tree_channels(self):
        model = self.tree.model()
        for i in range(model.rowCount()):
            node = model.index(i, 0)
            for j in range(model.rowCount(node)):
                yield model.index(j, 0, node)

    def tree_selected_colors(self):
        colors = set()
        for index in self.tree.selectionModel().selectedIndexes():
            if index.parent().isValid():
                colors.add(index.data(TREE_CURVE_COLOR).name())
        return colors

    def curve_layers(self):
        """[(name, {channel id: row})] of the layers whose curves are listed."""
        # The list of layers and the curves have only the color in common.
        rows = {self.get(row, 0, CURVE_COLOR).name(): row for row in self.rows()}
        model, result = self.tree.model(), []
        for i in range(model.rowCount()):
            node = model.index(i, 0)
            found = [rows[model.index(j, 0, node).data(TREE_CURVE_COLOR).name()]
                     for j in range(model.rowCount(node))]
            result.append((node.data(), {self.get(row, 0, CHANNEL_ID): row
                                         for row in found}))
        return result

    def edit_curves(self, edit):
        """Run edit(), which changes curves with set(), as one undo command.

        Krita's interpolation actions open an undo command, set the mode of each
        selected key and close it. The model reports each change at once, and what
        is set from inside that report joins the open command. So this sets one key
        to the mode that it already has, and edits meanwhile.
        """
        row, time = next((row, self.key_times(row)[0]) for row in self.rows()
                         if self.key_times(row))
        mode = {CONSTANT: "constant", LINEAR: "linear", BEZIER: "bezier"}[
            self.get(row, time, INTERPOLATION)]
        errors, started = [], []

        def run(*_):
            if not started:
                started.append(True)
                try:
                    edit()
                except Exception as error:
                    errors.append(error)
        selection = self.curves.selectionModel()
        selected = [(i.row(), i.column()) for i in selection.selectedIndexes()]
        selection.select(self.model.index(row, time), CLEAR_AND_SELECT)
        self.model.dataChanged.connect(run)
        try:
            trigger("interpolation_" + mode)
        finally:
            self.model.dataChanged.disconnect(run)
            selection.clearSelection()
            for row, time in selected:
                selection.select(self.model.index(row, time), SELECT)
        if errors:
            raise errors[0]
        if not started:
            edit()

    def show_layer(self, document, node):
        """Select a layer, so that its curves are listed. Returns {channel id: row}."""
        layers = self.curve_layers()
        if (len(layers) != 1 or layers[0][0] != node.name()
                or document.activeNode().uniqueId() != node.uniqueId()):
            document.setActiveNode(node)
            QCoreApplication.sendPostedEvents()
            layers = self.curve_layers()
        if len(layers) != 1 or layers[0][0] != node.name():
            return None
        return layers[0][1]

    @contextmanager
    def keep_layer_selection(self, document):
        """Bring back the selected layers and the hidden curves after show_layer."""
        active = document.activeNode()
        before = self.curve_layers()
        hidden = {(name, channel) for name, rows in before
                  for channel, row in rows.items() if not self.is_visible(row)}
        view = self.main_window.findChild(QTreeView, "listLayers")
        chosen = [QPersistentModelIndex(i)
                  for i in view.selectionModel().selectedRows()] if view else []
        try:
            yield
        finally:
            after = self.curve_layers()
            if active is not None and ([n for n, _ in after] != [n for n, _ in before]
                                       or document.activeNode().uniqueId()
                                       != active.uniqueId()):
                document.setActiveNode(active)
                if len(chosen) > 1:
                    for index in chosen:
                        view.selectionModel().select(
                            QModelIndex(index), SELECT
                            | QItemSelectionModel.SelectionFlag.Rows)
                colors = {self.get(rows[channel], 0, CURVE_COLOR).name()
                          for name, rows in self.curve_layers() for channel in rows
                          if (name, channel) in hidden}
                for index in list(self.tree_channels()):
                    if index.data(TREE_CURVE_COLOR).name() in colors:
                        self.tree.model().setData(index, False, TREE_CURVE_VISIBLE)

    def zoom_time(self, first, last):
        """Show frames first..last in the curves view."""
        header, bar = self.time_header, self.curves.horizontalScrollBar()
        wanted = self.curves.viewport().width() / max(last - first + 3, 4)

        def zoom(delta):
            QMetaObject.invokeMethod(bar, "zoom", Qt.ConnectionType.DirectConnection,
                                     Q_ARG("double", float(delta)))
        # The section size is proportional to the zoom, which Krita does not
        # expose. Measure the ratio with one step, then correct for rounding.
        before = header.defaultSectionSize()
        step = 0.25 if before < wanted else -0.1
        zoom(step)
        per_unit = (header.defaultSectionSize() - before) / step
        if per_unit > 0:
            for _ in range(4):
                error = wanted - header.defaultSectionSize()
                if abs(error) < 1:
                    break
                zoom(error / per_unit)
        bar.setValue(int(max(first - 1, 0) * header.defaultSectionSize()))

    # Krita's scroll bars have the signals zoom and overscroll, which change the view by
    # an amount. The headers then report the new state, so an amount of 0 reads it.

    @staticmethod
    def _change_view(bar, signal, amount, changed):
        """Send a signal of a scroll bar. Returns what the header reports, or None."""
        reports = []
        report = reports.append
        changed.connect(report)
        try:
            QMetaObject.invokeMethod(bar, signal, Qt.ConnectionType.DirectConnection,
                                     Q_ARG("double", float(amount)))
        finally:
            changed.disconnect(report)
        return reports[-1] if reports else None

    def scale_time(self, factor, x):
        """Make frames wider by a factor. The time at x, in pixels, stays in place."""
        header, bar = self.time_header, self.curves.horizontalScrollBar()
        time = (header.offset() + x) / header.defaultSectionSize()
        # Krita reports only a zoom that differs from the width in whole pixels.
        old = (self._change_view(bar, "zoom", 0, header.sigZoomChanged)
               or header.defaultSectionSize() / FRAME_WIDTH)
        self._change_view(bar, "zoom", old * factor - old, header.sigZoomChanged)
        self._show_from(time * header.defaultSectionSize() - x)

    def pan_time(self, pixels):
        self._show_from(self.time_header.offset() + pixels)

    def _show_from(self, offset):
        header, bar = self.time_header, self.curves.horizontalScrollBar()
        offset = max(round(offset), 0)
        bar.setMaximum(max(bar.maximum(), offset))
        bar.setValue(offset)
        if header.offset() != offset:
            # The bar was already there, but the view had been moved without it.
            QMetaObject.invokeMethod(bar, "overscroll", Qt.ConnectionType.DirectConnection,
                                     Q_ARG("double", float(offset - header.offset())))

    def value_view(self):
        """(pixels for a value of 1, value at the bottom) of the curves view."""
        bar, header = self.curves.verticalScrollBar(), self.values_header
        scale = self._change_view(bar, "zoom", 0, header.scaleChanged)
        bottom = self._change_view(bar, "overscroll", 0, header.valueOffsetChanged)
        return scale * VALUE_HEIGHT, bottom

    def _show_values_from(self, bottom):
        """Returns the distance between the lines of Krita's grid, in values."""
        bar, changed = self.curves.verticalScrollBar(), self.values_header.valueOffsetChanged
        # An amount of 1 moves the view by a quarter of that distance.
        before = self._change_view(bar, "overscroll", 0, changed)
        after = self._change_view(bar, "overscroll", 1, changed)
        self._change_view(bar, "overscroll", (after - bottom) / (before - after), changed)
        return (before - after) * 4

    def scale_values(self, factor, y):
        """Make values taller by a factor. The value at y, in pixels, stays in place."""
        bar, height = self.curves.verticalScrollBar(), self.values_header.height()
        unit, bottom = self.value_view()
        value = bottom + (height - y) / unit
        wanted = max(min(unit * factor, MAX_VALUE_HEIGHT), MIN_VALUE_HEIGHT)
        grid = self._show_values_from(bottom)
        self._change_view(bar, "zoom", (wanted - unit) / VALUE_HEIGHT * grid,
                          self.values_header.scaleChanged)
        self._show_values_from(value - (height - y) / wanted)

    def pan_values(self, pixels):
        """Move the curves down by a number of pixels."""
        unit, bottom = self.value_view()
        self._show_values_from(bottom + pixels / unit)


class UndoGroups:
    """Makes undo and redo treat a multi-command edit as one step.

    Python cannot open an undo macro in Krita, so each edit of a curve is an undo
    command of its own. This remembers which commands belong together and, when undo
    or redo stops inside such a group, goes on to its edge.

    A key after the end of the clip makes the clip longer. Krita then adds a command of
    its own, and undoing that one adds yet another, which erases the redo history. So the
    boxes that add it are silent meanwhile, and the end of the clip is restored here.
    """

    def __init__(self, ui, document):
        self.ui, self.document = ui, document
        self.groups = []
        self.skipping = []
        self.busy = False
        # Krita keeps the last 200 commands. When the list is full, a new command does
        # not change the position, because the oldest one is dropped. Positions here
        # include the dropped commands, so that they stay valid.
        self.dropped = self.resets = 0
        self.last = self._row()
        if ui.history is not None:
            ui.history.model().modelReset.connect(self._history_changed)
        app = Krita.instance()
        self.actions = [(app.action("edit_undo"), self._after_undo),
                        (app.action("edit_redo"), self._after_redo)]
        for action, slot in self.actions:
            if action is not None:
                action.triggered.connect(slot)

    def disconnect(self):
        if self.ui.history is not None:
            try:
                self.ui.history.model().modelReset.disconnect(self._history_changed)
            except (TypeError, RuntimeError):
                pass
        for action, slot in self.actions:
            try:
                action.triggered.disconnect(slot)
            except (TypeError, RuntimeError, AttributeError):
                pass

    def _row(self):
        view = self.ui.history
        return view.currentIndex().row() if view is not None else -1

    def _history_changed(self):
        if self.resets == 0:
            later(self.ui.history, 0, self._count_dropped)
        self.resets += 1

    def _count_dropped(self):
        # KisUndoModel resets twice for each command, and once more when the document
        # becomes modified or saved.
        commands, self.resets = self.resets // 2, 0
        row = self._row()
        # A command that is merged into the one before it looks the same as a dropped one,
        # so look only when the list is full. 0 means no limit.
        limit = int(Krita.instance().readSetting("", "undoStackLimit", "200"))
        if commands and row >= self.last and row >= limit > 0:
            self.dropped += max(commands - (row - self.last), 0)
        self.last = row

    def _position(self):
        self._count_dropped()
        return self._row() + self.dropped if self.ui.history is not None else -1

    def _texts(self, start, end):
        model = self.ui.history.model()
        return [model.index(i - self.dropped, 0).data()
                for i in range(start + 1, end + 1)]

    def __enter__(self):
        self.start = self._position()
        self.ui.added_keys = False
        self.clip_end = self.document().fullClipRangeEndTime()
        self.ui.silence_clip(True)
        return self

    def __exit__(self, *_):
        self.ui.silence_clip(False)
        end = self._position()
        if self.start >= 0:
            self.groups = [g for g in self.groups if g[1] <= self.start]
            self.skipping = [g for g in self.skipping if g[1] <= self.start]
            clip_ends = (self.clip_end, self.document().fullClipRangeEndTime())
            group = (self.start, end, self._texts(self.start, end), clip_ends)
            if end > self.start + 1:
                self.groups.append(group)
            if end > self.start and self.ui.added_keys:
                self.skipping.append(group)
        return False

    def _step(self, action_name):
        # Krita ignores undo while the image is still updating.
        before = self._row()
        for _ in range(100):
            settle(self.document())
            Krita.instance().action(action_name).trigger()
            if self._row() != before:
                break
            QThread.msleep(20)

    def _finish(self, action_name, edge):
        if self.busy:
            return
        self.busy = True
        self.ui.silence_clip(True)
        clip_end = self.document().fullClipRangeEndTime()
        try:
            for start, end, texts, clip_ends in self.groups:
                here = self._position()
                if start < here < end and self._texts(start, end) == texts:
                    for _ in range(end - start):
                        if self._position() == (start, end)[edge]:
                            break
                        self._step(action_name)
                    settle(self.document())
                    # Unless the user changed the clip since then.
                    if clip_end == clip_ends[1 - edge]:
                        self.document().setFullClipRangeEndTime(clip_ends[edge])
                    break
        finally:
            self.ui.silence_clip(False)
            self.busy = False

    def _after_undo(self, *_):
        self._finish("edit_undo", 0)

    def _after_redo(self, *_):
        self._finish("edit_redo", 1)
        self._repeat_skipped()

    def _repeat_skipped(self):
        """Bring back keys that Krita's first redo leaves out.

        A key that was added through the curves model is not added again by the
        first redo of its command, only by the ones after it.
        """
        if self.busy:
            return
        here = self._position()
        for group in self.skipping:
            start, end, texts, _ = group
            if here == end and self._texts(start, end) == texts:
                self.busy = True
                self.ui.silence_clip(True)
                clip_end = self.document().fullClipRangeEndTime()
                try:
                    self.skipping.remove(group)
                    for name in ("edit_undo", "edit_redo"):
                        for _ in range(end - start):
                            self._step(name)
                    settle(self.document())
                    self.document().setFullClipRangeEndTime(clip_end)
                finally:
                    self.ui.silence_clip(False)
                    self.busy = False
                break
