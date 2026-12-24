"""Loop: repeats a cycle of curve keys, as Maya's Cycle does, but with real keys."""
from . import kritaui as k
from .curves import Key, joined, read_keys, replace_keys, select_keys


def looped(keys, first, last, count, offset):
    """The keys of a curve after its cycle first..last is repeated count times.

    keys is {time: Key}. The last key of the cycle gets the value of the first one. With
    offset, it keeps its value and each repeat goes on from there. Keys under the
    repeats are replaced. Returns None when a key is missing at an end of the cycle.
    """
    keys = dict(keys)
    inside = [t for t in keys if first <= t <= last]
    if first not in keys:
        if min(keys) < first:
            return None
        # The curve holds its first value until its first key.
        keys[first] = Key(keys[min(inside)].value, k.LINEAR, k.SMOOTH, None, None)
    if last not in keys:
        if max(keys) > last:
            return None
        keys[last] = Key(keys[max(inside)].value, k.LINEAR, k.SMOOTH, None, None)
    start, end = keys[first], keys[last]
    step = end.value - start.value if offset else 0.0
    # The same key ends one cycle and starts the next.
    tangents = start.tangents
    if joined(end.left, start.right) == k.SHARP:
        tangents = k.SHARP
    seam = Key(start.value, start.mode, tangents, end.left, start.right)
    length = last - first
    cycle = {t: keys[t] for t in inside if first < t < last}
    result = {t: key for t, key in keys.items() if t < last or t > last + count * length}
    result[last] = seam._replace(value=seam.value + step)
    for i in range(1, count + 1):
        for t, key in cycle.items():
            result[t + i * length] = key._replace(value=key.value + i * step)
        result[last + i * length] = seam._replace(value=seam.value + (i + 1) * step)
    return result


def loop(ui, undo, document, count, offset):
    """Repeat the cycle between the first and last selected keys. Returns a message."""
    selected = ui.selected_keys()
    times = [t for row in selected.values() for t in row]
    if len(set(times)) < 2:
        return "Select the first and the last keys of the cycle first"
    first, last = min(times), max(times)
    changes = {}
    for row in selected:
        changes[row] = looped(read_keys(ui, row), first, last, count, offset)
        if changes[row] is None:
            return ("Every selected curve needs a key on frame %d and on frame %d"
                    % (first, last))
    replace_keys(ui, undo, document, changes)
    # The cycle stays selected, so that another number of repeats can be tried.
    select_keys(ui, {row: [t for t in keys if first <= t <= last]
                     for row, keys in changes.items()})
    return None
