"""Closes Krita and opens it again."""
import os
import subprocess
import sys

from . import kritaui as k
from .qt import *

# Krita allows one copy of itself: a second one exits while the first still closes. So a
# small program outside Krita waits for the end of this one, and then starts the new one.
WINDOWS_SCRIPT = ("Wait-Process -Id $env:ANIMATOR_TOOLS_PID -ErrorAction SilentlyContinue; "
                  "Start-Process -FilePath $env:ANIMATOR_TOOLS_KRITA")
UNIX_SCRIPT = ('while kill -0 "$ANIMATOR_TOOLS_PID" 2>/dev/null; do sleep 0.2; done; '
               'exec "$ANIMATOR_TOOLS_KRITA"')


def _command():
    """The program that waits. None if this computer does not have it."""
    if sys.platform != "win32":
        return ["/bin/sh", "-c", UNIX_SCRIPT]
    shell = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32",
                         "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(shell):
        return None
    return [shell, "-NoProfile", "-NonInteractive", "-Command", WINDOWS_SCRIPT]


def start_after_exit(command):
    # In an AppImage, Krita's own path is gone when it ends.
    krita = os.path.normpath(os.environ.get("APPIMAGE")
                             or QCoreApplication.applicationFilePath())
    env = dict(os.environ, ANIMATOR_TOOLS_PID=str(os.getpid()), ANIMATOR_TOOLS_KRITA=krita)
    options = {"start_new_session": True}
    if sys.platform == "win32":
        options = {"creationflags": subprocess.CREATE_NO_WINDOW}
    subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, **options)


class Restarter(QObject):
    """There is one for all of Krita's windows, and it outlives them."""

    message = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.command = None
        QCoreApplication.instance().aboutToQuit.connect(self._quitting)

    def request(self):
        # The button that was clicked goes away with its window, so let the click end first.
        QTimer.singleShot(0, self._close)

    def _close(self):
        if self.command is not None:
            return  # Krita is already asking about a document.
        self.command = _command()
        if self.command is None:
            self.message.emit("Krita can't open itself again on this computer. "
                              "Close it and open it yourself")
            return
        # Krita asks about unsaved documents here, and stays open after Cancel.
        k.trigger("file_quit")
        if any(isinstance(widget, QMainWindow) and widget.isVisible()
               for widget in QApplication.topLevelWidgets()):
            self.command = None
            self.message.emit("Krita was not closed, so it did not restart")

    def _quitting(self):
        if self.command is not None:
            start_after_exit(self.command)


restarter = Restarter()
