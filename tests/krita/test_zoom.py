"""Zoom and pan of the curves docker: wheel, keys, buttons and drags."""
d.waitForDone()
for t in (0, 12, 30):
    d.setCurrentTime(t); d.waitForDone(); wait(60)
    A.action("animator_tools_key").trigger(); d.waitForDone(); wait(60)
R = {ui.get(i, 0, K.CHANNEL_ID)[10:]: i for i in ui.rows()}
row, mdl, view = R["pos_x"], ui.model, ui.curves.viewport()
base = ui.get(row, 0, K.SCALAR_VALUE)
for t, v in ((12, 80), (30, 20)):
    ui.set(row, t, K.SCALAR_VALUE, float(base + v))
d.waitForDone(); wait(100)
qw.resizeDocks([ui.curves_docker], [400], Qt.Orientation.Vertical); wait(300)
none, ctrl = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier
shift, alt = Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.AltModifier
nothing, left = Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
right, middle = Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton
norm = at.normalized


def state():
    """(frame width, first pixel, height of 1, value at the bottom)"""
    if norm.enabled:
        return ui.time_header.defaultSectionSize(), ui.time_header.offset(), norm.shown, norm.bottom
    return (ui.time_header.defaultSectionSize(), ui.time_header.offset()) + ui.value_view()


def place(t):
    """Where a key is on screen."""
    if norm.enabled:
        return QPointF(norm._x(t), norm._y(row, ui.get(row, t, K.SCALAR_VALUE)))
    return QPointF(ui.curves.visualRect(mdl.index(row, t)).center())


def wheel(pos, notches, keys=none, widget=None, buttons=nothing):
    widget = widget or view
    delta = QPoint(0, 120 * notches)
    QApplication.sendEvent(widget, QWheelEvent(
        QPointF(pos), QPointF(widget.mapToGlobal(QPointF(pos).toPoint())), QPoint(), delta,
        buttons, keys, Qt.ScrollPhase.NoScrollPhase, False))
    wait(40)


def mouse(kind, pos, button, buttons, keys=none):
    QApplication.sendEvent(view, QMouseEvent(
        kind, QPointF(pos), QPointF(view.mapToGlobal(QPointF(pos).toPoint())),
        button, buttons, keys))


def drag(start, offset, button, keys=none):
    mouse(QEvent.Type.MouseButtonPress, start, button, button, keys)
    for i in range(1, 11):
        mouse(QEvent.Type.MouseMove, start + offset * (i / 10), nothing, button, keys)
    mouse(QEvent.Type.MouseButtonRelease, start + offset, button, nothing, keys)
    wait(60)


def reset():
    ui.curves.selectionModel().clearSelection()
    key(ui.curves, Qt.Key.Key_F)


def close(a, b, e=3.0):
    return abs(a.x() - b.x()) <= e and abs(a.y() - b.y()) <= e


def same(a, b):
    return all(abs(x - y) <= 1e-6 * max(abs(x), 1) for x, y in zip(a, b))


