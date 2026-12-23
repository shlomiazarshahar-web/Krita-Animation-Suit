"""Switches all curves of the document between Blocking (hold) and Spline.

What the curves were before is saved in the document, so that the switch back also
works after the file was closed. Whether the curves are in blocking now is read from
the curves themselves, because undo does not change the saved record.
"""
import json

from . import kritaui as k
from .poses import is_locked, smooth_handles
from .qt import QByteArray

ANNOTATION = "animator_tools_blocking"


def is_blocked(record, scan):
    """True if keys that were not hold before the switch are all hold now.

    Both are {layer id: {channel: {time: interpolation}}}.
    """
    found = False
    for layer, channels in record.items():
        for channel, keys in channels.items():
            now = scan.get(layer, {}).get(channel, {})
            for time, style in keys.items():
                if style != k.CONSTANT and time in now:
                    if now[time] != k.CONSTANT:
                        return False
                    found = True
    return found


def restored_styles(saved, now):
    """{time: interpolation} of a curve after the switch to Spline.

    A key that was added during blocking gets the style of the key before it.
    """
    result, last = {}, None
    for time in sorted(now):
        if time in saved:
            last = saved[time]
        elif last is None:
            last = next((saved[t] for t in sorted(saved) if t > time and t in now),
                        k.BEZIER)
        result[time] = last
    return result


def _load(document):
    try:
        data = json.loads(bytes(document.annotation(ANNOTATION)).decode())
        return {layer: {channel: {int(t): style for t, style in keys.items()}
                        for channel, keys in channels.items()}
                for layer, channels in data.items()}
    except ValueError:
        return {}


def _save(document, record):
    document.setAnnotation(ANNOTATION, "Animator Tools curves before blocking",
                           QByteArray(json.dumps(record).encode()))


def _animated(node):
    result = [node] if node.animated() else []
    for child in node.childNodes():
        result += _animated(child)
    return result


def _scan(ui, rows):
    return {channel: {t: ui.get(row, t, k.INTERPOLATION) for t in ui.key_times(row)}
            for channel, row in rows.items()}


def _hold(ui, rows, scan):
    """Returns the edit that makes curves hold, or None if they already do."""
    todo = [(rows[channel], t) for channel, keys in scan.items()
            for t, style in keys.items() if style != k.CONSTANT]

    def edit():
        for row, t in todo:
            ui.set(row, t, k.INTERPOLATION, k.CONSTANT)
    return edit if todo else None


def _spline(ui, rows, scan, record):
    """Returns the edit that brings curves back, or None if nothing changes."""
    todo = []
    for channel, now in scan.items():
        saved = record.get(channel)
        if saved is None:
            continue
        for t, style in restored_styles(saved, now).items():
            # Any other key got its style from the user during blocking.
            if (now[t] == k.CONSTANT != style
                    or t not in saved and now[t] == k.LINEAR):
                todo.append((rows[channel], t, style, t not in saved))

    def edit():
        for row, t, style, _ in todo:
            if ui.get(row, t, k.INTERPOLATION) != style:
                ui.set(row, t, k.INTERPOLATION, style)
        for row, t, style, is_new in todo:
            if is_new and style == k.BEZIER:
                handles = [ui.get(row, t, role)
                           for role in (k.LEFT_TANGENT, k.RIGHT_TANGENT)]
                # A key that was moved in time brought its handles along.
                if all(h is None or h.isNull() for h in handles):
                    smooth_handles(ui, row, t)
    return edit if todo else None


def switch(ui, undo, document):
    """Returns a message that says which of the two is on now, or what is missing."""
    nodes = _animated(document.rootNode())
    locked = [node for node in nodes if is_locked(node)]
    nodes = [node for node in nodes if not is_locked(node)]
    ids = {}
    with ui.keep_layer_selection(document):
        scan = {}
        for node in nodes:
            rows = ui.show_layer(document, node)
            if rows is None:
                return "Krita did not show the curves of \"%s\"" % node.name()
            curves = _scan(ui, rows)
            if any(curves.values()):
                ident = node.uniqueId().toString()
                ids[ident] = node
                scan[ident] = curves
        if not scan:
            return ("The animated layers are locked" if locked
                    else "There are no curves in this document")
        record = _load(document)
        styles = [style for channels in scan.values() for keys in channels.values()
                  for style in keys.values()]
        to_spline = is_blocked(record, scan)
        if not to_spline and all(style == k.CONSTANT for style in styles):
            # Curves that were always hold have nothing to go back to.
            to_spline = True
            record = {ident: {channel: {} for channel in channels}
                      for ident, channels in scan.items()}
        elif not to_spline:
            _save(document, scan)
        with undo:
            for ident, node in ids.items():
                rows = ui.show_layer(document, node)
                if to_spline:
                    edit = _spline(ui, rows, scan[ident], record.get(ident, {}))
                else:
                    edit = _hold(ui, rows, scan[ident])
                if edit is not None:
                    ui.edit_curves(edit)
    text = "Spline" if to_spline else "Blocking"
    if locked:
        text += ". Locked layers did not change: %d" % len(locked)
    return text


def hold_new_keys(ui, document, node, time):
    """Make keys that were just added hold as well, if their layer is in blocking."""
    if node is None:
        return
    ident = node.uniqueId().toString()
    record = _load(document).get(ident)
    if not record:
        return
    k.settle(document)
    layers = ui.curve_layers()
    if len(layers) != 1:
        return
    rows = layers[0][1]
    scan = _scan(ui, rows)
    others = {channel: {t: style for t, style in keys.items() if t != time}
              for channel, keys in scan.items()}
    if is_blocked({ident: record}, {ident: others}):
        added = {channel: {time: keys[time]} for channel, keys in scan.items()
                 if time in keys}
        edit = _hold(ui, rows, added)
        if edit is not None:
            ui.edit_curves(edit)
