"""Frame marks and On 1s / 2s / 3s, inside a real Krita. It makes its own document."""
import os
import subprocess

from krita import Krita

from animator_tools import kritaui as k
from animator_tools.docker import AnimatorToolsDocker
from animator_tools.drawings import DrawnLayer, add_columns
from animator_tools.qt import *

app = Krita.instance()
out = os.environ.get("OUT", "/tmp")
bad = 0


def check(name, got, wanted=True):
    global bad
    if got != wanted:
        bad += 1
    print("ok  " if got == wanted else "FAIL", name, "" if got == wanted else
           "got %r, wanted %r" % (got, wanted))


def wait(ms=150):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    (loop.exec if hasattr(loop, "exec") else loop.exec_)()


window = app.activeWindow()
doc = app.createDocument(300, 200, "test", "RGBA", "U8", "", 72)
window.addView(doc)
wait(1500)
for name in ("TimelineDocker", "AnimationCurvesDocker"):
    window.qwindow().findChild(QDockWidget, name).show()
panel = window.qwindow().findChild(AnimatorToolsDocker)
panel.show()
panel.raise_()
wait(800)
check("the plugin found Krita's dockers", panel.ui is not None)
view, model = panel.ui.timeline, panel.ui.timeline.model()


def row_of(node):
    for row in range(model.rowCount()):
        if model.headerData(row, Qt.Orientation.Vertical, Qt.ItemDataRole.ToolTipRole) == node.name():
            return row


def layer(name, times, blank=()):
    """A layer whose drawing number i is a square with its own shade."""
    node = doc.createNode(name, "paintlayer")
    doc.rootNode().addChildNode(node, None)
    wait(200)  # Krita 5.2 can't select a layer that is only just added.
    node.enableAnimation()
    node.setPinnedToTimeline(True)
    doc.setActiveNode(node)
    for _ in range(30):
        wait(100)
        row = row_of(node)
        if row is not None:
            break
    else:
        print("rows:", [model.headerData(r, Qt.Orientation.Vertical,
                                          Qt.ItemDataRole.ToolTipRole)
                         for r in range(model.rowCount())], doc.activeNode().name())
    for i, time in enumerate(times):
        doc.setCurrentTime(time)
        doc.waitForDone()
        wait(30)
        if not node.hasKeyframeAtTime(time):
            select(row, time, time)
            k.trigger("add_blank_frame")
            k.settle(doc)
        if time not in blank:
            node.setPixelData(bytes([10 + i, 0, 0, 255] * 400), 5, 5, 20, 20)
            doc.waitForDone()
    doc.refreshProjection()
    k.settle(doc)
    return node


def select(row, first, last, more=False):
    """Select as the user does: a click also makes the frame and its layer current."""
    if not more:
        add_columns(panel.ui, doc)
        view.setCurrentIndex(model.index(row, first))
        for name in ("Main", "Other", "Gap", "Long", "Single", "Cloned", "Still", "Faded"):
            found = doc.nodeByName(name)
            if found is not None and row_of(found) == row and doc.activeNode() != found:
                doc.setActiveNode(found)
                wait(100)
        k.settle(doc)
    view.selectionModel().select(
        QItemSelection(model.index(row, first), model.index(row, last)),
        k.SELECT if more else k.CLEAR_AND_SELECT)


def state(node):
    """{time: (color label, shade of the drawing)}, which tells the drawings apart."""
    keys = DrawnLayer(panel.ui, doc, row_of(node)).keys()
    result = {}
    for time in keys:
        shade = bytes(node.pixelDataAtTime(5, 5, 1, 1, time))[0]
        result[time] = (model.index(row_of(node), time).data(k.FRAME_COLOR) or 0, shade)
    return result


def run(name):
    panel.status.setText("")
    panel.run(name)
    k.settle(doc)
    wait(60)
    return panel.status.text()


