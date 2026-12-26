"""Copy and paste of poses, and breakdown poses between two keys.

A pose is the value of every curve of the selected layers and masks at one frame.
"""
import xml.etree.ElementTree as ElementTree

from . import kritaui as k
from .curves import auto_slope
from .qt import QPointF

TRANSFORM = "transform_"
POSITION = {"transform_pos_x": 0, "transform_pos_y": 1}
# A reflection from left to right turns these around. The rest stays as it is.
MIRRORED = ("transform_rotation_y", "transform_rotation_z",
            "transform_shear_x", "transform_shear_y")


def lerp(a, b, amount):
    return a + (b - a) * amount


def mirror_value(channel, value):
    """A value of a pose after mirroring. Positions are relative to the rest place."""
    return -value if channel in MIRRORED or channel == "transform_pos_x" else value


def is_locked(node):
    while node is not None:
        if node.locked():
            return True
        node = node.parentNode()
    return False


def rest_place(node):
    """Where the anchor point is without the transform, or None if there is none.

    The position curves count from here, so that a pose fits other layers too.
    """
    if node.type() != "transformmask":
        return None
    data = ElementTree.fromstring(node.toXML()).find("data")
    if data is None or data.get("mode") != "0":
        return None
    center = data.find("free_transform").find("originalCenter")
    return float(center.get("x")), float(center.get("y"))


def selected_layers(ui, view):
    """([(node, {channel: row})], message) of the selected layers and masks."""
    layers = ui.curve_layers()
    nodes = view.selectedNodes()
    if len(nodes) == 1 and len(layers) == 1:
        return [(nodes[0], layers[0][1])], None
    result = []
    for name, rows in layers:
        same = [node for node in nodes if node.name() == name]
        # Krita's curves list gives only names, so the names have to be unique.
        if len(same) > 1 and rows:
            return [], "Two of the selected layers are named \"%s\". Rename one" % name
        if same:
            result.append((same[0], rows))
    return result, None


# ---- keys -------------------------------------------------------------------

def smooth_handles(ui, row, time):
    """Give a key handles that follow the curve through its neighbors."""
    keys = [(t, ui.get(row, t, k.SCALAR_VALUE)) for t in ui.key_times(row)]
    i = [t for t, _ in keys].index(time)
    slope = auto_slope(keys, i)
    if ui.get(row, time, k.TANGENTS_MODE) != k.SMOOTH:
        ui.set(row, time, k.TANGENTS_MODE, k.SMOOTH)
    if i + 1 < len(keys):
        reach = (keys[i + 1][0] - time) / 3
        ui.set(row, time, k.RIGHT_TANGENT, QPointF(reach, slope * reach))
    if i > 0:
        reach = (time - keys[i - 1][0]) / 3
        ui.set(row, time, k.LEFT_TANGENT, QPointF(-reach, -slope * reach))


def write_key(ui, row, time, value, reshape=False):
    """Set a curve's value at a frame. A new key continues the curve's own style.

    An existing key keeps its handles, unless reshape asks for new smooth ones.
    """
    keys = ui.key_times(row)
    if time in keys:
        ui.set(row, time, k.SCALAR_VALUE, value)
        if (reshape and ui.get(row, time, k.INTERPOLATION) == k.BEZIER
                and ui.get(row, time, k.TANGENTS_MODE) == k.SMOOTH):
            smooth_handles(ui, row, time)
        return
    before = max((t for t in keys if t < time), default=None)
    after = min((t for t in keys if t > time), default=None)
    source = before if before is not None else after
    if source is None:
        ui.set(row, time, k.SCALAR_VALUE, value)
        return
    style = ui.get(row, source, k.INTERPOLATION)
    split = before is not None and after is not None and style == k.BEZIER
    if split:
        right = ui.get(row, before, k.RIGHT_TANGENT)
        left = ui.get(row, after, k.LEFT_TANGENT)
    ui.set(row, time, k.SCALAR_VALUE, value)
    if ui.get(row, time, k.INTERPOLATION) != style:
        ui.set(row, time, k.INTERPOLATION, style)
    if style != k.BEZIER:
        return
    if split:
        # The handles were made for the whole segment. Keep their part of each half.
        size = after - before
        ui.set(row, before, k.RIGHT_TANGENT, right * ((time - before) / size))
        ui.set(row, after, k.LEFT_TANGENT, left * ((after - time) / size))
    smooth_handles(ui, row, time)


# ---- copy and paste ---------------------------------------------------------

