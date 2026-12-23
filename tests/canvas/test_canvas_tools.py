"""Shortcuts, the pen, speed and the panel, for the tools that are dragged on the canvas."""
from helpers import *
from animator_tools.canvas_input import CanvasInput

panel = docker()
panel.run("shift_reset")
check("Open a document" in panel.status.text(), "no document: " + panel.status.text())
document = new_document(1920, 1080)
layer = document.createNode("drawings", "paintlayer")
document.rootNode().addChildNode(layer, None)
document.waitForDone()
# STEP
document.setActiveNode(layer)
# STEP
for time in (0, 5, 10):
    document.setCurrentTime(time)
    document.waitForDone()
    wait(200)
    k.trigger("add_blank_frame")
    document.waitForDone()
    wait(200)
    paint(layer, (200 + 60 * time, 200, 900, 700))
document.setCurrentTime(5)
document.waitForDone()
wait(400)
window = app.activeWindow().qwindow()
window.activateWindow()
# Two owners of one key block each other. Not all of Krita's keys are in its .action files.
used = [keys.toString() for action in app.actions() for keys in action.shortcuts()]
print("Shift keys in use:", sorted(key for key in used if len(key) == 7 and key.startswith("Shift+")))
for keys in ("Shift+Q", "Shift+A", "Shift+E"):
    check(used.count(keys) == 1, keys + " has one owner")
canvas = panel._canvas_widget()
canvas.setFocus()
wait(300)


def press(keys):
    run("xdotool key " + keys)
    wait(500)


press("shift+q")
check(panel.settings["shift_trace"] and panel.checks["shift_trace"].isChecked(), "Shift+Q shows")
press("shift+a")
check(panel.settings["shift_move"], "Shift+A moves")
press("shift+a")
check(not panel.settings["shift_move"] and panel.settings["shift_trace"], "Shift+A again draws")
press("shift+q")
check(not panel.settings["shift_trace"], "Shift+Q hides")
press("shift+e")
check(panel.settings["trail_edit"] and panel.settings["trail"], "Shift+E edits the trail")
press("shift+t")
check(not panel.settings["trail_edit"], "Shift+T hides the trail and ends the edit")

# Speed, on a full HD canvas with large drawings.
panel.checks["shift_trace"].setChecked(True)
overlay = panel.overlay
tool = overlay.shift_trace
wait(500)


def cost(work, times=5):
    start = clock.time()
    for _ in range(times):
        work()
    return (clock.time() - start) * 1000 / times


def new_frame():
    tool.contents.clear()
    overlay.settings_changed()
    tool._render(tool._to_canvas())


def after_stroke():
    overlay.settings_changed()
    tool._render(tool._to_canvas())


check(len(tool.neighbors) == 2, "both neighbors are shown")
print("speed: new frame %d ms, after a stroke %d ms, one step of a drag %d ms, idle %.2f ms" % (
    cost(new_frame), cost(after_stroke), cost(lambda: tool._render(tool._to_canvas())),
    cost(overlay.refresh, 100)))
check(cost(lambda: tool._render(tool._to_canvas())) < 60, "dragging is fluent")

# The panel.
bar = panel.widget()
panel.setFloating(True)
panel.resize(330, 960)
panel.show()
panel.raise_()
wait(600)
panel.grab().save(os.path.join(OUT, "panel.png"))
panel.setFloating(False)

# The pen: events of a pen must not reach Krita's canvas while a tool uses it.
calls = []


class Handler:
    def press(self, pos, modifiers):
        calls.append(("press", pos.x()))
        return True

    def drag(self, pos, modifiers):
        calls.append(("drag", pos.x()))

    def release(self, was_moved):
        calls.append(("release", was_moved))

    def hover(self, pos):
        pass


pen = CanvasInput(canvas, Handler())
pen.cover()


def tablet(kind, x, button=Qt.MouseButton.LeftButton):
    p = QPointF(x, 50)
    none = Qt.KeyboardModifier.NoModifier
    held = Qt.MouseButton.NoButton if kind == QEvent.Type.TabletRelease else button
    if hasattr(QEvent, "Type") and "PyQt6" in QEvent.__module__:
        device = QPointingDevice.primaryPointingDevice()
        event = QTabletEvent(kind, device, p, p, 0.5, 0, 0, 0.0, 0.0, 0.0, none, button, held)
    else:
        event = QTabletEvent(kind, p, p, QTabletEvent.TabletDevice.Stylus,
                             QTabletEvent.PointerType.Pen, 0.5, 0, 0, 0.0, 0.0, 0,
                             none, 1, button, held)
    QApplication.sendEvent(pen, event)
    return event.isAccepted()


kinds = QEvent.Type
taken = [tablet(kinds.TabletPress, 50), tablet(kinds.TabletMove, 80), tablet(kinds.TabletRelease, 80)]
check(calls == [("press", 50.0), ("drag", 80.0), ("release", True)] and all(taken),
      "the pen drags, and Krita does not paint: %s %s" % (calls, taken))