def history():
    model, here = panel.ui.history.model(), panel.ui.history.currentIndex().row()
    return here, [model.index(i, 0).data() for i in range(model.rowCount())][-8:]


def undo():
    app.action("edit_undo").trigger()
    k.settle(doc)
    wait(150)


def redo():
    app.action("edit_redo").trigger()
    k.settle(doc)
    wait(150)


def cycle(name, command, node, wanted, message="", others=()):
    before, rest = state(node), [state(other) for other in others]
    check(name + ": message", run(command), message)
    check(name, state(node), wanted)
    check(name + ": other layers", [state(other) for other in others], rest)
    after = wanted
    steps = history()
    undo()
    if state(node) != before:
        print("     before undo", steps, "after", history(), panel.undo.groups[-1:])
    check(name + ": undo", state(node), before)
    redo()
    check(name + ": redo", state(node), after)
    return after


doc.setFullClipRangeStartTime(0)
doc.setFullClipRangeEndTime(40)
other = layer("Other", [0, 1, 2, 3])
node = layer("Main", [0, 1, 2, 3, 4, 5])
row = row_of(node)
start = state(node)
check("the test drawings", start, {i: (0, 10 + i) for i in range(6)})

# ---- marks
select(row, 0, 0)
cycle("mark the first frame", "mark_key", node, {**start, 0: (6, 10)}, others=[other])
select(row, 2, 3)
now = cycle("mark two frames", "mark_breakdown", node,
            {**start, 0: (6, 10), 2: (1, 12), 3: (1, 13)}, others=[other])
select(row, 5, 5)
now = cycle("mark the last frame", "mark_key", node, {**now, 5: (6, 15)}, others=[other])
select(row, 4, 4)
now = cycle("mark an inbetween", "mark_inbetween", node, {**now, 4: (2, 14)}, others=[other])

doc.setCurrentTime(0)
wait()
run("mark_next")
check("jump to the next Key", doc.currentTime(), 5)
check("no later Key", run("mark_next"), "No later drawing with this mark")
check("still there", doc.currentTime(), 5)
run("mark_previous")
check("jump back to the first Key", doc.currentTime(), 0)

select(row, 5, 5)
cycle("remove a mark", "mark_none", node, {**now, 5: (0, 15)}, others=[other])
undo()
check("undo removing a mark", state(node), now)

# ---- holds
keys = lambda s, times: dict(zip(times, [s[t] for t in sorted(s)]))
select(row, 0, 5)
two = cycle("on 2s", "hold_2", node, keys(now, [0, 2, 4, 6, 8, 10]), others=[other])
view.grab().save(os.path.join(out, "on2s.png"))
three = cycle("on 3s", "hold_3", node, keys(now, [0, 3, 6, 9, 12, 15]), others=[other])
one = cycle("back on 1s", "hold_1", node, now, others=[other])
select(row, 1, 2)
part = cycle("on 3s, part of the layer", "hold_3", node, keys(now, [0, 1, 4, 7, 8, 9]),
             others=[other])
select(row, 0, 4)
cycle("on 2s, some get longer and some shorter", "hold_2", node,
      keys(now, [0, 2, 4, 6, 7, 8]), others=[other])
undo()
select(row, 6, 6)
cycle("a selection inside a hold", "hold_2", node, keys(now, [0, 1, 4, 6, 7, 8]),
      others=[other])
undo()
select(row, 1, 7)
doc.setCurrentTime(7)  # The drawing with shade 13 is on 7.
wait()
view.selectionModel().select(QItemSelection(model.index(row, 1), model.index(row, 7)),
                             k.CLEAR_AND_SELECT)
run("hold_2")
check("the current drawing is followed", (doc.currentTime(), sorted(state(node))),
      (5, [0, 1, 3, 5, 7, 8]))
undo()

gap = layer("Gap", [0, 2, 8, 10], blank=[2])
select(row_of(gap), 0, 10)
cycle("blank frames keep their length", "hold_3", gap, keys(state(gap), [0, 3, 9, 12]))
select(row_of(gap), 3, 4)
check("only blank", run("hold_2"), "The selected frames are blank")

