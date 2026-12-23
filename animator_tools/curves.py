"""Curve styles and curve framing."""
from . import kritaui as k
from .qt import QPointF

# CSS-like cubic bezier control points of a segment, in fractions of its size.
STYLES = {
    "in_out": (0.42, 0.0, 0.58, 1.0),
    "in": (0.42, 0.0, 1.0, 1.0),
    "out": (0.0, 0.0, 0.58, 1.0),
    "strong": (0.8, 0.0, 0.2, 1.0),
    "overshoot": (0.34, 0.0, 0.5, 1.45),
    "anticipate": (0.5, -0.45, 0.66, 1.0),
}


def segments(ui, time):
    """(row, start, end) of the curve segments that a style applies to.

    With several keys selected: between the selected keys of each curve. With one
    key: from it to the next key. With none: the segment at the current time on
    each visible curve.
    """
    selected = ui.selected_keys()
    result = []
    for row in ui.rows():
        if not ui.is_visible(row):
            continue
        keys = ui.key_times(row)
        chosen = selected.get(row)
        if selected and not chosen:
            continue
        if chosen and len(chosen) > 1:
            for a, b in zip(keys, keys[1:]):
                if chosen[0] <= a and b <= chosen[-1]:
                    result.append((row, a, b))
        else:
            at = chosen[0] if chosen else time
            for a, b in zip(keys, keys[1:]):
                if a <= at < b:
                    result.append((row, a, b))
            if chosen and len(keys) > 1 and at == keys[-1]:
                result.append((row, keys[-2], keys[-1]))
    return result


def auto_slope(keys, i):
    """Slope at key i, flat at extremes and ends, so that values never overshoot."""
    if i == 0 or i == len(keys) - 1:
        return 0.0
    (t0, v0), (t1, v1), (t2, v2) = keys[i - 1:i + 2]
    left, right = (v1 - v0) / (t1 - t0), (v2 - v1) / (t2 - t1)
    if left * right <= 0:
        return 0.0
    slope = (v2 - v0) / (t2 - t0)
    limit = 3 * min(abs(left), abs(right))
    return max(-limit, min(limit, slope))


def apply_style(ui, undo, style, time):
    """Apply a style and return the number of segments changed."""
    todo = segments(ui, time)
    with undo:
        for row, a, b in todo:
            if style in ("linear", "hold"):
                ui.set(row, a, k.INTERPOLATION,
                       k.LINEAR if style == "linear" else k.CONSTANT)
                continue
            va, vb = ui.get(row, a, k.SCALAR_VALUE), ui.get(row, b, k.SCALAR_VALUE)
            dt, dv = b - a, vb - va
            if style == "auto":
                keys = [(t, ui.get(row, t, k.SCALAR_VALUE)) for t in ui.key_times(row)]
                times = [t for t, _ in keys]
                right = QPointF(dt / 3, auto_slope(keys, times.index(a)) * dt / 3)
                left = QPointF(-dt / 3, -auto_slope(keys, times.index(b)) * dt / 3)
                mode = k.SMOOTH
            else:
                x1, y1, x2, y2 = STYLES[style]
                right = QPointF(x1 * dt, y1 * dv)
                left = QPointF((x2 - 1) * dt, (y2 - 1) * dv)
                mode = k.SHARP
            ui.set(row, a, k.INTERPOLATION, k.BEZIER)
            for t in (a, b):
                if ui.get(row, t, k.TANGENTS_MODE) != mode:
                    ui.set(row, t, k.TANGENTS_MODE, mode)
            ui.set(row, a, k.RIGHT_TANGENT, right)
            ui.set(row, b, k.LEFT_TANGENT, left)
    return len(todo)


def frame_curves(ui):
    """Zoom the curves view to the selected keys' curves, else to all visible ones."""
    selected = ui.selected_keys()
    colors = {ui.get(row, 0, k.CURVE_COLOR).name() for row in selected}
    colors = colors or ui.tree_selected_colors()
    rows = [r for r in ui.rows() if ui.is_visible(r)
            and (not colors or ui.get(r, 0, k.CURVE_COLOR).name() in colors)]
    keys = [t for r in rows for t in ui.key_times(r)]
    if not keys:
        return False
    # Krita's own command fits every visible curve, so hide the others meanwhile.
    wanted = {ui.get(r, 0, k.CURVE_COLOR).name() for r in rows}
    tree = ui.tree.model()
    hidden = []
    try:
        for index in list(ui.tree_channels()):
            if (index.data(k.TREE_CURVE_VISIBLE)
                    and index.data(k.TREE_CURVE_COLOR).name() not in wanted):
                tree.setData(index, False, k.TREE_CURVE_VISIBLE)
                hidden.append(index)
        k.trigger("zoom_to_fit_curve")
    finally:
        for index in hidden:
            tree.setData(index, True, k.TREE_CURVE_VISIBLE)
    ui.zoom_time(min(keys), max(keys))
    return True
