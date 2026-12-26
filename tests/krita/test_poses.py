"""Copy, paste and mirror of poses, and the breakdown button and slider."""
from animator_tools import poses

SCALAR, STYLE = K.SCALAR_VALUE, K.INTERPOLATION
undo_, redo_ = A.action("edit_undo"), A.action("edit_redo")

def go(t):
    d.setCurrentTime(t); d.waitForDone(); wait(200)
def select(node):
    d.setActiveNode(node); d.waitForDone(); wait(200)
def press(action):
    action.trigger(); d.waitForDone(); wait(400)
def rows():
    return {ui.get(r, 0, K.CHANNEL_ID)[10:]: r for r in ui.rows()}
def val(channel, t):
    return ui.get(rows()[channel], t, SCALAR)
def snap():
    roles = (SCALAR, STYLE, K.TANGENTS_MODE, K.LEFT_TANGENT, K.RIGHT_TANGENT)
    return {(name, t): [str(ui.get(r, t, x)) for x in roles]
            for name, r in rows().items() for t in ui.key_times(r)}
def steps():
    return ui.history.currentIndex().row()
def says(command, text):
    at.run(command); ck("%s says '%s'" % (command, text), text in at.status.text(), at.status.text())

# A mask that the transform tool has worked on knows the center of its layer.
def center(mask_, x, y):
    data = mask_.toXML()
    for name in ("transformedCenter", "originalCenter"):
        i = data.index("<" + name); j = data.index("/>", i)
        data = data[:i] + '<%s type="pointf" x="%s" y="%s"' % (name, x, y) + data[j:]
    mask_.fromXML(data)

at.pose.parts = []
if QT6: center(m, 140, 120)
says("paste_pose", "Copy a pose first")
says("copy_pose", "has keys first")
says("breakdown", "has keys first")
go(0); at.run("key"); d.waitForDone(); wait(300)
R = rows(); base = val("pos_x", 0)
for t, x, rot, size in ((0, 0, 0, 1), (10, 100, 30, 1.5), (20, 50, -20, 1)):
    for channel, v in (("pos_x", base + x), ("rotation_z", rot), ("scale_x", size), ("shear_x", rot / 100)):
        ui.set(R[channel], t, SCALAR, float(v))
wait(200)

# --- copy and paste
go(10); at.run("copy_pose"); go(30)
s0, h0 = snap(), steps()
at.run("paste_pose"); d.waitForDone(); wait(300); s1 = snap()
ck("paste", near(val("pos_x", 30), base + 100) and near(val("rotation_z", 30), 30) and near(val("scale_x", 30), 1.5))
ck("other keys unchanged", all(s1[key_] == s0[key_] for key_ in s0))
ck("one undo step", steps() == h0 + 1, steps() - h0)
press(undo_); ck("undo paste", snap() == s0)
press(redo_); wait(400); ck("first redo brings the keys", snap() == s1)
press(undo_); ck("undo again", snap() == s0)
press(redo_); wait(200); ck("second redo", snap() == s1); press(undo_)
at.run("mirror_pose"); d.waitForDone(); wait(300)
motion = MK.MaskMotion(m, ui, 0, 40); axis = 2 * motion.origin.x()
flip = lambda p: QPointF(axis - p.x(), p.y())
points = [QPointF(100, 100), QPointF(180, 140), QPointF(131, 107)]
worst = max((flip(motion.matrix(10).map(flip(p))) - motion.matrix(30).map(p)).manhattanLength() for p in points)
ck("mirror is a true reflection", worst < 0.01, worst)
press(undo_)
at.run("mirror_pose"); wait(200); at.run("copy_pose"); at.run("mirror_pose"); wait(200)
ck("mirror twice is the original", near(val("rotation_z", 30), 30) and near(val("pos_x", 30), base + 100))
press(undo_); press(undo_); ck("back at the start", snap() == s0)
go(10); at.run("copy_pose")

# --- breakdown
go(0); says("breakdown", "between two keys")
go(47); says("breakdown", "between two keys")
go(15); h0 = steps(); at.breakdown_slider.setValue(30); at.run("breakdown"); d.waitForDone(); wait(200)
ck("breakdown 30%", near(val("pos_x", 15), base + 85) and near(val("rotation_z", 15), 15) and steps() == h0 + 1, val("pos_x", 15))
at.breakdown_slider.setValue(80); at.run("breakdown"); d.waitForDone(); wait(200)
ck("again, from the same neighbors", near(val("pos_x", 15), base + 60), val("pos_x", 15))
press(undo_); press(undo_); ck("undo breakdown", snap() == s0)
for amount, x in ((-50, 125), (150, 25)):
    at.breakdown_slider.setValue(amount); at.run("breakdown"); d.waitForDone(); wait(200)
    ck("breakdown %d%%" % amount, near(val("pos_x", 15), base + x) and near(val("rotation_z", 15), 30 - amount / 2), val("pos_x", 15))
    press(undo_); ck("undo %d%%" % amount, snap() == s0)
box = at.breakdown_box; qw.activateWindow()
def type_(text, enter):
    box.setFocus(); box.selectAll(); wait(50)
    keys = [(Qt.Key.Key_Minus if c == "-" else Qt.Key(ord(c)), c) for c in text] + ([(Qt.Key.Key_Return, "\r")] if enter else [])
    for key_, c in keys:
        QApplication.sendEvent(box, QKeyEvent(QEvent.Type.KeyPress, key_, Qt.KeyboardModifier.NoModifier, c))
    d.waitForDone(); wait(200)
