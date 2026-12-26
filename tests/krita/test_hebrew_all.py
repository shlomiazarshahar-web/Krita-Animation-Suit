"""Every shortcut of Krita finds its action in a Hebrew layout, wherever the focus is."""
from animator_tools import layout
hebrew = at.hebrew
canvas = at._canvas_widget()
none, shift = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier
ctrl, alt = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.AltModifier
scans = {chr(latin): scan for scan, latin in layout.LATIN.items()}
UNSHIFTED = {typed: key for key, typed in layout.SHIFTED.items()}

def press(widget, letter, modifiers=none, code=0x05D3):
    for kind in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(widget, QKeyEvent(
            kind, code, modifiers, scans[letter] + layout.SCAN_OFFSET, 0, 0,
            chr(code) if modifiers in (none, shift) else ""))
    wait(250)
    d.waitForDone()

# --- every shortcut, without running it
main = set(qw.actions())
checked, missing, elsewhere = 0, [], []
for action in set(qw.findChildren(QAction)) | set(A.actions()):
    local = action.shortcutContext() in (Qt.ShortcutContext.WidgetShortcut,
                                         Qt.ShortcutContext.WidgetWithChildrenShortcut)
    for sequence in action.shortcuts():
        text = sequence.toString()
        letter = text[-1:]
        if ", " in text or (len(text) > 1 and text[-2] != "+"):
            continue  # Several strokes, or a key like F5 that has no letter.
        modifiers = none
        for part, flag in (("Ctrl+", ctrl), ("Alt+", alt), ("Shift+", shift)):
            if part in text:
                modifiers |= flag
        if letter in UNSHIFTED:
            letter, modifiers = UNSHIFTED[letter], modifiers | shift
        if letter not in scans:
            continue  # Digits, - and = are the same keys in Hebrew.
        if local or action not in main:
            elsewhere.append((text, action.objectName() or action.text(), local))
            continue
        checked += 1
        was = action.isEnabled()
        action.setEnabled(True)
        found = hebrew._action(hebrew._sequences(ord(letter), modifiers), canvas)
        action.setEnabled(was)
        if found is None or sequence not in found.shortcuts():
            missing.append((text, action.objectName(), found and found.objectName()))
print("checked", checked, "shortcuts of the main window")
print("not in the main window:", elsewhere)
ck("every shortcut finds its action", checked > 100 and not missing, missing)

# --- where the focus is
ran = []
brush, undo = A.action("KritaShape/KisToolBrush"), A.action("edit_undo")
listen_brush, listen_undo = lambda *_: ran.append("brush"), lambda *_: ran.append("undo")
brush.triggered.connect(listen_brush); undo.triggered.connect(listen_undo)
undo.setEnabled(True)
slider = next(w for w in qw.findChildren(QAbstractSpinBox)
              if w.isVisible() and w.isEnabled() and "Slider" in w.metaObject().className())
slider.setFocus(); wait(100)
line = slider.findChild(QLineEdit)
ck("a slider is read-only until it is edited", line.isReadOnly())
before = line.text()
press(slider, "B"); ck("B from a slider", ran == ["brush"] and line.text() == before, (ran, line.text()))

box = QLineEdit(at.widget()); box.setText("abc"); box.show(); box.setFocus(); wait(100)
ran.clear()
press(box, "B", code=0x05E0); ck("a text box types Hebrew", box.text() == "abc\u05e0" and not ran, (box.text(), ran))
box.setText("abc"); box.selectAll(); QApplication.clipboard().setText("")
press(box, "C", ctrl); ck("Ctrl+C copies the text", QApplication.clipboard().text() == "abc")
press(box, "X", ctrl); ck("Ctrl+X cuts the text", box.text() == "")
press(box, "V", ctrl); ck("Ctrl+V pastes the text", box.text() == "abc")
press(box, "Z", ctrl); ck("Ctrl+Z belongs to the text box", ran == [] and box.text() == "", (ran, box.text()))
grid = A.action("view_grid"); shown = grid.isChecked()
press(box, "'", ctrl | shift); ck("Ctrl+Shift+' from a text box shows the grid", grid.isChecked() != shown, at.last_key.text())
press(box, "'", ctrl | shift)
press(box, "B", alt); ck("an unused Alt key types nothing", box.text() == "", box.text())
box.deleteLater()

# --- the text tool, before a text is edited
canvas.setFocus(); wait(100)
qw.findChild(QToolButton, "SvgTextTool").click(); wait(400); canvas.setFocus(); wait(100)
ran.clear()
press(canvas, "B"); ck("B leaves the text tool", ran == ["brush"], (ran, canvas.inputMethodQuery(Qt.InputMethodQuery.ImEnabled)))
if QT6:  # Krita 5.2 edits text in a dialog.
    vector = d.createVectorLayer("text")
    root.addChildNode(vector, None); d.setActiveNode(vector); d.waitForDone(); wait(300)
    qw.findChild(QToolButton, "SvgTextTool").click(); wait(300)
    shape = vector.addShapesFromSvg('<svg><text x="50" y="50">ab</text></svg>')[0]
    shape.select(); wait(300); canvas.setFocus(); wait(100)
    ran.clear()
    press(canvas, "B", code=0x05E0)
    ck("a text on the canvas gets Hebrew", "\u05e0" in shape.toSvg() and not ran, (shape.toSvg(), ran))
    press(canvas, "Z", ctrl); ck("Ctrl+Z works while editing a text", ran == ["undo"], ran)
    brush.trigger()
brush.triggered.disconnect(listen_brush); undo.triggered.disconnect(listen_undo)
