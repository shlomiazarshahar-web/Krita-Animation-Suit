"""Makes Krita's shortcuts work while the keyboard is set to Hebrew.

Krita looks shortcuts up by the typed character, so B with a Hebrew layout is not B.
This reads the physical key instead, and runs what that key does in an English layout.
"""
from .qt import *

# Physical keys by scan code (set 1, as on Windows), with their US English character.
_ROWS = ((0x10, "QWERTYUIOP[]"), (0x1E, "ASDFGHJKL;'`"), (0x2B, "\\ZXCVBNM,./"))
LATIN = {start + i: ord(char) for start, row in _ROWS for i, char in enumerate(row)}
ON_WINDOWS = QGuiApplication.platformName() == "windows"
# Linux reports the same codes, 8 higher.
SCAN_OFFSET = {"windows": 0, "xcb": 8, "wayland": 8}.get(QGuiApplication.platformName())

try:
    import ctypes
    _get_layout = ctypes.WinDLL("user32").GetKeyboardLayout
    _get_layout.argtypes = [ctypes.c_uint32]
    _get_layout.restype = ctypes.c_size_t
except (ImportError, AttributeError, OSError):
    _get_layout = None  # Not Windows.

TEXT_WIDGETS = (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)


def _is_hebrew(key):
    return 0x0590 <= key <= 0x05FF


def _windows_layout_is_hebrew():
    """Whether Windows types Hebrew now, or None if it cannot be asked."""
    if _get_layout is None:
        return None
    language = _get_layout(0) & 0x3FF
    return language == 0x0D if language else None


class HebrewShortcuts(QObject):
    """Watches the keys of the widget that has the focus, and of no other."""

    translated = pyqtSignal(str, str)  # The English key, and what it ran.

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.enabled = True
        self.hebrew = False
        self.busy = False
        self.held = {}
        self.widget = None
        QApplication.instance().focusChanged.connect(self.attach)
        self.attach()

    def attach(self, *_):
        """Follow the focus. Without a focus widget, Qt sends keys to the window."""
        widget = QApplication.focusWidget()
        if widget is None and QApplication.activeWindow() == self.main_window:
            widget = self.main_window
        if widget is not None and not self._belongs(widget):
            widget = None
        if widget is self.widget:
            return
        if self.widget is not None:
            try:
                self.widget.removeEventFilter(self)
            except RuntimeError:
                pass  # The widget was deleted.
        self.held.clear()
        self.widget = widget
        if widget is not None:
            widget.installEventFilter(self)

    def _belongs(self, widget):
        """In the main window, a floating docker or a detached canvas, not in a dialog."""
        window = widget.window()
        if isinstance(window, (QDialog, QMenu)):
            return False
        while window is not None and window != self.main_window:
            window = window.parent()
        return window is not None

    def _takes_text(self, widget):
        if isinstance(widget, TEXT_WIDGETS) or "Quick" in widget.metaObject().className():
            return True
        if isinstance(widget, QComboBox) and widget.isEditable():
            return True
        if "Canvas" in widget.metaObject().className():
            for button in self.main_window.findChildren(QToolButton, "SvgTextTool"):
                if button.isChecked():
                    return True
        return False

    def _latin_key(self, event):
        """The key in an English layout, or None if nothing has to change."""
        if SCAN_OFFSET is None:
            return None
        key = event.key()
        latin = LATIN.get(event.nativeScanCode() - SCAN_OFFSET)
        if ON_WINDOWS and 0x41 <= event.nativeVirtualKey() <= 0x5A:
            # The same letter in every layout. Tablet buttons may send no scan code.
            latin = event.nativeVirtualKey()
        if latin is None:
            return None
        if _is_hebrew(key):
            self.hebrew = True
        elif 0x41 <= key <= 0x5A and not event.modifiers():
            self.hebrew = False
        # Some keys type punctuation in Hebrew, such as / on the Q key.
        hebrew = _windows_layout_is_hebrew()
        if hebrew is None:
            hebrew = self.hebrew or (QGuiApplication.inputMethod().locale().language()
                                     == QLocale.Language.Hebrew)
        if not hebrew and not _is_hebrew(key):
            return None
        # Windows reports Ctrl+Z as Z also in Hebrew, but Qt then looks for a shortcut
        # of the Hebrew letter and finds none. So keys with a modifier are handled too.
        held = event.modifiers() & (Qt.KeyboardModifier.ControlModifier
                                    | Qt.KeyboardModifier.AltModifier
                                    | Qt.KeyboardModifier.ShiftModifier)
        return latin if latin != key or held else None

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress,
                        QEvent.Type.KeyRelease) or self.busy or not self.enabled:
            return False
        if kind == QEvent.Type.KeyRelease:
            latin = self.held.get(event.nativeVirtualKey())
            if latin is None:
                return False
            if not event.isAutoRepeat():
                del self.held[event.nativeVirtualKey()]
            self._send(widget, kind, latin, event)
            return True
        latin = self._latin_key(event)
        if latin is None or self._takes_text(widget):
            return False
        if kind == QEvent.Type.ShortcutOverride:
            # Stops a shortcut of the Hebrew character. The key press follows.
            event.accept()
            return True
        self.held[event.nativeVirtualKey()] = latin
        name = self._sequence(latin, event.modifiers())
        self.translated.emit(name, self._press(widget, latin, event, name))
        event.accept()
        return True

    def _press(self, widget, latin, event, name):
        """What Qt does for a key press: the widget may claim it, then shortcuts run.

        Not left to Qt, which looks shortcuts up by the keyboard layout on Windows.
        """
        if self._send(widget, QEvent.Type.ShortcutOverride, latin, event):
            self._send(widget, QEvent.Type.KeyPress, latin, event)
            return "used by the panel in focus"
        action = self._action(QKeySequence(name), widget)
        if action is None:
            self._send(widget, QEvent.Type.KeyPress, latin, event)
            return "no shortcut"
        if not event.isAutoRepeat() or action.autoRepeat():
            # Run it after this event, because it may open a dialog.
            QTimer.singleShot(0, action.trigger)
        return action.text().replace("&", "") or action.objectName()

    def _action(self, sequence, widget):
        """The enabled action that has this shortcut where the focus is."""
        local = (Qt.ShortcutContext.WidgetShortcut,
                 Qt.ShortcutContext.WidgetWithChildrenShortcut)
        while widget is not None:
            for action in widget.actions():
                if (action.isEnabled() and action.shortcutContext() in local
                        and sequence in action.shortcuts()):
                    return action
            widget = widget.parentWidget()
        for action in self.main_window.actions():
            if (action.isEnabled() and action.shortcutContext() not in local
                    and sequence in action.shortcuts()):
                return action
        return None

    def _sequence(self, latin, modifiers):
        return "".join(part for flag, part in (
            (Qt.KeyboardModifier.ControlModifier, "Ctrl+"),
            (Qt.KeyboardModifier.AltModifier, "Alt+"),
            (Qt.KeyboardModifier.ShiftModifier, "Shift+")) if modifiers & flag) + chr(latin)

    def _send(self, widget, kind, latin, event):
        """Deliver the event with the English key. True if the widget took it."""
        modifiers = event.modifiers()
        text = chr(latin)
        if not modifiers & Qt.KeyboardModifier.ShiftModifier:
            text = text.lower()
        copy = QKeyEvent(kind, latin, modifiers, text, event.isAutoRepeat())
        if kind == QEvent.Type.ShortcutOverride:
            copy.ignore()
        self.busy = True
        try:
            QApplication.sendEvent(widget, copy)
        finally:
            self.busy = False
        return copy.isAccepted()