long = layer("Long", list(range(0, 30)))
select(row_of(long), 0, 29)
end = doc.fullClipRangeEndTime()
cycle("past the end of the clip", "hold_3", long,
      keys(state(long), list(range(0, 90, 3))))
check("the clip is long enough", doc.fullClipRangeEndTime(), 87)
if add_columns(panel.ui, doc):
    select(row_of(long), 80, 87)
    cycle("mark up to the end of the clip", "mark_key", long,
          {time: (6 if time > 80 else 0, shade) for time, (_, shade) in state(long).items()})
    check("marking keeps the clip", doc.fullClipRangeEndTime(), 87)
    undo()
    check("undo of marking keeps the clip", doc.fullClipRangeEndTime(), 87)
else:
    # Krita 5.2 doesn't always show the new frames before the timeline is scrolled.
    check("missing columns", run("mark_key"), "Scroll the timeline to the last drawing first")
undo()
check("undo twice", sorted(state(long)), list(range(30)))
check("the clip has its old length", doc.fullClipRangeEndTime(), end)

doc.setFullClipRangeEndTime(0)
wait()
single = layer("Single", [0])
doc.setFullClipRangeEndTime(0)
wait()
select(row_of(single), 0, 0)
cycle("one drawing in a clip of one frame", "mark_key", single, {0: (6, 10)})
check("the clip still has one frame", doc.fullClipRangeEndTime(), 0)
check("on 2s with one drawing", (run("hold_2"), state(single)), ("", {0: (6, 10)}))
doc.setFullClipRangeEndTime(40)
wait()

# ---- several layers at once
select(row_of(node), 0, 9)
select(row_of(other), 0, 3, more=True)
a, b = state(node), state(other)
run("hold_2")
check("two layers: first", state(node), keys(a, [0, 2, 4, 6, 8, 10]))
check("two layers: second", state(other), keys(b, [0, 2, 4, 6]))
undo()
check("two layers: undo", (state(node), state(other)), (a, b))

# ---- clones
cloned = layer("Cloned", [0, 1, 2])
crow = row_of(cloned)
DrawnLayer(panel.ui, doc, crow).clone(1, 6)
clones = lambda: [t for t in state(cloned)
                  if model.index(crow, t).data(256 + 104)]
base = state(cloned)
select(crow, 1, 1)
cycle("clones share their mark", "mark_key", cloned, {**base, 1: (6, 11), 6: (6, 11)})
doc.setCurrentTime(1)
doc.setActiveNode(cloned)
wait()
cloned.setPixelData(bytes([99, 0, 0, 255] * 400), 5, 5, 20, 20)
doc.waitForDone()
check("clones are still clones", (state(cloned)[1][1], state(cloned)[6][1]), (99, 99))

# ---- refusals
cloned.setLocked(True)
wait()
before = state(cloned)
select(crow, 0, 6)
check("locked, mark", run("mark_key"), "The layer is locked or hidden")
check("locked, hold", run("hold_2"), "The layer is locked or hidden")
check("locked, unchanged", state(cloned), before)
cloned.setLocked(False)
cloned.setVisible(False)
wait()
check("hidden, mark", run("mark_key"), "The layer is locked or hidden")
cloned.setVisible(True)
still = doc.createNode("Still", "paintlayer")
doc.rootNode().addChildNode(still, None)
wait(200)
still.setPinnedToTimeline(True)
doc.setActiveNode(still)
wait()
select(row_of(still), 0, 3)
check("not animated, mark", run("mark_key"), "There are no drawn frames in the selection")
check("not animated, hold", run("hold_2"), "There are no drawn frames in the selection")
check("not animated, jump", run("mark_next"), "No later drawing with this mark")
doc.setActiveNode(node)
wait()
doc.setCurrentTime(1)
wait()
view.selectionModel().clear()
before = state(node)
check("nothing selected means the current frame", (run("mark_key"), state(node)),
      ("", {**before, 1: (6, before[1][1])}))
