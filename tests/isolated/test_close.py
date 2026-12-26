"""Closing a document or a window leaves no call behind that needs what is gone.

Closing Krita itself deletes the window in the same way, but ends the test with it.
"""
import sys
import traceback

from animator_tools import overlap
from animator_tools.qt import *


def start_overlap(t, nodes):
    overlap.overlap(t.ui, t.undo, t.document, nodes, 2, False, lambda message: None)
    t.document.setModified(False)


def run(t):
    errors = []
    sys.excepthook = lambda *error: errors.append(
        "".join(traceback.format_exception(*error)))
    first = t.window

    nodes = yield from t.new_document(("one", "two"))
    start_overlap(t, nodes)
    t.document.close()
    yield 1000
    t.check("no error after a document is closed during Overlap", errors, [])
    errors.clear()

    nodes = yield from t.new_document(("one", "two"))
    yield from t.add_mask(nodes[1])
    for name in ("normalize", "ghosts", "trail", "shift_trace"):
        t.docker.checks[name].setChecked(True)
    yield 300
    second = t.app.openWindow()
    second.qwindow().show()
    yield 2000
    history = t.ui.history
    start_overlap(t, nodes)
    first.qwindow().close()
    yield 1500
    try:
        history.objectName()
        deleted = False
    except RuntimeError:
        deleted = True
    t.check("the first window is deleted", deleted)
    t.check("no error after a window is closed", errors, [])
    errors.clear()

    t.window = second
    yield from t.new_document()
    t.app.action("edit_undo").trigger()
    t.wait(500)
    t.app.action("edit_redo").trigger()
    t.wait(500)
    t.check("no error from undo in the other window", errors, [])