for text_, x in (("37", 81.5), ("-25", 112.5), ("125", 37.5)):
    h0 = steps(); type_(text_, True)
    ck("typed %s%% keys the frame" % text_, near(val("pos_x", 15), base + x) and steps() == h0 + 1 and at.breakdown_slider.value() == int(text_), (val("pos_x", 15), box.text()))
    ck("focus is back on the canvas", at._canvas_widget().hasFocus() or not qw.isActiveWindow())
    press(undo_); ck("undo typed value", snap() == s0)
h0 = steps(); type_("42", False); ck("typing alone changes no key", steps() == h0 and snap() == s0)
at.run("breakdown"); d.waitForDone(); wait(200); ck("the button takes what is typed", near(val("pos_x", 15), base + 79), val("pos_x", 15)); press(undo_)
box.stepUp(); wait(100); ck("the arrows only set the value", snap() == s0 and at.breakdown_slider.value() == 43)
go(19); at.breakdown_slider.setValue(50); at.run("breakdown"); d.waitForDone(); wait(200)
ck("next to a key", near(val("pos_x", 19), base + 75) and near(val("pos_x", 20), base + 50)); press(undo_)
go(15); slider = at.breakdown_slider; h0 = steps(); slider.setSliderDown(True)
for v in (10, -40, 60, 140):
    slider.setSliderPosition(v); wait(60)
    while at.drag and at.drag.busy: wait(20)
    wait(100)
    ck("box shows %d%%" % v, box.value() == v)
    ck("drag shows %d%%" % v, near(val("pos_x", 15), base + 100 - v / 2), val("pos_x", 15))
slider.setSliderPosition(70); slider.setSliderDown(False); wait(1500)
s1 = snap(); ck("drag ends as one step", near(val("pos_x", 15), base + 65) and steps() == h0 + 1, (val("pos_x", 15), steps() - h0))
press(undo_); ck("undo drag", snap() == s0)
press(redo_); wait(400); ck("redo drag", snap() == s1); press(undo_)

# --- a key inside a smooth curve
ui.curves.selectionModel().clearSelection()
for t in (5, 15): go(t); at.run("ease_auto"); wait(200)
s0 = snap(); at.breakdown_slider.setValue(50); at.run("breakdown"); d.waitForDone(); wait(200)
curve = [val("pos_x", t) for t in range(10, 21)]
ck("smooth key without overshoot", ui.get(R["pos_x"], 15, STYLE) == K.BEZIER and all(a >= b - .01 for a, b in zip(curve, curve[1:])), curve)
press(undo_); ck("undo restores the handles", snap() == s0)

# --- what must not change
m.setLocked(True); says("breakdown", "locked"); says("paste_pose", "locked"); m.setLocked(False); ck("locked mask unchanged", snap() == s0)
tree = ui.tree.model()
for index in list(ui.tree_channels()):
    if index.data(K.TREE_CURVE_COLOR) == ui.get(R["pos_x"], 0, K.CURVE_COLOR): tree.setData(index, False, K.TREE_CURVE_VISIBLE)
at.run("breakdown"); d.waitForDone(); wait(200)
ck("hidden curve unchanged", 15 not in ui.key_times(R["pos_x"]) and 15 in ui.key_times(R["rotation_z"])); press(undo_)
for index in list(ui.tree_channels()): tree.setData(index, True, K.TREE_CURVE_VISIBLE)
if QT6:
    # --- another mask, and several at once. On 5.2 the selection changes too late for one script.
    go(10); at.run("copy_pose")
    n2 = d.createNode("box", "paintlayer"); root.addChildNode(n2, None); n2.setPixelData(bytes([0, 255, 0, 255]) * 2500, 400, 300, 50, 50)
    m2 = d.createTransformMask("tm2"); n2.addChildNode(m2, None); center(m2, 425, 325); d.refreshProjection(); select(m2)
    go(5); h0 = steps(); at.run("paste_pose"); d.waitForDone(); wait(400)
    ck("paste on a mask without keys", len(rows()) == 9 and near(val("pos_x", 5), 525) and near(val("rotation_z", 5), 30), at.status.text())
    press(undo_); wait(300); ck("undo removes all of it", steps() == h0 and not any(ui.key_times(r) for r in ui.rows()))
    go(10); at.run("key"); d.waitForDone(); wait(200)
    K.trigger("select_all_layers"); wait(300); at.run("copy_pose"); ck("two masks copied", len(at.pose.parts) == 2, at.pose.parts)
    go(40); h0 = steps(); at.run("paste_pose"); d.waitForDone(); wait(300); both = dict(ui.curve_layers())
    ck("each mask got its own pose", near(ui.get(both["tm"]["transform_pos_x"], 40, SCALAR), base + 100) and near(ui.get(both["tm2"]["transform_pos_x"], 40, SCALAR), 425) and steps() == h0 + 1, at.status.text())
    m2.setName("tm"); K.trigger("select_all_layers"); wait(200); select(m); K.trigger("select_all_layers"); wait(300)
    says("paste_pose", "Rename one"); m2.setName("tm2"); select(m)

# --- keyboard, also in Hebrew (shift + nun on the B key)
taken = {s.toString(): a.objectName() for a in A.actions() for s in a.shortcuts() if not a.objectName().startswith("animator_tools_")}
ck("no other action has the shortcuts", not {"Shift+P", "Shift+V", "Shift+H", "Shift+B"} & set(taken), taken)
go(15); cw = at._canvas_widget(); qw.activateWindow(); cw.setFocus(); wait(300); before = ui.key_times(R["rotation_z"])
for t in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
    QApplication.sendEvent(cw, QKeyEvent(t, 0x05E0, Qt.KeyboardModifier.ShiftModifier, 0x30 + 8, 0, 0, chr(0x05E0)))
d.waitForDone(); wait(500); ck("Shift+B in a Hebrew layout", 15 in ui.key_times(rows()["rotation_z"]) and 15 not in before, before)
print("fails", fails)
