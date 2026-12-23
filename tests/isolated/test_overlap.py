"""Overlap, on masks, drawings, groups and locked layers."""
from animator_tools import kritaui as k
from animator_tools import overlap
from animator_tools.qt import *
from harness import write


def run(t):
    a, b, c, still = yield from t.new_document(("a", "b", "c", "still"))
    document, ui = t.document, t.ui
    settings = t.docker.settings
    masks = []
    for node in (a, b, c):
        mask = yield from t.add_mask(node, "a long mask name " + node.name())
        row = t.row("transform_pos_x")

        def edit():
            for time in (10, 20):
                ui.set(row, time, k.SCALAR_VALUE, time * 3.0)
                ui.set(row, time, k.INTERPOLATION, k.BEZIER)
                ui.set(row, time, k.RIGHT_TANGENT, QPointF(2.0, 9.0))
        write(t, edit)
        masks.append(mask)

    # Layer c also has two drawings.
    yield from t.activate(c)
    ui.timeline.selectionModel().clearSelection()
    c.enableAnimation()
    document.setCurrentTime(8)
    t.wait(300)
    k.trigger("add_blank_frame")
    k.settle(document)
    t.wait(300)
    red = c.pixelDataAtTime(20, 20, 1, 1, 0)
    t.check("drawings are set up", (bytes(red), bytes(c.pixelDataAtTime(20, 20, 1, 1, 8))),
            (bytes((0, 0, 255, 255)), bytes(4)))

    def state():
        result = {}
        for mask in masks:
            yield from t.activate(mask)
            result[mask.name()] = t.curves()
        # Krita reads the pixels only of frames that have a key.
        result["c"] = {time: bytes(c.pixelDataAtTime(20, 20, 1, 1, time))
                       for time in range(30) if c.hasKeyframeAtTime(time)}
        result["pinned"] = [n.isPinnedToTimeline() for n in (a, b, c, still, *masks)]
        return result

    def moved(curves, offset):
        return {name: [(key[0] + offset,) + key[1:] for key in keys]
                for name, keys in curves.items()}

    def go(nodes, step, from_bottom=False):
        messages = []
        overlap.overlap(ui, t.undo, document, nodes, step, from_bottom, messages.append)
        yield 700
        document.waitForDone()
        return messages[0] if messages else None

    start = yield from state()
    layers = [a, b, c]
    result = yield from go([a], 2)
    t.check("one layer", result, "Select two or more layers in the Layers docker first")
    result = yield from go([], 2)
    t.check("no layers", result, "Select two or more layers in the Layers docker first")
    result = yield from go([a, still], 2)
    t.check("still layer", result, "Two or more of the selected layers need animation")
    result = yield from go(layers, 0)
    t.check("zero", result, "Set how many frames to move first")
    result = yield from go(layers, -2)
    t.check("before frame 0", result, '"a long mask name b" has a key on frame 0, so it cannot start 2 frames earlier')
    b.setLocked(True)
    masks[1].setLocked(True)
    result = yield from go(layers, 2)
    t.check("locked", result, '"a long mask name b" is locked or hidden')
    b.setLocked(False)
    masks[1].setLocked(False)
    end = yield from state()
    t.check("refusals change nothing", end, start)

    # From the top: c stays, b moves 2, a moves 4. The still layer does not count.
    result = yield from go([a, still, b, c], 2)
    t.check("top down", result, None)
    end = yield from state()
    for name, offset in (("a long mask name a", 4), ("a long mask name b", 2), ("a long mask name c", 0)):
        t.check("top down: " + name, end[name], moved(start[name], offset))
    t.check("top down: drawings", end["c"], start["c"])
    t.check("top down: timeline pins", end["pinned"], start["pinned"])
    t.press("edit_undo")
    now = yield from state()
    t.check("undo", now, start)
    t.press("edit_redo")
    now = yield from state()
    t.check("redo", now, end)
    result = yield from go([a, b, c], -2)
    t.check("back again", result, None)
    now = yield from state()
    t.check("a negative step reverses it", now, start)

    # From the bottom: c is last, and its drawings move with its mask.
    result = yield from go(layers, 3, True)
    t.check("bottom up", result, None)
    end = yield from state()
    t.check("bottom up: curves", end["a long mask name c"], moved(start["a long mask name c"], 6))
    t.check("bottom up: drawings", end["c"], {0: start["c"][0], 6: start["c"][0], 14: start["c"][8]})
    t.press("edit_undo")
    now = yield from state()
    t.check("undo with drawings", now, start)

    # Selected in the Layers docker, run from the button. Frames past the known ones.
    tree = next(v for v in ui.main_window.findChildren(QTreeView)
                if v.metaObject().className() == "NodeView")

    def indexes(parent):
        for row in range(tree.model().rowCount(parent)):
            index = tree.model().index(row, 0, parent)
            yield index
            yield from indexes(index)
    picked = [i for i in indexes(QModelIndex()) if i.data() in ("a", "b")]
    tree.setCurrentIndex(picked[0])
    yield 300
    for index in picked:
        tree.selectionModel().select(index, QItemSelectionModel.SelectionFlag.Select
                                     | QItemSelectionModel.SelectionFlag.Rows)
    yield 300
    names = sorted(n.name() for n in t.window.activeView().selectedNodes())
    t.check("two layers are selected", names, ["a", "b"])
    settings.update(overlap_step=50, overlap_from_bottom=True)
    t.docker.run("overlap")
    yield 700
    t.check("button: message", t.docker.status.text(), "")
    end = yield from state()
    t.check("button", (end["a long mask name a"], end["a long mask name b"]),
            (start["a long mask name a"], moved(start["a long mask name b"], 50)))
    clip_end = document.fullClipRangeEndTime()
    t.check("button: the clip is long enough", clip_end >= 70)
    for _ in range(2):
        t.press("edit_undo")
        now = yield from state()
        t.check("button: undo", (now, document.fullClipRangeEndTime()), (start, 60))
        t.press("edit_redo")
        now = yield from state()
        t.check("button: redo", (now, document.fullClipRangeEndTime()), (end, clip_end))
    t.press("edit_undo")

    # Nested groups: the outer one leads, and each brings only what is not selected.
    outer, inner = document.createGroupLayer("outer"), document.createGroupLayer("inner")
    document.rootNode().addChildNode(outer, None)
    yield 200
    outer.addChildNode(inner, None)
    yield 200
    outer.addChildNode(a.duplicate(), None)
    inner.addChildNode(b.duplicate(), None)
    yield 300
    first, second = outer.childNodes()[-1].childNodes()[0], inner.childNodes()[0].childNodes()[0]
    result = yield from go([inner, outer], 5)
    t.check("groups", result, None)
    yield from t.activate(first)
    t.check("groups: outer", t.curves(), start["a long mask name a"])
    yield from t.activate(second)
    t.check("groups: inner", t.curves(), moved(start["a long mask name b"], 5))
