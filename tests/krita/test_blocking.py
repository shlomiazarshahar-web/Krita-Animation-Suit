"""The switch between Blocking and Spline, on four layers. The last one is locked. Krita 6 only:
on 5.2.2 a new layer selection shows too late for one script."""
from animator_tools import blocking as BL
undo_, redo_ = A.action("edit_undo"), A.action("edit_redo")

def go(t):
    d.setCurrentTime(t); d.waitForDone(); wait(200)
def select(node):
    d.setActiveNode(node); d.waitForDone(); wait(200)
def press(action):
    action.trigger(); d.waitForDone(); wait(700)
def rows():
    return {ui.get(r, 0, K.CHANNEL_ID)[10:]: r for r in ui.rows()}
def text(v):
    # Saving a file rounds the handles.
    return "%.4f %.4f" % (v.x() + 0.0, v.y() + 0.0) if isinstance(v, QPointF) else str(v)
def snap():
    result = {}
    for node in masks_:
        select(node)
        result[node.name()] = {(name, t): [text(ui.get(r, t, x)) for x in (K.SCALAR_VALUE, K.INTERPOLATION, K.TANGENTS_MODE, K.LEFT_TANGENT, K.RIGHT_TANGENT)]
                               for name, r in rows().items() for t in ui.key_times(r)}
    return result
def all_hold(state):
    return all(v[1] == "0" for name, keys in state.items() if name != "m3" for v in keys.values())

# Pure logic
H_, L_, B_ = K.CONSTANT, K.LINEAR, K.BEZIER
ck("added key takes the style before it", BL.restored_styles({0: B_, 10: L_, 20: H_}, {0: H_, 5: H_, 10: H_, 15: H_, 20: H_}) == {0: B_, 5: B_, 10: L_, 15: L_, 20: H_})
ck("first key added before the others", BL.restored_styles({5: L_}, {0: H_, 5: H_}) == {0: L_, 5: L_})
ck("not blocked after undo", not BL.is_blocked({"a": {"x": {0: B_}}}, {"a": {"x": {0: B_}}}) and not BL.is_blocked({}, {}))

at.run("blocking"); ck("no curves", "no curves" in at.status.text(), at.status.text())
masks_ = []
for i in range(4):
    p = d.createNode("n%d" % i, "paintlayer"); root.addChildNode(p, None); p.setPixelData(bytes([0, 0, 255, 255]) * 2400, 20 + 150 * i, 200, 60, 40)
    q = d.createTransformMask("m%d" % i); p.addChildNode(q, None); masks_.append(q)
d.refreshProjection(); d.waitForDone(); wait(300)
for node, style in zip(masks_, ("auto", "linear", "overshoot", "hold")):
    select(node); go(0); at.run("key"); d.waitForDone(); wait(200); R = rows()
    for t, v in ((0, 0), (8, 50), (16, 20), (24, 90)):
        for channel in ("pos_x", "rotation_z"): ui.set(R[channel], t, K.SCALAR_VALUE, float(v))
    ui.curves.selectionModel().clearSelection()
    for t in (4, 12, 20): go(t); at.run("ease_" + style)
s0 = snap(); masks_[3].setLocked(True); select(masks_[1])
tree = ui.tree.model(); tree.setData(next(ui.tree_channels()), False, K.TREE_CURVE_VISIBLE); shown = [ui.is_visible(r) for r in ui.rows()]
h0 = ui.history.currentIndex().row()
at.run("blocking"); d.waitForDone(); wait(300); print(at.status.text())
ck("selection and hidden curves are back", d.activeNode().name() == "m1" and [ui.is_visible(r) for r in ui.rows()] == shown)
s1 = snap(); ck("every curve holds", all_hold(s1)); ck("values unchanged", all(s1[a][b][0] == s0[a][b][0] for a in s0 for b in s0[a]))
ck("locked layer unchanged", s1["m3"] == s0["m3"])
press(undo_); ck("one undo", snap() == s0 and ui.history.currentIndex().row() == h0)
press(redo_); ck("one redo", snap() == s1)

# Work in blocking
select(masks_[0]); go(12); at.run("key"); d.waitForDone(); wait(300)
ck("Set Key holds", all(ui.get(r, 12, K.INTERPOLATION) == K.CONSTANT for r in ui.rows()), [ui.get(r, 12, K.INTERPOLATION) for r in ui.rows()])
select(masks_[1]); go(4); at.breakdown_slider.setValue(50); at.run("breakdown"); d.waitForDone(); wait(200)
ck("Breakdown holds", ui.get(rows()["pos_x"], 4, K.INTERPOLATION) == K.CONSTANT and ui.get(rows()["pos_x"], 4, K.SCALAR_VALUE) == 25)

# The way back works after the file was closed
name = os.environ["HOME"] + "/blocking.kra"; d.setBatchmode(True); d.saveAs(name); d.waitForDone(); d.setModified(False); d.close(); wait(800)
d = A.openDocument(name); A.activeWindow().addView(d); wait(1200); masks_ = [d.nodeByName("m%d" % i) for i in range(4)]
at.run("blocking"); d.waitForDone(); wait(400); print(at.status.text()); s2 = snap()
ck("curves are as they were", all(s2[a][b] == s0[a][b] for a in s0 for b in s0[a]), [(a, b, s0[a][b], s2[a].get(b)) for a in s0 for b in s0[a] if s2[a].get(b) != s0[a][b]][:3])
ck("the added key is smooth", s2["m0"][("pos_x", 12)][1] == "2" and s2["m1"][("pos_x", 4)][1] == "1", s2["m0"][("pos_x", 12)])
press(undo_); ck("undo of Spline", all_hold(snap())); at.run("blocking"); d.waitForDone(); wait(300); ck("Spline again after undo", snap() == s2)
at.run("blocking"); wait(300); at.run("blocking"); wait(300); ck("round trip", snap() == s2)
print("fails", fails)
