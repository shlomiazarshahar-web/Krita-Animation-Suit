"""Overlap: delays the animation of each selected layer a little more than the last.

The curves docker knows only the selected layers, and not the masks on them. So this
moves frames in the timeline, which can move everything a layer has in one command.
"""
from . import kritaui as k
from .qt import QByteArray, QDataStream, QIODevice, QMimeData, Qt, QTimer


def layer_order(root):
    """All nodes below a node, from the top of the Layers docker to the bottom."""
    result = []
    for child in reversed(root.childNodes()):
        result.append(child)
        result += layer_order(child)
    return result


def _parts(node, selected):
    """A node with its masks and children, without those that are selected themselves."""
    result = [node]
    for child in reversed(node.childNodes()):
        if child.uniqueId() not in selected:
            result += _parts(child, selected)
    return result


def _timeline_rows(ui, document):
    """{node id: row}, or None when the timeline does not show what is expected."""
    model, active = ui.timeline.model(), document.activeNode()
    nodes = [node for node in layer_order(document.rootNode())
             if node.isPinnedToTimeline()
             or active is not None and node.uniqueId() == active.uniqueId()]
    # The tool tip has the full name.
    names = [model.headerData(row, Qt.Orientation.Vertical, Qt.ItemDataRole.ToolTipRole)
             for row in range(model.rowCount())]
    if names != [node.name() for node in nodes]:
        return None
    return {node.uniqueId(): row for row, node in enumerate(nodes)}


def _key_frames(model, row):
    """(all frames with a key of any kind, those with a drawing)."""
    frames = range(model.columnCount())
    drawn = [t for t in frames if model.index(row, t).data(k.FRAME_EXISTS)]
    return ([t for t in frames if model.index(row, t).data(k.FRAME_EXISTS)
             or model.index(row, t).data(k.KEY_EXISTS)], drawn)


def _drop(ui, document, node, row, frames, offset, action):
    """Drop frames of a layer on the same layer, as a drag in the timeline does.

    The format is that of KisAnimTimelineFramesModel::mimeDataExtended.
    """
    def raw(uuid):
        return uuid.toRfc4122()

    data = QByteArray()
    stream = QDataStream(data, QIODevice.OpenModeFlag.WriteOnly)
    # The place of the drop, counted from the base, must be a frame that exists.
    base = max(-offset, 0)
    root = raw(document.rootNode().uniqueId())
    stream.writeInt32(root.size())
    stream.writeRawData(bytes(root))
    for number in (len(frames), row, base):
        stream.writeInt32(number)
    for t in frames:
        stream.writeInt32(0)
        stream.writeInt32(t - base)
        uuid = raw(node.uniqueId())
        stream.writeInt32(uuid.size())
        stream.writeRawData(bytes(uuid))
    stream.writeInt32(0)  # UndefinedPolicy: the drop action decides.
    mime = QMimeData()
    mime.setData("application/x-krita-frame", data)
    model = ui.timeline.model()
    model.dropMimeData(mime, action, -1, -1, model.index(row, base + offset))
    k.settle(document)


def overlap(ui, undo, document, nodes, step, from_bottom, say):
    """Move the animation of the n-th layer by n * step frames.

    Calls say(message) if there is something to tell. It works after a moment, because
    Krita updates the timeline only when the script has returned to the event loop.
    """
    selected = {node.uniqueId() for node in nodes}
    everything = layer_order(document.rootNode())
    order = [node for node in everything if node.uniqueId() in selected]
    if len(order) < 2:
        return say("Select two or more layers in the Layers docker first")
    if step == 0:
        return say("Set how many frames to move first")
    if from_bottom:
        order.reverse()
    groups = [_parts(node, selected) for node in order]
    wanted = {part.uniqueId() for parts in groups for part in parts}
    pinned = []

    def pin_next():
        # One at a time: Krita looks for the place of a new row as if all the pinned
        # layers were in its list already. With two it uses a wrong place, or crashes.
        for node in everything:
            if node.uniqueId() in wanted and not node.isPinnedToTimeline():
                pinned.append(node)
                node.setPinnedToTimeline(True)
                return True
        return False

    def go_on(tries=40):
        rows = _timeline_rows(ui, document)
        if rows is None and tries:
            QTimer.singleShot(50, lambda: go_on(tries - 1))
        elif rows is not None and pin_next():
            QTimer.singleShot(0, go_on)
        else:
            finish(rows)

    def finish(rows):
        message = "The timeline does not show the layers. Nothing was changed"
        try:
            if rows is not None:
                with ui.frames_up_to(document.animationLength(), ui.timeline):
                    message = _move(ui, undo, document, order, groups, rows, step)
        finally:
            for node in pinned:
                node.setPinnedToTimeline(False)
        if message:
            say(message)
    QTimer.singleShot(0, go_on)
    return None


def _move(ui, undo, document, order, groups, rows, step):
    model = ui.timeline.model()
    animated = []
    for node, parts in zip(order, groups):
        moves = []
        for part in parts:
            row = rows[part.uniqueId()]
            frames, drawn = _key_frames(model, row)
            # A single drawing on frame 0 is a still picture. There is nothing to delay.
            if frames and frames != [0] or frames == [0] and not drawn:
                moves.append((part, row, frames, drawn))
        if moves:
            animated.append((node, moves))
    if len(animated) < 2:
        return "Two or more of the selected layers need animation"
    for place, (_, moves) in enumerate(animated):
        for part, row, frames, _ in moves:
            if place and not model.index(row, 0).data(k.FRAME_EDITABLE):
                return '"%s" is locked or hidden' % part.name()
            if frames[0] + place * step < 0:
                return ('"%s" has a key on frame %d, so it cannot start %d frames earlier'
                        % (part.name(), frames[0], -place * step))
    with undo:
        ui.extend_animation(document, max(
            frames[-1] + place * step for place, (_, moves) in enumerate(animated)
            for _, _, frames, _ in moves))
        for place, (_, moves) in enumerate(animated):
            offset = place * step
            for part, row, frames, drawn in moves:
                if not offset:
                    continue
                _drop(ui, document, part, row, frames, offset, Qt.DropAction.MoveAction)
                if drawn and drawn[0] == 0:
                    # Krita leaves frame 0 blank. Show the first drawing from the start.
                    _drop(ui, document, part, row, [offset], -offset,
                          Qt.DropAction.LinkAction)
    return None
