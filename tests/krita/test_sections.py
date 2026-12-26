"""Opening and closing the sections of the panel."""
import json
from animator_tools.docker import AnimatorToolsDocker
from animator_tools.qt import QPushButton, QToolButton

def click(section, shift=False):
    pos = section.header.rect().center()
    mod = Qt.KeyboardModifier.ShiftModifier if shift else Qt.KeyboardModifier.NoModifier
    for kind, buttons in ((QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
                          (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
        QApplication.sendEvent(section.header, QMouseEvent(
            kind, QPointF(pos), QPointF(section.header.mapToGlobal(pos)),
            Qt.MouseButton.LeftButton, buttons, mod))
    wait(50)
def opened(): return [t for t, s in at.sections.items() if s.is_open]
def shown(): return [t for t, s in at.sections.items() if s.content.isVisible()]
def saved(): return json.loads(Krita.instance().readSetting("animator_tools", "options", "{}"))["open_sections"]
def button(panel, text): return [b for b in panel.findChildren(QPushButton) if b.text() == text][0]

for s in at.sections.values(): s.set_open(False)
wait(100)
out = os.environ["HOME"]
at.grab().save(os.path.join(out, "sections_closed.png"))
ck("every group is a section", len(at.sections) == 9, list(at.sections))
ck("closed sections hide their tools", not shown() and not button(at, "Set Key").isVisible())
loose = [b.text() for b in at.findChildren(QPushButton) if b.text() != "Restart Krita"
         and not any(s.isAncestorOf(b) for s in at.sections.values())]
ck("no tool outside a section", not loose, loose)

click(at.sections["Curves"])
ck("a click opens only that one", opened() == shown() == ["Curves"], (opened(), shown()))
ck("it is saved", saved() == ["Curves"], saved())
click(at.sections["Poses"])
at.grab().save(os.path.join(out, "sections_open.png"))
ck("two are open", shown() == ["Curves", "Poses"], shown())

fresh = AnimatorToolsDocker()
ck("a new panel opens the same ones",
   [t for t, s in fresh.sections.items() if s.is_open] == ["Curves", "Poses"])
fresh.timer.stop(); fresh.deleteLater()

click(at.sections["Curves"])
ck("a second click closes it", shown() == saved() == ["Poses"], (shown(), saved()))
click(at.sections["Frames"], shift=True)
ck("Shift opens all", shown() == saved() == list(at.sections), shown())
click(at.sections["Frames"], shift=True)
ck("Shift closes all", not shown() and saved() == [], shown())

poses_, curves_ = at.sections["Poses"], at.sections["Curves"]
curves_.separate.click(); wait(300)
dock = curves_.docker
ck("a section opens in its own window", dock.isVisible() and dock.isFloating()
   and shown() == ["Curves"] and dock.isAncestorOf(curves_.content))
ck("on the screen", qw.screen().geometry().contains(dock.geometry()), dock.geometry())
ck("that is saved", at.settings["separate_sections"] == ["Curves"])
click(poses_); poses_.separate.click(); wait(300)
ck("two are out", at.settings["separate_sections"] == ["Curves", "Poses"])
qw.screen().grabWindow(0).save(os.path.join(out, "sections_out.png"))
before = at.settings["normalize"]
button(dock, "Frame").click(); at.checks["normalize"].click()
ck("its tools work there", at.settings["normalize"] != before)
curves_.docker.hide(); wait(50)
ck("hiding it, as Krita does with Tab, keeps it out", curves_.docker is dock)
click(curves_)
ck("a click on its title shows it", dock.isVisible())
dock.setFloating(False); wait(200)
ck("it can be docked", dock.isVisible() and not dock.isFloating())
qw.screen().grabWindow(0).save(os.path.join(out, "sections_docked.png"))
dock.close(); wait(200)
ck("closing it puts it back, closed as it was", curves_.docker is None
   and curves_.isAncestorOf(curves_.content) and not curves_.content.isVisible())
poses_.separate.click(); wait(200)
ck("the button puts it back, open as it was", poses_.docker is None and shown() == ["Poses"])
ck("both are saved", at.settings["separate_sections"] == [])
ck("no dockers are left", not [w for w in qw.findChildren(QDockWidget)
                               if w.objectName().startswith("animator_tools_section_")])

at.checks["normalize"].setChecked(False)
key(ui.curves, Qt.Key.Key_N)
ck("a shortcut works while its section is closed", at.settings["normalize"])
at.checks["normalize"].setChecked(False)
print("FAILED" if fails else "ALL PASSED", fails)
