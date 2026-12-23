"""Runs the script named in KAS_TEST once Krita's window is ready, then quits.

A line that starts with "# STEP" splits a script. Krita handles some changes, such as a
new active layer in 5.2, only after a script has returned to Krita's own event loop.
"""
import faulthandler
import os
import re
import sys
import traceback

from krita import Extension, Krita

from animator_tools.qt import QTimer


class Driver(Extension):

    def setup(self):
        pass

    def createActions(self, window):
        QTimer.singleShot(2500, self.start)

    def start(self):
        # Krita shows a dialog for an error in a plugin, and the script would hang.
        sys.excepthook = self.error
        # Says where the script is if it hangs or crashes.
        faulthandler.enable()
        faulthandler.dump_traceback_later(80, exit=True)
        self.path = os.environ["KAS_TEST"]
        sys.path.insert(0, os.path.dirname(self.path))
        self.names = {"__name__": "__main__"}
        with open(self.path) as source:
            self.steps = re.split(r"(?m)^(?=# STEP)", source.read())
        self.line = 0
        self.next()

    def error(self, *error):
        traceback.print_exception(*error)
        import helpers
        helpers.failures += 1

    def next(self):
        step = self.steps.pop(0)
        try:
            # Blank lines in front keep the line numbers right in error messages.
            exec(compile("\n" * self.line + step, self.path, "exec"), self.names)
        except Exception:
            self.error(*sys.exc_info())
            self.steps = []
        self.line += step.count("\n")
        if self.steps:
            QTimer.singleShot(400, self.next)
            return
        import helpers
        status = "PASS" if helpers.failures == 0 else "FAIL"
        print("RESULT", status, os.path.basename(self.path), flush=True)
        os._exit(status != "PASS")


Krita.instance().addExtension(Driver(Krita.instance()))
