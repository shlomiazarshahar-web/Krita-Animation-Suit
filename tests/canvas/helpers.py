"""Shared by the test scripts, which run inside Krita. See run.sh."""
import os
import time as clock

from krita import InfoObject, Krita

from animator_tools import kritaui as k
from animator_tools.qt import *

OUT = os.environ["KAS_OUT"]
app = Krita.instance()
failures = 0


def check(ok, text):
    global failures
    failures += not ok
    print("ok" if ok else "not ok", "-", text, flush=True)
    return ok


def close(a, b, tolerance=0.01):
    return abs(a - b) <= tolerance


def wait(milliseconds=200):
    """Let Krita work, as it does between the user's actions."""
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    (getattr(loop, "exec", None) or loop.exec_)()


def docker():
    for widget in app.activeWindow().dockers():
        if type(widget).__name__ == "AnimatorToolsDocker":
            return widget
    raise RuntimeError("The Animator Tools docker is missing")


def new_document(width=800, height=600, last_frame=24):
    document = app.createDocument(width, height, "test", "RGBA", "U8", "", 72.0)
    app.activeWindow().addView(document)
    app.setActiveDocument(document)
    document.setFullClipRangeEndTime(last_frame)
    document.setCurrentTime(0)
    wait(600)
    return document


def paint(layer, rect, color=(0, 0, 255, 255)):
    """Fill a rectangle (x, y, width, height). The color is blue, green, red, alpha."""
    x, y, w, h = rect
    layer.setPixelData(QByteArray(bytes(color) * (w * h)), x, y, w, h)


def add_mask(document, layer, name="mask"):
    mask = document.createTransformMask(name)
    layer.addChildNode(mask, None)
    document.waitForDone()
    wait(200)
    document.setActiveNode(mask)
    document.refreshProjection()
    document.waitForDone()
    wait(400)
    return mask


def rows(ui):
    return {ui.get(row, 0, k.CHANNEL_ID): row for row in ui.rows()}


def curve_state(ui):
    """Everything the curves hold, to compare before and after."""
    return {ui.get(row, 0, k.CHANNEL_ID): [
        (t, ui.get(row, t, k.SCALAR_VALUE), ui.get(row, t, k.INTERPOLATION),
         ui.get(row, t, k.TANGENTS_MODE), _pair(ui.get(row, t, k.LEFT_TANGENT)),
         _pair(ui.get(row, t, k.RIGHT_TANGENT))) for t in ui.key_times(row)]
        for row in ui.rows()}


def _pair(point):
    return None if point is None else (round(point.x(), 6), round(point.y(), 6))


def screenshot(name):
    app.activeWindow().qwindow().grab().save(os.path.join(OUT, name + ".png"))


def mouse(widget, kind, pos, button=Qt.MouseButton.LeftButton, buttons=None,
          modifiers=Qt.KeyboardModifier.NoModifier):
    """Send a mouse event as Qt does: to whichever widget is under the pointer."""
    kinds = {"press": QEvent.Type.MouseButtonPress, "move": QEvent.Type.MouseMove,
             "release": QEvent.Type.MouseButtonRelease}
    if buttons is None:
        buttons = Qt.MouseButton.NoButton if kind == "release" else button
    if kind == "move":
        button = Qt.MouseButton.NoButton
    event = QMouseEvent(kinds[kind], QPointF(pos),
                        QPointF(widget.mapToGlobal(QPointF(pos).toPoint())),
                        button, buttons, modifiers)
    QApplication.sendEvent(widget, event)


def undo(document):
    app.action("edit_undo").trigger()
    wait(300)
    document.waitForDone()


def redo(document):
    app.action("edit_redo").trigger()
    wait(300)
    document.waitForDone()


def real_drag(widget, start, end, keys=(), button=1, steps=6):
    """Drag with the display's own mouse, so that the event takes its usual way."""
    def point(p):
        q = widget.mapToGlobal(QPointF(p).toPoint())
        return "%d %d" % (q.x(), q.y())
    start, end = QPointF(start), QPointF(end)
    down = "".join("xdotool keydown %s; " % key for key in keys)
    up = "".join("xdotool keyup %s; " % key for key in keys)
    path = "".join("xdotool mousemove %s; sleep 0.04; " % point(
        start + (end - start) * (i / steps)) for i in range(1, steps + 1))
    if start == end:
        path = ""
    run("xdotool mousemove %s; sleep 0.15; %s xdotool mousedown %d; sleep 0.08; %s"
        " xdotool mouseup %d; %s" % (point(start), down, button, path, button, up))
    wait(500)


def run(command):
    process = QProcess()
    process.start("sh", ["-c", command])
    while process.state() != QProcess.ProcessState.NotRunning:
        wait(20)


FREE = """<!DOCTYPE transform_params><transform_params><main id="tooltransformparams"/>
<data mode="%(mode)d"><free_transform>
<transformedCenter type="pointf" x="%(x)f" y="%(y)f"/>
<originalCenter type="pointf" x="%(cx)f" y="%(cy)f"/>
<rotationCenterOffset type="pointf" x="0" y="0"/>
<transformAroundRotationCenter type="value" value="0"/>
<aX type="value" value="0"/><aY type="value" value="0"/>
<aZ type="value" value="%(angle)f"/>
<cameraPos type="vector3d" x="0" y="0" z="1024"/>
<scaleX type="value" value="%(scale)f"/><scaleY type="value" value="%(scale)f"/>
<shearX type="value" value="0"/><shearY type="value" value="0"/>
<boundsRotation type="value" value="0"/>
<keepAspectRatio type="value" value="0"/>
<flattenedPerspectiveTransform m11="1" m12="0" m13="0" m21="0" m22="1" m23="0" m31="0"
 m32="0" m33="1" type="transform"/>
<filterId type="value" value="Bicubic"/>
</free_transform></data></transform_params>"""


def make_free(document, mask, center, angle=0.0, scale=1.0):
    """Put a Transform Mask in Free mode around a point. Key it in the next step."""
    if not mask.fromXML(FREE % {"mode": 0, "x": center[0], "y": center[1],
                                "cx": center[0], "cy": center[1],
                                "angle": angle, "scale": scale}):
        raise RuntimeError("Krita refused the mask's parameters")
    document.waitForDone()


def set_curve(ui, channel, keys):
    """keys: {frame: value} or {frame: (value, interpolation, left, right)}."""
    row = rows(ui)["transform_" + channel]
    for time, key in sorted(keys.items()):
        value, *shape = key if isinstance(key, tuple) else (key,)
        ui.set(row, time, k.SCALAR_VALUE, float(value))
        if shape:
            ui.set(row, time, k.INTERPOLATION, shape[0])
            ui.set(row, time, k.LEFT_TANGENT, QPointF(*shape[1]))
            ui.set(row, time, k.RIGHT_TANGENT, QPointF(*shape[2]))
    wait(200)


def same_curves(ui, expected, text):
    """Check the curves against an earlier curve_state, and print what differs."""
    now = curve_state(ui)
    if not check(now == expected, text):
        for name in sorted(set(now) | set(expected)):
            if now.get(name) != expected.get(name):
                print("   expected", name, expected.get(name), "\n   found   ", now.get(name))
        view = ui.history
        print("   history", view.currentIndex().row(),
              [view.model().index(i, 0).data() for i in range(view.model().rowCount())])
