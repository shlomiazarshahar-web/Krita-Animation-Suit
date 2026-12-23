"""On 1s, 2s, 3s: how many frames each drawing holds."""
from . import kritaui as k
from .drawings import add_columns, selected_drawings


def new_times(keys, chosen, blank, length):
    """The time of every key after each chosen drawing holds `length` frames.

    Later keys keep their distance, and so do blank keys, which are gaps. The last key
    has no end, so its hold can't change.
    """
    result = keys[:1]
    for time, following in zip(keys, keys[1:]):
        fixed = time not in chosen or time in blank
        result.append(result[-1] + (following - time if fixed else length))
    return result


def _spread(old, new):
    """The way from old to new times as [(times, offset)], when gaps only get longer.

    Moving each key by its own offset takes a command for each. Moving all of those
    whose offset has a certain bit by that bit takes only a few, and as the offsets only
    grow, no key ever lands on another.
    """
    steps, now = [], list(old)
    offsets = [b - a for a, b in zip(old, new)]
    for bit in reversed(range(max(offsets, default=0).bit_length())):
        moving = [i for i, offset in enumerate(offsets) if offset >> bit & 1]
        steps.append(([now[i] for i in moving], 1 << bit))
        for i in moving:
            now[i] += 1 << bit
    return steps


def moves(old, new):
    """The way from old to new times as [(times, offset)]: first shorten, then lengthen."""
    shorter = list(old[:1])
    for i in range(1, len(old)):
        shorter.append(shorter[-1] + min(old[i] - old[i - 1], new[i] - new[i - 1]))
    # Shortening is spreading, played backwards.
    shorten = [([time + offset for time in times], -offset)
               for times, offset in reversed(_spread(shorter, old))]
    return shorten + _spread(shorter, new)


def set_hold(ui, undo, document, length):
    """Make each selected drawing hold `length` frames, and shift the later ones."""
    chosen, message = selected_drawings(ui, document)
    if message:
        return message
    plans = []
    for layer, times in chosen:
        blank = {time for time in times if not layer.get(time, k.FRAME_HAS_CONTENT)}
        old = layer.keys()
        new = new_times(old, set(times), blank, length)
        others = layer.other_keys()
        if others and old != new:
            # A drop moves all the keys of a frame, so these would lose their place.
            return ("Layer \"%s\" has opacity keys between its drawings. "
                    "Its timing was not changed" % layer.node.name())
        plans.append((layer, times, blank, old, new))
    if all(set(times) <= blank for _, times, blank, _, _ in plans):
        return "The selected frames are blank"
    current = document.currentTime()
    selection = []
    end = document.fullClipRangeEndTime()
    with undo:
        for layer, times, _, old, new in plans:
            if new[-1] > end:
                layer.touch()
            for moving, offset in moves(old, new):
                layer.move(moving, offset)
            last = old.index(times[-1])
            hold_end = new[last + 1] - 1 if last + 1 < len(new) else new[last] + length - 1
            selection.append((layer, new[old.index(times[0])], hold_end))
            if layer.node == document.activeNode():
                current = _follow(old, new, current)
        # Inside the group, because Krita records also a change of the current time.
        if current != document.currentTime():
            document.setCurrentTime(current)
            k.settle(document)
    add_columns(ui, document)
    _select(ui, selection)
    # Krita makes the clip longer by itself, unless that is turned off in its settings.
    end = document.fullClipRangeEndTime()
    last = max(new[-1] for _, _, _, _, new in plans)
    if last > end:
        return "The last drawing is now on frame %d, after the end of the clip (%d)" % (
            last, end)
    return None


def _follow(old, new, time):
    """The time that shows the same drawing as before."""
    for i in reversed(range(len(old))):
        if old[i] <= time:
            after = new[i] + time - old[i]
            return min(after, new[i + 1] - 1) if i + 1 < len(new) else after
    return time


def _select(ui, ranges):
    """Keep the same drawings selected, so that another timing can be tried at once."""
    selection = k.QItemSelection()
    for layer, first, last in ranges:
        last = min(last, layer.model.columnCount() - 1)
        selection.select(layer.model.index(layer.row, first),
                         layer.model.index(layer.row, last))
    ui.timeline.selectionModel().select(selection, k.CLEAR_AND_SELECT)
