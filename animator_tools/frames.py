"""Keyframe operations on the timeline."""
from . import kritaui as k
from .qt import QItemSelection


def _active_row(model):
    for row in range(model.rowCount()):
        if model.headerData(row, k.Qt.Orientation.Vertical, k.ACTIVE_LAYER):
            return row
    return -1


def _runs(columns):
    columns = sorted(set(columns))
    runs = []
    for column in columns:
        if runs and runs[-1][1] == column - 1:
            runs[-1][1] = column
        else:
            runs.append([column, column])
    return runs


def _select(view, row, first, last):
    model = view.model()
    view.selectionModel().select(
        QItemSelection(model.index(row, first), model.index(row, last)),
        k.CLEAR_AND_SELECT)


def set_key(ui, document, node, time):
    """Key the current layer. Returns a message when nothing was done."""
    if node.type() != "paintlayer":
        if node.type() in ("filterlayer", "filllayer", "clonelayer", "filelayer",
                           "grouplayer", "vectorlayer", "transformmask"):
            k.trigger("add_scalar_keyframes")
            return None
        return "This layer type cannot be keyed"
    view, model = ui.timeline, ui.timeline.model()
    row = _active_row(model)
    if row < 0:
        return "The current layer is not in the timeline"
    index = model.index(row, time)
    # On an existing key, Krita's command would erase the drawing.
    if index.data(k.FRAME_EXISTS):
        return "There is already a key on this frame"
    if not index.data(k.FRAME_EDITABLE):
        return "The layer is locked or hidden"
    _select(view, row, time, time)
    k.trigger("add_blank_frame")
    return None


def clear_frames(ui, undo, document):
    """Empty the selected frames without moving any other frame.

    Removing a key alone makes the previous drawing hold through the gap. So this
    puts a blank key at the start of each range and, where a drawing was held past
    the end of the range, a copy of that drawing right after it.
    """
    view, model = ui.timeline, ui.timeline.model()
    ranges = {}
    for index in view.selectionModel().selectedIndexes():
        if index.data(k.FRAME_EDITABLE):
            ranges.setdefault(index.row(), []).append(index.column())
    if not ranges:
        return "Select frames in the timeline first"
    time = document.currentTime()
    last_frame = document.fullClipRangeEndTime()
    drawn = {row for row in ranges
             if any(model.index(row, c).data(k.FRAME_EXISTS)
                    for c in range(0, max(ranges[row]) + 1))}
    with undo:
        for row, columns in ranges.items():
            for first, last in _runs(columns):
                if row in drawn:
                    after = model.index(row, last + 1)
                    if last < last_frame and not after.data(k.FRAME_EXISTS):
                        view.selectionModel().setCurrentIndex(after, k.CLEAR_AND_SELECT)
                        k.settle(document)
                        k.trigger("add_duplicate_frame")
                        k.settle(document)
                _select(view, row, first, last)
                k.trigger("remove_frames")
                k.settle(document)
                if row in drawn:
                    if model.index(row, first).data(k.FRAME_EXISTS):
                        # Frame 0 always keeps a key. Krita leaves it blank.
                        continue
                    _select(view, row, first, first)
                    k.trigger("add_blank_frame")
                    k.settle(document)
        if document.currentTime() != time:
            document.setCurrentTime(time)
            k.settle(document)
    return None
