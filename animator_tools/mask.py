"""Transform Mask animation, evaluated at any frame without moving the playhead."""
import copy
import math
import xml.etree.ElementTree as ElementTree

from . import kritaui as k
from .qt import QMatrix4x4, QPointF, QTransform, QVector3D

CHANNELS = ("pos_x", "pos_y", "scale_x", "scale_y", "shear_x", "shear_y",
            "rotation_x", "rotation_y", "rotation_z")
PREFIX = "transform_"


class MaskMotion:
    """The motion of one Transform Mask, sampled from the animation curves."""

    def __init__(self, mask, ui, start, end):
        self.start, self.end = start, max(start, end)
        self.keys = set()
        self.samples = {}
        for row in ui.rows():
            name = ui.get(row, 0, k.CHANNEL_ID) or ""
            if not name.startswith(PREFIX) or name[len(PREFIX):] not in CHANNELS:
                continue
            times = ui.key_times(row)
            if not times:
                continue
            self.keys.update(times)
            self.samples[name[len(PREFIX):]] = [
                ui.get(row, t, k.SCALAR_VALUE) for t in range(self.start, self.end + 1)]
        self._read_static(mask.toXML())
        self._cache = {}

    @property
    def animated(self):
        return bool(self.samples)

    def _read_static(self, xml):
        data = ElementTree.fromstring(xml).find("data")
        self.supported = data is not None and data.get("mode") == "0"
        if not self.supported:
            return
        free = data.find("free_transform")

        def point(name):
            e = free.find(name)
            return QPointF(float(e.get("x")), float(e.get("y")))

        def value(name):
            return float(free.find(name).get("value"))

        self.origin = point("originalCenter")
        self.pivot_offset = point("rotationCenterOffset")
        self.camera = float(free.find("cameraPos").get("z"))
        self.static = {
            "scale_x": value("scaleX"), "scale_y": value("scaleY"),
            "shear_x": value("shearX"), "shear_y": value("shearY"),
            "rotation_x": math.degrees(value("aX")),
            "rotation_y": math.degrees(value("aY")),
            "rotation_z": math.degrees(value("aZ")),
        }
        # The curves hold the position of the pivot, the XML that of the center.
        offset = self._linear(self.static).map(self.origin + self.pivot_offset)
        position = point("transformedCenter") + offset - self.pivot_offset
        self.static["pos_x"], self.static["pos_y"] = position.x(), position.y()

    def with_curves(self, curves, first, last):
        """A copy where some channels follow other curves in a range of frames.

        `curves` holds a function of the frame for each channel.
        """
        result = copy.copy(self)
        result.keys = set(self.keys)
        result.samples = dict(self.samples)
        first, last = max(first, self.start), min(last, self.end)
        for name, value in curves.items():
            samples = list(self.samples[name])
            for time in range(first, last + 1):
                samples[time - self.start] = value(time)
            result.samples[name] = samples
        result._cache = {t: m for t, m in self._cache.items() if not first <= t <= last}
        return result

    def _linear(self, v):
        shear = QTransform()
        shear.shear(0, v["shear_y"])
        shear.shear(v["shear_x"], 0)
        rotation = QMatrix4x4()
        rotation.rotate(v["rotation_x"], QVector3D(1, 0, 0))
        rotation.rotate(v["rotation_y"], QVector3D(0, 1, 0))
        rotation.rotate(v["rotation_z"], QVector3D(0, 0, 1))
        return (QTransform.fromTranslate(-self.origin.x(), -self.origin.y())
                * QTransform.fromScale(v["scale_x"], v["scale_y"])
                * shear * rotation.toTransform(self.camera))

    def matrix(self, time):
        """The mask's transform at a frame, as Krita calculates it."""
        time = max(self.start, min(self.end, time))
        if time not in self._cache:
            values = dict(self.static)
            for name, samples in self.samples.items():
                values[name] = samples[time - self.start]
            linear = self._linear(values)
            shift = (QPointF(values["pos_x"], values["pos_y"]) + self.pivot_offset
                     - linear.map(self.origin + self.pivot_offset))
            self._cache[time] = linear * QTransform.fromTranslate(shift.x(), shift.y())
        return self._cache[time]

    @property
    def pivot(self):
        """The anchor point, in the coordinates of the untransformed layer."""
        return self.origin + self.pivot_offset


def is_transform_mask(node):
    return node is not None and node.type() == "transformmask"


def find_mask(node):
    """The Transform Mask to show for a node: itself, or the topmost one on it."""
    if node is None:
        return None
    if is_transform_mask(node):
        return node
    if node.type().endswith("mask"):
        node = node.parentNode()
        if node is None:
            return None
    masks = [c for c in node.childNodes() if is_transform_mask(c) and c.visible()]
    return masks[-1] if masks else None


def outer_transform(mask):
    """Transforms applied after this mask: masks above it and on parent groups.

    They are taken at the current frame.
    """
    result = QTransform()
    layer, passed = mask.parentNode(), False
    for child in layer.childNodes():
        if child.uniqueId() == mask.uniqueId():
            passed = True
        elif passed and is_transform_mask(child) and child.visible():
            result = result * child.finalAffineTransform()
    parent = layer.parentNode()
    while parent is not None:
        for child in parent.childNodes():
            if is_transform_mask(child) and child.visible():
                result = result * child.finalAffineTransform()
        parent = parent.parentNode()
    return result


def inner_transform(mask):
    """Transform Masks below this one on the same layer, at the current frame."""
    result = QTransform()
    for child in mask.parentNode().childNodes():
        if child.uniqueId() == mask.uniqueId():
            break
        if is_transform_mask(child) and child.visible():
            result = result * child.finalAffineTransform()
    return result
