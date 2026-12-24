"""Every default shortcut has one owner in Krita, and runs its tool, also in Hebrew."""
import xml.dom.minidom
import animator_tools
from animator_tools import layout
actions_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    animator_tools.__file__))), "actions", "animator_tools.action")
defaults = {}
for entry in xml.dom.minidom.parse(actions_file).getElementsByTagName("Action"):
    text = entry.getElementsByTagName("shortcut")[0].firstChild
    if text:
        defaults[entry.getAttribute("name")] = text.data
owners = {}
for action in A.actions():
    for keys in action.shortcuts():
        owners.setdefault(keys.toString(), []).append(action.objectName())
for name, keys in defaults.items():
    ck("%s belongs only to %s" % (keys, name), owners.get(keys) == [name], owners.get(keys))

ran = []
listeners = {name: (lambda *_, n=name: ran.append(n)) for name in defaults}
for name, listener in listeners.items():
    A.action(name).triggered.connect(listener)
canvas = at._canvas_widget()
canvas.setFocus()
wait(200)
scans = {chr(latin): scan for scan, latin in layout.LATIN.items()}

def press_letter(letter, code, modifiers):
    for kind in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(canvas, QKeyEvent(
            kind, code, modifiers, scans[letter] + layout.SCAN_OFFSET, 0, 0, chr(code)))
    wait(250)
    d.waitForDone()

# The letters only. In a Hebrew layout the digits and arrows are the same keys.
none, shift = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier
for name, keys in defaults.items():
    if keys.startswith("Alt+"):
        continue
    # Shift types a Latin capital in some Hebrew layouts, and a Hebrew letter in others.
    for code in ((0x05D3,) if keys == "S" else (0x05D3, ord(keys[-1]))):
        at.hebrew.hebrew = True
        ran.clear()
        press_letter(keys[-1], code, none if keys == "S" else shift)
        ck("%s in Hebrew runs %s" % (keys, name), ran == [name], (ran, at.last_key.text()))
for name, listener in listeners.items():
    A.action(name).triggered.disconnect(listener)
for name, value in DEFAULTS.items():
    if name in at.checks:
        at.checks[name].setChecked(value)
at.hebrew.hebrew = False
