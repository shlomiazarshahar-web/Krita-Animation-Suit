"""The Krita side of run.py: runs a test script, writes result.txt, closes Krita.

A script is a generator: it yields the milliseconds to wait. Krita 5.2 selects a new
active layer only after the script really returns to the event loop, so the helpers
that open a document or change the layer are generators too: `yield from` them.
Everywhere else wait() is enough.
"""
import faulthandler
import os
import traceback

from krita import Extension, Krita
from animator_tools import kritaui as k
from animator_tools.qt import *

HOME = os.path.expanduser("~")
faulthandler.enable()  # Shows in log.txt where a crash came from.


class Test:
    """What a test script gets: the document, the plugin's docker and checks."""

    def __init__(self):
        self.app = Krita.instance()
        self.window = self.app.activeWindow()
        self.output = open(HOME + "/result.txt", "w")
        self.failures = 0

    def log(self, text):
        self.output.write("%s\n" % text)
        self.output.flush()

    def check(self, name, got, expected=True):
        good = same(got, expected)
        self.failures += not good
        self.log("ok      " + name if good else
                 "FAILED  %s\n        got      %s\n        expected %s"
                 % (name, got, expected))

    def wait(self, milliseconds=150):
        loop = QEventLoop()
        QTimer.singleShot(milliseconds, loop.quit)
        getattr(loop, "exec_", getattr(loop, "exec", None))()

    def new_document(self, layers=("one",)):
        """A document with paint layers, bottom one first. Returns its nodes."""
        self.document = self.app.createDocument(200, 200, "test", "RGBA", "U8", "", 72.0)
        self.window.addView(self.document)
        yield 500
        root, nodes = self.document.rootNode(), []
        for name in layers:
            node = self.document.createNode(name, "paintlayer")
            node.setPixelData(bytes((0, 0, 255, 255)) * 400, 20, 20, 20, 20)
            root.addChildNode(node, None)
            nodes.append(node)
        self.document.setFullClipRangeEndTime(60)
        yield 150
        self.docker = next(d for d in self.window.dockers()
                           if d.windowTitle() == "Animator Tools")
        while self.docker.ui is None:
            yield 150
        self.ui, self.undo = self.docker.ui, self.docker.undo
        return nodes

    def add_mask(self, node, name="mask"):
        """A Transform Mask with a key on frame 0 in all of its channels."""
        mask = self.document.createTransformMask(name)
        node.addChildNode(mask, None)
        yield 150
        yield from self.activate(mask)
        self.document.setCurrentTime(0)
        self.wait()
        k.trigger("add_scalar_keyframes")
        self.wait()
        return mask

    def activate(self, node):
        self.document.setActiveNode(node)
        yield 300

    def row(self, channel):
        for row in self.ui.rows():
            if self.ui.get(row, 0, k.CHANNEL_ID) == channel:
                return row
        raise KeyError(channel)

    def curves(self):
        """Everything in the curves docker, as plain values that can be compared."""
        result = {}
        for row in self.ui.rows():
            result[self.ui.get(row, 0, k.CHANNEL_ID)] = [
                self.key(row, time) for time in self.ui.key_times(row)]
        return result

    def key(self, row, time):
        get, point = self.ui.get, lambda p: p and (p.x(), p.y())
        return (time, get(row, time, k.SCALAR_VALUE), get(row, time, k.INTERPOLATION),
                get(row, time, k.TANGENTS_MODE), point(get(row, time, k.LEFT_TANGENT)),
                point(get(row, time, k.RIGHT_TANGENT)))

    def select(self, keys):
        """Select [(row, time)] in the curves docker."""
        selection = QItemSelection()
        for row, time in keys:
            index = self.ui.model.index(row, time)
            selection.select(index, index)
        self.ui.curves.selectionModel().select(selection, k.CLEAR_AND_SELECT)

    def press(self, action):
        """Undo or redo the way the user does, and wait for it to finish."""
        before = self.undo._row()
        for _ in range(50):  # Krita ignores it while the image is still updating.
            self.document.waitForDone()
            self.app.action(action).trigger()
            if self.undo._row() != before:
                break
            self.wait(50)
        self.wait()
        self.document.waitForDone()
        self.wait()

    def screenshot(self, widget, name):
        widget.grab().save("%s/%s.png" % (HOME, name))


def write(t, edit):
    """Run edit() as one command that can be undone and redone."""
    with t.undo:
        t.ui.edit_curves(edit)


def same(a, b):
    """Equality that ignores rounding of numbers."""
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) < 1e-3
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[key], b[key]) for key in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(map(same, a, b))
    return a == b


class Harness(Extension):

    def setup(self):
        pass

    started = False

    def createActions(self, window):
        # Called again for every window that a test opens.
        if not self.started:
            self.started = True
            QTimer.singleShot(3000, self.run)

    def run(self):
        self.test = Test()
        scope = {}
        with open(HOME + "/script.py") as f:
            code = f.read()

        def steps():
            exec(compile(code, "script.py", "exec"), scope)
            yield from scope["run"](self.test)
        self.steps = steps()
        self.step()

    def step(self):
        try:
            QTimer.singleShot(next(self.steps), self.step)
            return
        except StopIteration:
            pass
        except Exception:
            self.test.failures += 1
            self.test.log("FAILED\n" + traceback.format_exc())
        self.test.log("DONE, %d failed" % self.test.failures)
        os._exit(0)


Krita.instance().addExtension(Harness(Krita.instance()))