class Pose:
    """The copied values: [(layer name, rest place, {channel: value})]."""

    def __init__(self):
        self.parts = []

    def copy(self, ui, view, time):
        layers, message = selected_layers(ui, view)
        if message:
            return message
        parts = []
        for node, rows in layers:
            values = {channel: ui.get(row, time, k.SCALAR_VALUE)
                      for channel, row in rows.items() if ui.key_times(row)}
            if values:
                parts.append((node.name(), rest_place(node), values))
        if not parts:
            return "Select a Transform Mask that has keys first"
        self.parts = parts
        return None

    def _part_for(self, node, only_target):
        if len(self.parts) == 1 and only_target:
            return self.parts[0]
        for part in self.parts:
            if part[0] == node.name():
                return part
        return None

    def paste(self, ui, undo, document, view, time, mirror=False):
        if not self.parts:
            return "Copy a pose first"
        with undo:
            nodes = view.selectedNodes()
            if len(nodes) == 1 and not is_locked(nodes[0]):
                self._create_channels(ui, document, nodes[0])
            layers, message = selected_layers(ui, view)
            if message:
                return message
            layers = [(node, rows) for node, rows in layers if rows]
            changes, locked, message = [], 0, None
            for node, rows in layers:
                part = self._part_for(node, len(layers) == 1)
                if part is None:
                    continue
                if is_locked(node):
                    locked += 1
                    continue
                rest = rest_place(node)
                if mirror and (part[1] is None or rest is None):
                    message = "Mirror works only with the Free mode of a Transform Mask"
                    continue
                changes += self._changes(ui, part, rows, rest, mirror)
            if not changes:
                if locked:
                    return "The layer is locked"
                return message or "Select the layers that the pose was copied from, " \
                                  "or one Transform Mask"

            def write():
                for row, value in changes:
                    write_key(ui, row, time, value)
            ui.edit_curves(write)
        return message

    def _create_channels(self, ui, document, node):
        """Animate a mask or layer that has no curves yet. Python can't do it itself."""
        layers = ui.curve_layers()
        if len(self.parts) != 1 or (layers and layers[0][1]):
            return
        transform = any(c.startswith(TRANSFORM) for c in self.parts[0][2])
        if transform == (node.type() == "transformmask"):
            k.trigger("add_scalar_keyframes")
            k.settle(document)

    @staticmethod
    def _changes(ui, part, rows, rest, mirror):
        _, source, values = part
        changes = []
        for channel, value in values.items():
            row = rows.get(channel)
            if row is None or not ui.is_visible(row):
                continue
            relative = (channel in POSITION and source is not None and rest is not None)
            if relative:
                value -= source[POSITION[channel]]
            if mirror:
                value = mirror_value(channel, value)
            if relative:
                value += rest[POSITION[channel]]
            changes.append((row, value))
        return changes


# ---- breakdown --------------------------------------------------------------

def breakdown_values(ui, rows, time, amount):
    """{row: value} between the keys before and after a frame.

    An amount of 0 is the key before and 1 the key after. Beyond them it goes past.
    """
    result = {}
    for row in rows:
        keys = ui.key_times(row)
        before = max((t for t in keys if t < time), default=None)
        after = min((t for t in keys if t > time), default=None)
        if before is not None and after is not None and ui.is_visible(row):
            result[row] = lerp(ui.get(row, before, k.SCALAR_VALUE),
                               ui.get(row, after, k.SCALAR_VALUE), amount)
    return result


def breakdown(ui, undo, view, time, amount):
    """Key the current frame between its neighbor keys. Returns a message or None."""
    layers, message = selected_layers(ui, view)
    if message:
        return message
    if not any(rows for _, rows in layers):
        return "Select a Transform Mask that has keys first"
    free = [rows for node, rows in layers if not is_locked(node)]
    if not any(free):
        return "The layer is locked"
    values = breakdown_values(ui, [r for rows in free for r in rows.values()],
                              time, amount)
    if not values:
        return "Go to a frame between two keys first"

    def write():
        for row, value in values.items():
            write_key(ui, row, time, value, reshape=True)
    with undo:
        ui.edit_curves(write)
    return None


class BreakdownDrag:
    """A drag of the breakdown slider. The canvas follows it, and it ends as one step."""

    def __init__(self, ui, undo, document, view):
        self.ui, self.undo, self.document, self.view = ui, undo, document, view
        self.time = document.currentTime()
        self.mark = self.wanted = None
        self.busy = False

    def _position(self):
        history = self.ui.history
        return history.currentIndex().row() if history is not None else -1

    def move(self, amount):
        """Go to a position. Returns a message or None."""
        # Waiting for Krita handles events, so the next move can arrive meanwhile.
        self.wanted = amount
        if self.busy:
            return None
        self.busy, message = True, None
        try:
            while self.wanted is not None:
                amount, self.wanted = self.wanted, None
                message = self._replace(amount)
        finally:
            self.busy = False
        return message

    def _replace(self, amount):
        """Undo the previous position of the drag, and key the new one."""
        k.settle(self.document)
        if self.mark is not None and self._position() == self.mark:
            k.trigger("edit_undo")
            k.settle(self.document)
        message = breakdown(self.ui, self.undo, self.view, self.time, amount)
        self.mark = self._position() if message is None else None
        return message
