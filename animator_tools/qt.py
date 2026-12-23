"""Qt imports that work on Krita 5.3 (PyQt5) and Krita 6 (PyQt6)."""
try:
    from PyQt5.QtCore import *
    from PyQt5.QtGui import *
    from PyQt5.QtWidgets import *
    QT6 = False
except ImportError:
    from PyQt6.QtCore import *
    from PyQt6.QtGui import *
    from PyQt6.QtWidgets import *
    QT6 = True


def event_pos(event):
    """Mouse position of an event as QPointF, on both Qt versions."""
    return event.position() if QT6 else event.localPos()
