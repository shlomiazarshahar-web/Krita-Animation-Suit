"""Makes Krita's shortcuts work while the keyboard is set to Hebrew.

Krita looks shortcuts up by the typed character, so B with a Hebrew layout is not B.
This reads the physical key instead, and runs what that key does in an English layout.
"""
from .qt import *

# Physical keys by scan code (set 1, as on Windows), with their US English character.
_ROWS = ((0x10, "QWERTYUIOP[]"), (0x1E, "ASDFGHJKL;'`"), (0x2B, "\\ZXCVBNM,./"))
LATIN = {start + i: ord(char) for start, row in _ROWS for i, char in enumerate(row)}
# Linux reports the same codes, 8 higher.
SCAN_OFFSET = {"windows": 0, "xcb": 8, "wayland": 8}.get(QGuiApplication.platformName())

TEXT_WIDGETS = (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)


def _is_hebrew(key):
    return 0x0590 <= key <= 0x05FF


class HebrewShortcuts(QObject):
    """Watches the keys of the widget that has the focus, and of no other."""

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.enabled = True
        self.hebrew = False
        self.busy = False
        self.held = {}
        self.widget = None
        QApplication.instance().focusChanged.connect(self._focus_changed)
        self._focus_changed(None, QApplication.focusWidget())

    def _focus_changed(self, _, widget):
        if self.widget is not None:
            try:
                self.widget.removeEventFilter(self)
            except RuntimeError:
                pass  # The widget was deleted.
        self.widget = None
        self.held.clear()
        if widget is not None and widget.window() == self.main_window or (
                widget is not None and isinstance(widget.window(), QDockWidget)
                and widget.window().parent() == self.main_window):
            self.widget = widget
            widget.installEventFilter(self)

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
        if latin is None:
            return None
        if _is_hebrew(key):
            self.hebrew = True
        elif 0x41 <= key <= 0x5A and not event.modifiers():
            self.hebrew = False
        # Some keys type punctuation in Hebrew, such as / on the Q key.
        hebrew = self.hebrew
        locale = QGuiApplication.inputMethod().locale().language()
        if locale == QLocale.Language.Hebrew:
            hebrew = True
        elif locale != QLocale.Language.C:
            hebrew = _is_hebrew(key)
        return latin if hebrew and latin != key else None

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress,
                        QEvent.Type.KeyRelease) or self.busy or not self.enabled:
            return False
        if kind == QEvent.Type.KeyRelease:
            latin = self.held.get(event.nativeScanCode())
            if latin is None:
                return False
            if not event.isAutoRepeat():
                del self.held[event.nativeScanCode()]
            self._send(widget, kind, latin, event)
            return True
        latin = self._latin_key(event)
        if latin is None or self._takes_text(widget):
            return False
        if kind == QEvent.Type.ShortcutOverride:
            # Stops a shortcut of the Hebrew character. The key press follows.
            event.accept()
            return True
        # Qt looks for a shortcut of the new key before it delivers the key press.
        self.held[event.nativeScanCode()] = latin
        self._send(widget, kind, latin, event)
        event.accept()
        return True

    def _send(self, widget, kind, latin, event):
        text = chr(latin)
        if not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            text = text.lower()
        copy = QKeyEvent(kind, latin, event.modifiers(), text, event.isAutoRepeat())
        self.busy = True
        try:
            QApplication.sendEvent(widget, copy)
        finally:
            self.busy = False
