"""UndoGroups: one undo step for many changes, also when Krita's undo list is full."""
from animator_tools import kritaui as k
from animator_tools.curves import Key, read_keys, replace_keys
from animator_tools.qt import *
from harness import write


def run(t):
    layer, = yield from t.new_document()
    yield from t.add_mask(layer)
    ui, undo, row = t.ui, t.undo, t.row("transform_pos_x")

    def edit():
        for time in range(1, 30):
            ui.set(row, time, k.SCALAR_VALUE, time * 2.0)
            ui.set(row, time, k.INTERPOLATION, k.BEZIER)
            ui.set(row, time, k.RIGHT_TANGENT, QPointF(1, 2))

    def state():
        return t.curves(), t.document.fullClipRangeEndTime()

    def step(name, change):
        before = state()
        change()
        t.wait()
        after = state()
        t.check(name + ": changed", before != after)
        for turn in range(2):
            t.press("edit_undo")
            t.check("%s: undo %d" % (name, turn), state(), before)
            t.press("edit_redo")
            t.check("%s: redo %d" % (name, turn), state(), after)

    def group(value):
        with undo:
            for i in range(5):
                ui.set(row, 10, k.SCALAR_VALUE, value + i)

    def mixed(value=1.0):
        with undo:
            write(t, lambda: [ui.set(row, time, k.SCALAR_VALUE, value)
                                      for time in (40, 41)])
            t.select([(row, 5), (row, 6)])
            k.trigger("remove_scalar_keyframe")
            k.settle(t.document)

    def far():
        end = t.document.fullClipRangeEndTime() + 50
        replace_keys(ui, undo, t.document, {row: {**read_keys(ui, row), **{
            time: Key(1.0, k.LINEAR, k.SMOOTH, None, None)
            for time in range(end - 40, end + 1, 5)}}})

    rows = ui.history.model().rowCount
    count = rows()
    t.select([(row, 0)])
    write(t, edit)
    t.check("one command: count", rows(), count + 1)
    t.check("one command: selection", ui.selected_keys(), {row: [0]})
    t.press("edit_undo")
    step("one command", lambda: write(t, edit))
    step("group", lambda: group(100.0))
    step("mixed", mixed)

    def broken():
        raise ValueError("expected")
    try:
        write(t, broken)
        t.check("error is passed on", False)
    except ValueError:
        t.check("error is passed on", True)

    step("keys after the end of the animation", far)

    for i in range(198):
        ui.set(row, 7, k.SCALAR_VALUE, float(i))
    t.wait()
    step("group, list becomes full", lambda: group(200.0))
    step("group, list full", lambda: group(300.0))
    step("mixed, list full", lambda: mixed(2.0))
    step("keys after the end of the animation, list full", far)
    before = t.curves()
    group(400.0)
    t.wait()
    for i in range(3):
        ui.set(row, 8, k.SCALAR_VALUE, 50.0 + i)
        t.wait()
    for i in range(4):
        t.press("edit_undo")
    t.check("group below later commands, list full", t.curves(), before)