before = {r: [(t, ui.get(r, t, K.SCALAR_VALUE)) for t in ui.key_times(r)] for r in ui.rows()}
undo_at = ui.history.currentIndex().row() if ui.history else None
for mode in ("krita", "normalized"):
    at.checks["normalize"].setChecked(mode == "normalized"); wait(100)
    norm._load()
    taller = (lambda a, b: b[2] < a[2]) if norm.enabled else (lambda a, b: b[2] > a[2])
    say = lambda name: "%s: %s" % (mode, name)
    reset()
    # Leave room for four notches before the widest frame.
    wheel(place(12), -2); s0, p = state(), place(12)
    wheel(p, 1); s1 = state()
    ck(say("wheel zooms both"), s1[0] > s0[0] and taller(s0, s1), (s0, s1))
    ck(say("key under the pointer stays"), close(place(12), p), (p, place(12)))
    for _ in range(3): wheel(p, 1)
    ck(say("still after 4 notches"), close(place(12), p, 5), (p, place(12)))
    for _ in range(4): wheel(p, -1)
    s1 = state()
    ck(say("wheel back"), abs(s1[0] - s0[0]) <= 1 and near(s1[2] / s0[2], 1), (s0, s1))
    reset(); s0 = state()
    wheel(p, 1, ctrl); s1 = state()
    ck(say("ctrl: time only"), s1[0] > s0[0] and same(s0[2:], s1[2:]), (s0, s1))
    s0 = s1; wheel(p, 1, shift); s1 = state()
    ck(say("shift: values only"), s1[:2] == s0[:2] and taller(s0, s1), (s0, s1))
    s0 = s1; wheel(QPointF(50, 5), 1, none, ui.time_header.viewport()); s1 = state()
    ck(say("over frame numbers: time only"), s1[0] > s0[0] and same(s0[2:], s1[2:]), (s0, s1))
    s0 = s1; wheel(QPointF(5, 50), 1, none, ui.values_header.viewport()); s1 = state()
    ck(say("over values: values only"), s1[:2] == s0[:2] and taller(s0, s1), (s0, s1))
    s0 = s1; wheel(p, 1, none, None, left)
    ck(say("no zoom while a button is held"), same(state(), s0))
    reset(); s0 = state()
    key(ui.curves, Qt.Key.Key_Plus, shift); s1 = state()
    ck(say("+ zooms in"), s1[0] > s0[0] and taller(s0, s1), (s0, s1))
    key(ui.curves, Qt.Key.Key_Minus); s2 = state()
    ck(say("- zooms out"), s2[0] < s1[0] and taller(s2, s1), (s1, s2))
    key(ui.curves, Qt.Key.Key_Equal); s1 = state()
    ck(say("= zooms in"), s1[0] > s2[0] and taller(s2, s1))
    s0 = s1; A.action("animator_tools_zoom_in").trigger(); wait(60); s1 = state()
    ck(say("action zooms in"), s1[0] > s0[0] and taller(s0, s1), (s0, s1))
    p = place(12); drag(p, QPointF(37, 23), middle)
    ck(say("middle drag pans"), close(place(12), p + QPointF(37, 23)) or ui.time_header.offset() == 0,
       (p, place(12)))
    p = place(12); drag(p, QPointF(-60, -31), middle)
    ck(say("and back"), close(place(12), p + QPointF(-60, -31)), (p, place(12)))
    reset(); s0, p = state(), place(12); drag(p, QPointF(40, 0), right, alt); s1 = state()
    ck(say("alt+right drag: wider"), s1[0] > s0[0] and near(s0[2], s1[2]), (s0, s1))
    ck(say("around the start"), close(place(12), p, 5), (p, place(12)))
    drag(p, QPointF(8, -50), right, alt | shift); s2 = state()
    ck(say("with shift: one axis"), s2[0] == s1[0] and taller(s1, s2), (s1, s2))
    qw.grab().save(os.path.join(os.environ["HOME"], "zoom_%s.png" % mode))
    # Limits: nothing breaks, and F brings everything back.
    for _ in range(80): at.zoom.zoom(1.5, 1.5)
    ck(say("widest frame"), ui.time_header.defaultSectionSize() == 72, state())
    for _ in range(160): at.zoom.zoom(1 / 1.5, 1 / 1.5)
    ck(say("narrowest frame"), ui.time_header.defaultSectionSize() == 8, state())
    ck(say("numbers are finite"), all(math.isfinite(x) for x in state()), state())
    reset()
    ck(say("F shows all keys"), all(0 <= place(t).x() <= view.width()
                                   and 0 <= place(t).y() <= view.height() for t in (0, 12, 30)),
       [place(t) for t in (0, 12, 30)])
    # Dragging a key while zoomed in moves it by the distance on screen.
    p = place(12); wheel(p, 1); wheel(p, 1); p = place(12)
    drag(p, QPointF(0, -30), left); d.waitForDone(); wait(200); norm._load()
    now = place(12)
    if not norm.enabled:
        ck(say("a dragged key follows the pointer"), close(now, p + QPointF(0, -30)), (p, now))
    else:
        low, size = norm._span(row)
        ck(say("a dragged key moved up"), ui.get(row, 12, K.SCALAR_VALUE) > base + 80)
    idle(); A.action("edit_undo").trigger(); d.waitForDone(); wait(200); norm._load()
    ck(say("undo"), near(ui.get(row, 12, K.SCALAR_VALUE), base + 80), ui.get(row, 12, K.SCALAR_VALUE))
at.checks["normalize"].setChecked(False)
ck("keys did not change", before == {r: [(t, ui.get(r, t, K.SCALAR_VALUE))
                                         for t in ui.key_times(r)] for r in ui.rows()})
colors = [i for i in ui.tree_channels()]
for i in colors: ui.tree.model().setData(i, False, K.TREE_CURVE_VISIBLE)
at.run("zoom_in")
ck("message without curves", "no visible curves" in at.status.text(), at.status.text())
for i in colors: ui.tree.model().setData(i, True, K.TREE_CURVE_VISIBLE)
print("fails", fails)
