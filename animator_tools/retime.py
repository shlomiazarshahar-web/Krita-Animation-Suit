"""Retime: stretches or squeezes the selected keys in time."""
from . import kritaui as k
from .curves import joined, read_keys, replace_keys, select_keys


def retimed(keys, chosen, place, shift):
    """The keys of a curve after the chosen ones moved to place(time).

    Keys after the last chosen one move by shift frames. Handles follow the length of
    their segment, so the curve keeps its shape. Returns None when keys would meet
    or pass each other.
    """
    old = sorted(keys)
    end = max(chosen)
    new = [place(t) if t in chosen else t + shift if t > end else t for t in old]
    if any(a >= b for a, b in zip(new, new[1:])):
        return None
    scales = [(b - a) / (d - c) for a, b, c, d in zip(new, new[1:], old, old[1:])]
    result = {}
    for i, t in enumerate(old):
        key = keys[t]
        # A handle at an end of the curve has no segment. It follows the other one.
        before = scales[i - 1] if i else (scales or [1])[0]
        after = scales[i] if i < len(scales) else before
        if t in chosen and before != after and 0 < i < len(scales):
            inner = [s for s, other in ((before, old[i - 1]), (after, old[i + 1]))
                     if other in chosen]
            if len(inner) == 2:
                # Whole frames make neighbors differ a little. Keep the key smooth.
                before = after = (new[i + 1] - new[i - 1]) / (old[i + 1] - old[i - 1])
        left, right = _scaled(key.left, before), _scaled(key.right, after)
        tangents = key.tangents
        if tangents == k.SMOOTH and joined(key.left, key.right) == k.SMOOTH:
            tangents = joined(left, right)
        result[new[i]] = key._replace(left=left, right=right, tangents=tangents)
    return result


def _scaled(tangent, scale):
    if tangent is None or scale == 1:
        return tangent
    tangent = type(tangent)(tangent)
    tangent.setX(tangent.x() * scale)
    return tangent


def retime(ui, undo, document, percent, ripple):
    """Scale the time of the selected keys from the first one. Returns a message."""
    selected = ui.selected_keys()
    times = [t for row in selected.values() for t in row]
    if len(set(times)) < 2:
        return "Select two or more keys on different frames first"
    if percent == 100:
        return "At 100% nothing changes. Set another length first"
    first, last = min(times), max(times)

    def place(t):
        return first + int((t - first) * percent / 100 + 0.5)
    shift = place(last) - last if ripple else 0
    if len({place(t) for t in times}) < len(set(times)):
        return "Too short: two of the selected keys would be on the same frame"
    changes = {}
    for row, chosen in selected.items():
        changes[row] = retimed(read_keys(ui, row), set(chosen), place, shift)
        if changes[row] is None:
            return ("No room: the keys would run into keys that are not selected. "
                    "Select those too" + ("" if ripple else
                                          ", or turn on Move later keys"))
    replace_keys(ui, undo, document, changes)
    select_keys(ui, {row: [place(t) for t in chosen] for row, chosen in selected.items()})
    return None
