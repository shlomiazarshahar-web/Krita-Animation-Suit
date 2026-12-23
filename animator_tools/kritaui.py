"""Access to the parts of Krita's animation dockers that its Python API leaves out.

The dockers are ordinary Qt widgets, and their models answer to numeric roles.
The numbers below come from KisTimeBasedItemModel.h, KisAnimCurvesModel.h,
KisAnimTimelineFramesModel.h and KisAnimCurvesChannelsModel.h of Krita 5.3.5.
"""
from krita import Krita

from .qt import *

USER = 256
FRAME_EXISTS = USER + 105
KEY_EXISTS = USER + 106
FRAME_EDITABLE = USER + 108
ACTIVE_LAYER = USER + 112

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
        self.added_key = False
        self.frame_box = None
        for box in curves.findChildren(QSpinBox):
            if box.prefix().startswith("#"):
                self.frame_box = box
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

    # ---- curves -------------------------------------------------------------

    def rows(self):
        return range(self.model.rowCount())

    def get(self, row, time, role):
        return self.model.index(row, time).data(role)

    def set(self, row, time, role, value):
        if role == SCALAR_VALUE and not self.get(row, time, KEY_EXISTS):
            self.added_key = True  # For UndoGroups.
        return self.model.setData(self.model.index(row, time), value, role)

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


class UndoGroups:
    """Makes undo and redo treat a multi-command edit as one step.

    Python cannot open an undo macro in Krita, so each edit of a curve is an undo
    command of its own. This remembers which commands belong together and, when undo
    or redo stops inside such a group, goes on to its edge.

    It also works around an error in Krita: the first redo of a key that was added
    through the curves model does nothing, and only the second one adds the key.
    """

    def __init__(self, ui, document):
        self.ui, self.document = ui, document
        self.groups = []
        self.unsafe = []  # Groups that added a key and were not redone yet.
        self.busy = False
        app = Krita.instance()
        self.actions = [(app.action("edit_undo"), self._after_undo),
                        (app.action("edit_redo"), self._after_redo)]
        for action, slot in self.actions:
            if action is not None:
                action.triggered.connect(slot)

    def disconnect(self):
        for action, slot in self.actions:
            try:
                action.triggered.disconnect(slot)
            except (TypeError, RuntimeError, AttributeError):
                pass

    def _position(self):
        view = self.ui.history
        return view.currentIndex().row() if view is not None else -1

    def _texts(self, start, end):
        model = self.ui.history.model()
        return [model.index(i, 0).data() for i in range(start + 1, end + 1)]

    def __enter__(self):
        self.start = self._position()
        self.ui.added_key = False
        return self

    def __exit__(self, *_):
        end = self._position()
        if self.start >= 0:
            self.groups = [g for g in self.groups if g[1] <= self.start]
            self.unsafe = [g for g in self.unsafe if g in self.groups]
            if end > self.start + 1:
                self.groups.append((self.start, end, self._texts(self.start, end)))
                if self.ui.added_key:
                    self.unsafe.append(self.groups[-1])
        return False

    def _finish(self, action_name, edge):
        if self.busy:
            return
        self.busy = True
        try:
            for group in self.groups:
                start, end, texts = group
                here = self._position()
                if start < here < end and self._texts(start, end) == texts:
                    self._go_to(action_name, (start, end)[edge], end - start)
                    if action_name == "edit_redo" and group in self.unsafe:
                        self.unsafe.remove(group)
                        self._go_to("edit_undo", start, end - start)
                        self._go_to("edit_redo", end, end - start)
                    break
        finally:
            self.busy = False

    def _go_to(self, action_name, position, most):
        for _ in range(most):
            if self._position() == position:
                break
            # Krita ignores undo while the image is still updating.
            settle(self.document())
            Krita.instance().action(action_name).trigger()

    def _after_undo(self, *_):
        self._finish("edit_undo", 0)

    def _after_redo(self, *_):
        self._finish("edit_redo", 1)
