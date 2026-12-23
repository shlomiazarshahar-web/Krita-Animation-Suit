"""Editing the motion trail while Krita's own tools are active."""
from helpers import *

document = new_document()
# A new layer: the background is white everywhere, and would cover the onion skin.
layer = document.createNode("moving", "paintlayer")
document.rootNode().addChildNode(layer, None)
document.waitForDone()
paint(layer, (100, 100, 80, 60))
mask = add_mask(document, layer)
# STEP
make_free(document, mask, (140, 130))
# STEP
k.trigger("add_scalar_keyframes")
# STEP
panel = docker()
ui = panel.ui
set_curve(ui, "pos_x", {0: 140, 24: 640})
set_curve(ui, "pos_y", {0: 130, 24: 400})
panel.checks["trail_edit"].setChecked(True)
app.action("KisToolTransform").trigger()
wait(800)
overlay = panel.overlay
canvas = overlay.canvas_widget


def dot(time):
    return dict(overlay.trail_paths()[0][2])[time]


def shown(time):
    """Where Krita itself puts the anchor point at the current frame."""
    return overlay._matrix().map(mask.finalAffineTransform().map(QPointF(140, 130)) * 1.0)


# The onion skin still works beside the trail.
document.setCurrentTime(12)
panel.checks["ghosts"].setChecked(True)
document.waitForDone()
wait(600)
ghosts = overlay._ghosts
place = dot(8) * ghosts.devicePixelRatio()
screenshot("trail_onion")
check(ghosts.pixelColor(place.toPoint()).alpha() > 20, "the onion skin shows frame 8")
panel.checks["ghosts"].setChecked(False)

# The transform tool is on, and the layer is at the dragged key.
document.setCurrentTime(24)
document.waitForDone()
wait(600)
target = dot(24) + QPointF(-60, -40)
real_drag(canvas, dot(24), target)
document.waitForDone()
wait(400)
check((dot(24) - target).manhattanLength() < 2.5, "a key can be dragged with the Transform tool on")
check((shown(24) - target).manhattanLength() < 3, "the layer went along")
state = curve_state(ui)
screenshot("trail_transform_tool")

# Then the Transform tool itself: it must go on from the new place.
# The first click only starts the tool.
free = dot(24) + QPointF(25, 18)  # On the layer, beside the dot.
real_drag(canvas, free, free)
wait(500)
screenshot("trail_transform_started")
real_drag(canvas, free, free + QPointF(50, 0))
document.waitForDone()
wait(600)
moved = dot(24) - target
check(abs(moved.x() - 50) < 4 and abs(moved.y()) < 4,
      "the Transform tool goes on from the new place: %s" % moved)

# A trail edit right after an unfinished use of the tool keeps both.
free = dot(24) + QPointF(25, 18)
real_drag(canvas, free, free)
wait(500)
real_drag(canvas, free, free + QPointF(0, 30))
before = dot(24)
real_drag(canvas, before, before + QPointF(-20, 0))
document.waitForDone()
wait(400)
check(abs((dot(24) - target).y() - 30) < 5, "the tool's change is kept: %s" % (dot(24) - target))

# Other tools get everything beside the dots.
document.setActiveNode(layer)
# STEP
app.action("KritaShape/KisToolBrush").trigger()
document.setCurrentTime(0)
document.waitForDone()
wait(500)
document.setActiveNode(mask)
# STEP
real_drag(canvas, QPointF(400, 100), QPointF(500, 130), button=2)
check(curve_state(ui)["transform_pos_x"][0][1] == 140.0, "the middle button drags no key")
middle = dot(12)
position = overlay._matrix().dx()
real_drag(canvas, middle, middle + QPointF(60, 0), button=2)
check(overlay._matrix().dx() != position, "the middle button still pans, also on a dot")
