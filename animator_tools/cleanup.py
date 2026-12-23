"""Removes dead keys: the ones in the middle of a run of identical keys."""
from . import kritaui as k
from .frames import _active_row
from .qt import QItemSelection, QRect

# Layers whose keys are drawings.
DRAWN = ("paintlayer", "transparencymask", "selectionmask", "filtermask", "filterlayer")


def middles(keys, same):
    """The keys between the first and the last one of each run of three or more."""
    result, run = [], keys[:1]
    for key in keys[1:]:
        if same(run[-1], key):
            run.append(key)
        else:
            result += run[1:-1]
            run = [key]
    return result + run[1:-1]


def _dead_curve_keys(ui):
    """{row: times}. Only the selected keys are looked at, if there are several."""
    chosen = ui.selected_keys()
    if sum(map(len, chosen.values())) < 2:
        chosen = {row: ui.key_times(row) for row in ui.rows() if ui.is_visible(row)}
    dead = {}
    for row, times in chosen.items():
        def value(time):
            return ui.get(row, time, k.SCALAR_VALUE)

        def same(a, b):
            # The curve may leave the value between two equal keys, and come back.
            start = value(a)
            limit = 1e-4 * max(1.0, abs(start))
            return all(abs(value(t) - start) <= limit for t in range(a + 1, b + 1))

        # A key that is not selected splits the run.
        every = ui.key_times(row)
        inside = set(times)
        found = [t for t in middles(every, lambda a, b: a in inside and b in inside
                                    and same(a, b))]
        if found:
            dead[row] = found
    return dead


def _pixels(node, document, time, near):
    """The drawing of a key, on the canvas or, if not near, also around it."""
    area = QRect(0, 0, document.width(), document.height())
    if not near:
        area = area.adjusted(-area.width() // 2, -area.height() // 2,
                             area.width() // 2, area.height() // 2)
        area = area.united(node.bounds())
    return node.pixelDataAtTime(area.x(), area.y(), area.width(), area.height(), time)


def _dead_drawings(ui, document, node):
    """(timeline row, columns). Only a selected range is looked at, if there is one."""
    model = ui.timeline.model()
    row = _active_row(model)
    if row < 0 or node.type() not in DRAWN or not model.index(row, 0).data(
            k.FRAME_EDITABLE):
        return row, []
    last = max(document.fullClipRangeEndTime(), document.animationLength(),
               model.columnCount() - 1)
    chosen = {i.column() for i in ui.timeline.selectionModel().selectedIndexes()
              if i.row() == row}
    columns = sorted(chosen) if len(chosen) > 1 else range(last + 1)
    keys = [c for c in columns if model.index(row, c).data(k.FRAME_EXISTS)]
    if len(keys) < 3:
        return row, []
    held = {}

    def pixels(time):
        # Neighbours are compared, so two drawings in memory are enough.
        if time not in held:
            while len(held) > 1:
                del held[next(iter(held))]
            held[time] = _pixels(node, document, time, True)
        return held[time]

    def same(a, b):
        return pixels(a) == pixels(b) and (
            _pixels(node, document, a, False) == _pixels(node, document, b, False))

    return row, middles(keys, same)


def _pick(view, cells):
    selection = QItemSelection()
    for row, column in cells:
        index = view.model().index(row, column)
        selection.select(index, index)
    view.selectionModel().select(selection, k.CLEAR_AND_SELECT)


def remove_dead_keys(ui, undo, document, node):
    """Clean the current layer: its drawings, and its curves. Returns a message."""
    if node.locked():
        return "The layer is locked"
    document.waitForDone()
    row, drawings = _dead_drawings(ui, document, node)
    curves = _dead_curve_keys(ui)
    count = len(drawings) + sum(map(len, curves.values()))
    if not count:
        return "No dead keys found"
    with undo:
        if curves:
            _pick(ui.curves, [(r, t) for r, times in curves.items() for t in times])
            k.trigger("remove_scalar_keyframe")
            k.settle(document)
        if drawings:
            _pick(ui.timeline, [(row, c) for c in drawings])
            k.trigger("remove_frames")
            k.settle(document)
    return "Removed 1 dead key" if count == 1 else "Removed %d dead keys" % count
