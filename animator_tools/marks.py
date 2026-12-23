"""Marks drawings as Key, Breakdown or Inbetween, with the timeline's frame colors."""
from . import kritaui as k
from .drawings import selected_drawings

# Indexes of Krita's color labels, with their color in kis_node_view_color_scheme.cpp.
MARKS = {
    "key": (6, "#ee3233"),
    "breakdown": (1, "#5bade0"),
    "inbetween": (2, "#97ca3f"),
    "none": (0, None),
}
NO_SUCH_COLOR = 1000


def mark(ui, undo, document, name):
    """Color the selected drawings. Returns a message when nothing was done."""
    label = MARKS[name][0]
    chosen, message = selected_drawings(ui, document)
    if message:
        return message
    with undo:
        for layer, times in chosen:
            _set_label(layer, times, label, document)
    return None


def _clones(layer, time, keys):
    """The keys that share one drawing with this one, itself included.

    Clones share their color too, so a color that does not exist finds them. The old
    color is back before Krita paints the timeline.
    """
    label = layer.color(time)
    layer.set(time, k.FRAME_COLOR, NO_SUCH_COLOR)
    found = [key for key in keys if layer.color(key) == NO_SUCH_COLOR]
    layer.set(time, k.FRAME_COLOR, label)
    return found


def _set_label(layer, times, label, document):
    """Krita does not record a change of color for undo, but it does record that a key
    was replaced. So put a copy in place of each key, and color the copy.
    """
    times = [time for time in times if layer.color(time) != label]
    if not times:
        return
    keys = layer.keys()
    groups, seen = [], set()
    for time in times:
        if time not in seen:
            groups.append(_clones(layer, time, keys))
            seen.update(groups[-1])
    firsts = [group[0] for group in groups]
    offset = keys[-1] + 1 - min(firsts)
    clip_end = document.fullClipRangeEndTime()
    outside = max(firsts) + offset > clip_end
    if outside:
        layer.touch()
    layer.copy(firsts, offset)
    layer.move([time + offset for time in firsts], -offset)
    for group in groups:
        layer.set(group[0], k.FRAME_COLOR, label)
        for time in group[1:]:
            layer.clone(group[0], time)
    if outside:
        layer.touch()
        document.setFullClipRangeEndTime(clip_end)


def jump(document, forward):
    """Go to the next drawing with the same mark. Krita has the command, but no key."""
    time = document.currentTime()
    k.trigger("next_matching_keyframe" if forward else "previous_matching_keyframe")
    k.settle(document)
    if document.currentTime() == time:
        return "No %s drawing with this mark" % ("later" if forward else "earlier")
    return None
