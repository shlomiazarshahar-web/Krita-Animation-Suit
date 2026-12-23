"""Dragging points of the motion trail."""
from helpers import *
from animator_tools import trail_edit as te

document = new_document()
layer = document.topLevelNodes()[0]
paint(layer, (100, 100, 80, 60))
mask = add_mask(document, layer)
# STEP
make_free(document, mask, (140, 130), angle=0.3, scale=1.2)
# STEP
k.trigger("add_scalar_keyframes")
# STEP
panel = docker()
ui = panel.ui
B = k.BEZIER
set_curve(ui, "pos_x", {0: (140, B, (0, 0), (4, 60)), 12: (420, B, (-5, -90), (3, 40)),
                        24: (650, B, (-20, -10), (0, 0))})
set_curve(ui, "pos_y", {0: (130, B, (0, 0), (3, 0)), 12: (400, B, (-4, 0), (4, 0)),
                        24: (200, B, (-4, 100), (0, 0))})
R = rows(ui)

# The calculated curve is Krita's.
for name in ("pos_x", "pos_y"):
    row = R["transform_" + name]
    keys = te.read_keys(ui, row)
    worst = max(abs(te.evaluate(keys, t) - ui.get(row, t, k.SCALAR_VALUE))
                for t in range(0, 30))
    check(worst < 1e-6, "%s equals Krita's curve (%g)" % (name, worst))

# The keys in Krita's file format are rounded nowhere: a split curve keeps its shape.
keys = te.read_keys(ui, R["transform_pos_x"])
split = te.insert_key(keys, 5)
worst = max(abs(te.evaluate(split, t) - te.evaluate(keys, t)) for t in range(0, 25))
check(worst < 4, "a new key keeps the shape (%g px of 510)" % worst)
for kind in (k.LINEAR, k.CONSTANT):
    flat = {0: te.Key(0, kind), 10: te.Key(100, kind)}
    more = te.insert_key(flat, 4)
    check([te.evaluate(flat, t) for t in range(12)] == [te.evaluate(more, t) for t in range(12)],
          "a new key keeps a curve of kind %d" % kind)

panel.toggle("trail_edit", True)
panel.checks["trail_edit"].setChecked(True)
wait(500)
overlay = panel.overlay
check(panel.settings["trail"] and overlay is not None, "Edit turns the trail on")
canvas = overlay.canvas_widget
editor = overlay.trail_editor
check(editor.input.isVisible() and not overlay.message, "handles are ready " + overlay.message)


def dot(time, index=0):
    return dict(overlay.trail_paths()[index][2])[time]


def drag(time, dx, dy, index=0, **options):
    start = dot(time, index)
    target = start + QPointF(dx, dy)
    real_drag(canvas, start, target, **options)
    document.waitForDone()
    wait(300)
    return target


def off(a, b):
    return (a - b).manhattanLength()


# A key.
before = curve_state(ui)
target = drag(12, -70, -50)
after = curve_state(ui)
print("off by", off(dot(12), target))
check(off(dot(12), target) < 2.5, "the key is under the pointer")
document.setCurrentTime(12)
document.waitForDone()
wait(400)
image = mask.finalAffineTransform().map(QPointF(140, 130)) * 1.0
shown = overlay._matrix().map(image)
check(off(shown, target) < 3, "Krita moves the layer there (%s)" % off(shown, target))
screenshot("trail_key")
changed = {name for name in before if before[name] != after[name]}
check(changed == {"transform_pos_x", "transform_pos_y"}, "only the position changed: %s" % changed)
for name in changed:
    check([key for key in before[name] if key[0] != 12] == [key for key in after[name] if key[0] != 12],
          name + ": the other keys did not change")
    old, new = [[key for key in s[name] if key[0] == 12][0] for s in (before, after)]
    check(old[2:] == new[2:], name + ": the tangents did not change")
# Krita counts the change of frame as a step too.
undo(document)
undo(document)
same_curves(ui, before, "one undo restores the curves")
redo(document)
same_curves(ui, after, "one redo brings the edit back")
undo(document)

# A frame between keys.
document.setCurrentTime(0)
wait(300)
before = curve_state(ui)
start = dot(6)
others = {t: dot(t) for t in (0, 12, 13, 18, 24)}
target = drag(6, 40, 60)
after = curve_state(ui)
check(off(dot(6), target) < 2.5, "a new key is under the pointer (%g)" % off(dot(6), target))
check([key[0] for key in after["transform_pos_x"]] == [0, 6, 12, 24]
      and [key[0] for key in after["transform_pos_y"]] == [0, 6, 12, 24], "one key was added")
check(all(off(dot(t), p) < 0.5 for t, p in others.items()), "the other keys' frames stayed")
undo(document)
same_curves(ui, before, "one undo removes the new key")
redo(document)
same_curves(ui, after, "redo adds it again")
undo(document)

# First frame, last frame, Shift, a click.
for time in (0, 24):
    before = curve_state(ui)
    target = drag(time, 30, 25)
    check(off(dot(time), target) < 2.5, "frame %d can be dragged" % time)
    undo(document)
    same_curves(ui, before, "undo at frame %d" % time)
start = dot(12)
drag(12, -60, 14, keys=("shift",))
check(abs(dot(12).y() - start.y()) < 0.5 and abs(dot(12).x() - start.x() + 60) < 2.5,
      "Shift keeps to one axis")
undo(document)
before, position = curve_state(ui), ui.history.currentIndex().row()
drag(12, 0, 0)
check(curve_state(ui) == before and ui.history.currentIndex().row() == position,
      "a click changes nothing")

# An extra point, on a turned and zoomed canvas.
view = app.activeWindow().activeView()
overlay.points[mask.uniqueId().toString()] = [[180, 160]]
overlay.settings_changed()
view.canvas().setRotation(35)
view.canvas().setZoomLevel(0.7)
wait(500)
target = drag(12, 50, -40, index=1)
check(off(dot(12, 1), target) < 2.5, "an extra point follows on a turned canvas (%g)" % off(dot(12, 1), target))
screenshot("trail_rotated")
undo(document)
same_curves(ui, before, "undo after dragging an extra point")
view.canvas().resetRotation()
view.canvas().setZoomLevel(1.0)
overlay.points.clear()
overlay.settings_changed()
wait(500)

# The normalized curves view does not get in the way.
panel.checks["normalize"].setChecked(True)
wait(300)
target = drag(12, 40, 30)
check(off(dot(12), target) < 2.5, "works with the normalized view on")
undo(document)
same_curves(ui, before, "undo with the normalized view on")
panel.checks["normalize"].setChecked(False)
wait(300)

# Nothing to edit.
mask.setLocked(True)
wait(300)
check("locked" in overlay.message and not editor.input.isVisible(), "a locked mask: " + overlay.message)
mask.setLocked(False)
wait(300)
check(editor.input.isVisible(), "unlocked again")
document.setActiveNode(layer)
wait(500)
check("Select the Transform Mask" in overlay.message, "the layer is selected: " + overlay.message)
document.setActiveNode(mask)
wait(500)
check(editor.input.isVisible() and curve_state(ui) == before, "the mask is selected again")
panel.checks["trail"].setChecked(False)
wait(200)
check(not panel.settings["trail_edit"] and not editor.input.isVisible(), "hiding the trail ends the edit")