undo()

# ---- an old selection of several frames
select(row_of(gap), 0, 9)
before = state(gap), state(node)
doc.setActiveNode(node)
wait()
doc.setCurrentTime(1)
wait()
run("mark_key")
check("an old selection on another layer is left alone", (state(gap), state(node)),
      (before[0], {**before[1], 1: (6, before[1][1][1])}))
undo()

# ---- opacity keys
faded = layer("Faded", [0, 4, 8])
doc.setCurrentTime(2)
wait()
k.trigger("add_scalar_keyframes")
k.settle(doc)
wait()
has = bool(model.index(row_of(faded), 2).data(k.KEY_EXISTS))
print("     opacity key made:", has)
before = state(faded)
select(row_of(faded), 0, 8)
check("opacity keys between drawings", run("hold_2"),
      'Layer "Faded" has opacity keys between its drawings. Its timing was not changed'
      if has else "")
check("opacity keys: unchanged", not has or state(faded) == before)

# ---- shortcuts
shortcuts = {name: app.action("animator_tools_" + name).shortcut().toString()
             for name in ("mark_key", "mark_breakdown", "mark_inbetween", "mark_none",
                          "mark_previous", "mark_next")}
check("shortcuts", shortcuts, {"mark_key": "Alt+1", "mark_breakdown": "Alt+2",
                               "mark_inbetween": "Alt+3", "mark_none": "Alt+0",
                               "mark_previous": "Alt+Left", "mark_next": "Alt+Right"})
taken = [a.objectName() for a in app.actions() if a.shortcut().toString() in shortcuts.values()]
check("shortcuts used once", len(taken), 6)

doc.setActiveNode(node)
wait()
doc.setCurrentTime(0)
wait()
canvas = panel._canvas_widget()
window.qwindow().activateWindow()
canvas.setFocus()
wait(300)
before = state(node)
def press(keys):
    subprocess.run(["xdotool", "key", keys])
    wait(500)
press("alt+2")
check("Alt+2 on the canvas", state(node), {**before, 0: (1, before[0][1])})
app.action("edit_undo").trigger()
wait(300)
press("alt+1")
press("alt+Right")
print("     Alt+Right went to", doc.currentTime())
check("Alt+Right on the canvas", doc.currentTime(), max(before))
view.setFocus()
wait(200)
press("alt+Left")
check("Alt+Left in the timeline", doc.currentTime(), 0)

subprocess.run(["setxkbmap", "il"])
canvas.setFocus()
wait(300)
press("alt+3")
check("Alt+3 with a Hebrew layout", state(node), {**before, 0: (2, before[0][1])})
undo()
subprocess.run(["setxkbmap", "us"])

start_time = QElapsedTimer()
start_time.start()
select(row_of(long), 0, 29)
panel.run("hold_2")
print("     ms for on 2s with 30 drawings:", start_time.elapsed())
undo()
start_time.start()
select(row_of(long), 0, 29)
panel.run("mark_key")
print("     ms for marking 30 drawings:", start_time.elapsed())
undo()

# ---- save and open again
window.qwindow().grab().save(os.path.join(out, "window.png"))
path = os.path.join(out, "saved.kra")
doc.setBatchmode(True)
doc.setActiveNode(node)
wait()
want = state(node)
doc.saveAs(path)
doc.waitForDone()
panel.setFloating(True)
panel.resize(330, 760)
wait(300)
panel.grab().save(os.path.join(out, "panel.png"))
panel.setFloating(False)
again = app.openDocument(path)
window.addView(again)
wait(1500)
doc = again
node = again.nodeByName("Main")
again.setActiveNode(node)
wait()
check("marks and timing are saved", state(node), want)
print("bad:", bad)
