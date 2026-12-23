"""Shift & Trace: the neighbors move, the drawings do not change."""
from helpers import *
from animator_tools.shift_trace import HANDLE_GAP

document = new_document()
layer = document.createNode("drawings", "paintlayer")
document.rootNode().addChildNode(layer, None)
document.waitForDone()
# STEP
document.setActiveNode(layer)
# STEP
panel = docker()


def pixels_at(time):
    return bytes(layer.pixelDataAtTime(0, 0, 800, 600, time))


# Nothing drawn yet.
panel.checks["shift_trace"].setChecked(True)
wait(300)
check("no drawings" in panel.overlay.message + panel.overlay.shift_trace.message,
      "a layer without frames: " + panel.overlay.shift_trace.message)
check("not shifted" in (panel.reset_shift() or ""), "nothing to reset")
for time in (0, 5, 8, 10):
    document.setCurrentTime(time)
    document.waitForDone()
    wait(200)
    k.trigger("add_blank_frame")
    document.waitForDone()
    wait(200)
    if time == 0:
        paint(layer, (100, 100, 100, 80))
    elif time == 10:
        paint(layer, (500, 300, 100, 80))
document.refreshProjection()
document.waitForDone()
# STEP
document.setCurrentTime(5)
document.waitForDone()
wait(600)
overlay, tool = panel.overlay, panel.overlay.shift_trace
canvas = overlay.canvas_widget
check([key for key, _ in tool.neighbors] == [0, 10],
      "finds the drawings and skips the blank one: %s" % tool.neighbors + tool.message)
check(not tool.input.isVisible(), "the canvas is free for drawing")
before = {time: pixels_at(time) for time in (0, 5, 10)}
check(before[0] != before[5], "the frames hold different drawings")
history = panel.ui.history.model().rowCount()


def to_canvas(x, y):
    return tool._to_canvas().map(QPointF(x, y))


def center(index):
    return tool.shift(index).map(tool._rect(index).center())


def near(a, b, tolerance=4):  # The mouse moves by whole pixels of the screen.
    return (a - b).manhattanLength() < tolerance


def ghost(x, y):
    """The color on the canvas widget at a point of the image."""
    p = to_canvas(x, y)
    return tool.image.pixelColor((p * tool.image.devicePixelRatio()).toPoint())


wait(200)
check(ghost(150, 140).alpha() > 60 and ghost(150, 140).red() > ghost(150, 140).blue(),
      "the previous drawing is red")
check(ghost(550, 340).alpha() > 60, "the next drawing is shown")
check(ghost(350, 240).alpha() == 0, "nothing is drawn between them")
screenshot("shift_before")

# Move both onto the middle, with the mouse.
panel.checks["shift_move"].setChecked(True)
wait(300)
check(tool.input.isVisible(), "Move takes the pointer")
real_drag(canvas, to_canvas(130, 120), to_canvas(330, 220))
check(near(center(0), QPointF(350, 240)), "the previous drawing moved: %s" % center(0))
real_drag(canvas, to_canvas(550, 340), to_canvas(350, 240))
check(tool.selected == 1 and near(center(1), QPointF(350, 240)),
      "the next drawing moved: %s" % center(1))
check(near(center(0), QPointF(350, 240)), "and the previous one stayed")

# Rotate with the handle: a quarter turn from the top to the right.
view = tool._to_canvas()
handle, middle = tool._handle(1, view), to_canvas(350, 240)
length = QLineF(middle, handle).length()
real_drag(canvas, handle, middle + QPointF(length, 0), steps=10)
check(near(tool.shift(1).map(QPointF(550, 300)) - center(1), QPointF(40, 0), 3)
      and near(center(1), QPointF(350, 240)), "the handle rotates around the center")
screenshot("shift_moved")
turned = QTransform(tool.shift(1))
real_drag(canvas, to_canvas(350, 240), to_canvas(350, 240))
check(tool.selected == 0 and tool.shift(1) == turned, "a click switches to the other drawing")
real_drag(canvas, to_canvas(330, 240), to_canvas(330, 200), keys=("ctrl",))
check(near(center(0), QPointF(350, 240)) and tool.shift(0).m12() != 0, "Ctrl rotates")
check(all(pixels_at(t) == p for t, p in before.items()), "no drawing changed")
check(panel.ui.history.model().rowCount() == history, "nothing was added to the undo history")

# Draw between them, with a real brush.
panel.checks["shift_move"].setChecked(False)
wait(300)
check(not tool.input.isVisible(), "the canvas is free again")
app.action("KritaShape/KisToolBrush").trigger()
wait(300)
real_drag(canvas, to_canvas(300, 240), to_canvas(400, 240), steps=12)
document.waitForDone()
wait(600)
check(pixels_at(5) != before[5], "a stroke lands on the current drawing")
check(pixels_at(0) == before[0] and pixels_at(10) == before[10], "and on no other")
cut = ghost(350, 240).alpha()
check(cut < 60, "the new line is not covered (%d)" % cut)
screenshot("shift_drawn")
undo(document)
wait(300)
check(pixels_at(5) == before[5], "undo removes the stroke")
check(ghost(350, 240).alpha() > 60, "and the pictures behind it are whole again")

# Another frame has shifts of its own.
shift = QTransform(tool.shift(0))
document.setCurrentTime(0)
document.waitForDone()
wait(500)
check([key for key, _ in tool.neighbors] == [10] and tool.shift(0).isIdentity(),
      "the first drawing has one neighbor, not shifted")
document.setCurrentTime(6)
document.waitForDone()
wait(500)
check(tool.shift(0) == shift, "back in the gap, the shift is still there")
check(panel.reset_shift() is None and tool.shift(0).isIdentity()
      and tool.shift(1).isIdentity(), "Reset puts both back")
document.setCurrentTime(20)
document.waitForDone()
wait(500)
check([key for key, _ in tool.neighbors] == [0], "after the last drawing: %s" % tool.neighbors)

# A turned canvas.
document.setCurrentTime(5)
view = app.activeWindow().activeView()
view.canvas().setRotation(40)
view.canvas().setZoomLevel(0.8)
panel.checks["shift_move"].setChecked(True)
wait(600)
real_drag(canvas, to_canvas(130, 120), to_canvas(230, 220))
check(near(center(0), QPointF(250, 240), 4), "moves on a turned canvas: %s" % center(0))
screenshot("shift_rotated")
view.canvas().resetRotation()
view.canvas().setZoomLevel(1.0)
panel.checks["shift_trace"].setChecked(False)
wait(300)
check(not panel.settings["shift_move"] and not tool.input.isVisible()
      and not overlay.isVisible(), "hiding it gives the canvas back")

start = clock.time()
for _ in range(100):
    overlay.refresh()
print("idle refresh ms", (clock.time() - start) * 10)
