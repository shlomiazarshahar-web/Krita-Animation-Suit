"""The drawings of a layer: which ones the user means, and moving them in time.

Krita's Python API can neither move nor copy a keyframe, and the timeline's own
commands shift frames one at a time. Its drag and drop does both for any set of keys,
in one undo step, so this drops frames on the timeline without a mouse.
"""
import struct

from . import kritaui as k
from .frames import _active_row as active_row
from .qt import QByteArray, QMimeData, Qt, QUuid

FRAMES_MIME = "application/x-krita-frame"


class DrawnLayer:
    """The keys of one layer in the timeline."""

    def __init__(self, ui, document, row):
        self.model, self.document, self.row = ui.timeline.model(), document, row
        # KisAnimTimelineFramesModel::mimeDataExtended writes, big endian: the length
        # and UUID of the root, the number of frames, the base row and column, and for
        # each frame its relative row and column and the length and UUID of its layer.
        sample = self.model.mimeData([self.model.index(row, 0)])
        data = bytes(sample.data(FRAMES_MIME))
        self.root, self.layer = data[:20], data[40:60]
        self.node = document.nodeByUniqueID(QUuid.fromRfc4122(QByteArray(data[44:60])))

    def get(self, time, role):
        return self.model.index(self.row, time).data(role)

    def set(self, time, role, value):
        self.model.setData(self.model.index(self.row, time), value, role)

    def color(self, time):
        """The index of the color label. The model has no value for "no label"."""
        return self.get(time, k.FRAME_COLOR) or 0

    def keys(self):
        """The times of the drawings. Unlike the model, this has no last column."""
        return [time for time in range(self.document.animationLength() + 1)
                if self.node.hasKeyframeAtTime(time)]

    def other_keys(self):
        """The times that have only keys of a curve, such as opacity."""
        return [time for time in range(self.model.columnCount())
                if self.get(time, k.KEY_EXISTS) and not self.get(time, k.FRAME_EXISTS)]

    def move(self, times, offset):
        self._drop(times, offset, Qt.DropAction.MoveAction)

    def copy(self, times, offset):
        self._drop(times, offset, Qt.DropAction.CopyAction)

    def clone(self, time, target):
        self._drop([time], target - time, Qt.DropAction.LinkAction)

    def touch(self):
        """A step for undo that changes nothing.

        Undo and redo have to start with a step that doesn't put a key after the end of
        the clip. See UndoGroups for the reason.
        """
        last = self.keys()[-1]
        self.clone(last, last)

    def _drop(self, times, offset, action):
        # Krita adds (column of the drop - base column) to every time. With the drop on
        # column 0, a base of -offset reaches also frames that have no column yet.
        data = self.root + struct.pack(">iii", len(times), self.row, -offset)
        for time in times:
            data += struct.pack(">ii", 0, time + offset) + self.layer
        mime = QMimeData()
        mime.setData(FRAMES_MIME, QByteArray(data))
        self.model.dropMimeData(mime, action, -1, -1, self.model.index(self.row, 0))
        k.settle(self.document)


def add_columns(ui, document):
    """Give every frame a column in the timeline. Returns whether that worked.

    After keys have moved, the timeline can have fewer columns than there are frames,
    and frames without one can be neither read nor selected. Its own slot adds columns
    up to the end of the clip, when nothing is selected.
    """
    model, selection = ui.timeline.model(), ui.timeline.selectionModel()
    last = document.animationLength() - 1
    if last >= model.columnCount():
        selected = k.QItemSelection(selection.selection())
        clip_end = document.fullClipRangeEndTime()
        ui.silence_clip(True)
        document.setFullClipRangeEndTime(last + 1)
        selection.clearSelection()
        k.QMetaObject.invokeMethod(model, "slotPlaybackRangeChanged",
                                   Qt.ConnectionType.DirectConnection)
        document.setFullClipRangeEndTime(clip_end)
        ui.silence_clip(False)
        selection.select(selected, k.CLEAR_AND_SELECT)
    return last < model.columnCount()


def selected_drawings(ui, document):
    """What is selected in the timeline, as ([(layer, [key times])], message).

    A selection inside a hold, with no key in it, means the drawing that is held there.
    """
    if not add_columns(ui, document):
        return [], "Scroll the timeline to the last drawing first"
    chosen, locked = [], False
    columns = {}
    for index in ui.timeline.selectionModel().selectedIndexes():
        columns.setdefault(index.row(), set()).add(index.column())
    # Krita keeps a selection of several frames when the user goes on to another frame or
    # layer. The tool then means what is on the canvas, not that old selection.
    row, time = active_row(ui.timeline.model()), document.currentTime()
    if row >= 0 and time not in columns.get(row, ()):
        columns = {row: {time}}
    for row, selected in sorted(columns.items()):
        layer = DrawnLayer(ui, document, row)
        keys = layer.keys()
        times = [time for time in keys if time in selected]
        if not times:
            times = [time for time in keys if time <= min(selected)][-1:]
        if not times:
            continue
        if layer.get(0, k.FRAME_EDITABLE):
            chosen.append((layer, times))
        else:
            locked = True
    if chosen:
        return chosen, None
    if locked:
        return [], "The layer is locked or hidden"
    if columns:
        return [], "There are no drawn frames in the selection"
    return [], "The current layer is not in the timeline"
