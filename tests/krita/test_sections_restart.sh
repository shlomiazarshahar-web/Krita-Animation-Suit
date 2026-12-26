#!/bin/bash
# test_sections_restart.sh 5|6 : sections outside the panel are there again after Krita quits.
v=$1; here=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d)
in_krita() { cat > $T/script.py; "$here/exec.sh" $v $T/script.py 40; }
running() { for p in $(pgrep -x krita); do tr '\0' '\n' 2>/dev/null < /proc/$p/environ | grep -x "HOME=/work/h$v"; done; }
"$here/start.sh" $v > /dev/null; sleep 2
in_krita < "$here/document.py" > /dev/null; sleep 2
in_krita <<'P'
from animator_tools.qt import *
from krita import *
qw = Krita.instance().activeWindow().qwindow()
at = qw.findChild(QDockWidget, "animator_tools_docker")
for title in ("Curves", "Poses"):
    if at.sections[title].docker is None: at.sections[title].separate.click()
at.sections["Curves"].docker.setFloating(True)
at.sections["Curves"].docker.setGeometry(300, 200, 300, 220)
qw.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, at.sections["Poses"].docker)
at.sections["Poses"].docker.setFloating(False)
d.waitForDone(); d.setModified(False)
QTimer.singleShot(500, Krita.instance().action("file_quit").trigger)
P
for i in $(seq 20); do sleep 0.5; [ -z "$(running)" ] && break; done
[ -z "$(running)" ] && echo "ok   Krita quit" || echo "FAIL Krita did not quit"
"$here/start.sh" $v keep > /dev/null; sleep 2
in_krita <<'P'
from animator_tools.qt import *
from krita import *
shown = [w.objectName() for w in Krita.instance().activeWindow().qwindow().findChildren(QDockWidget)
         if w.objectName().startswith("animator_tools_section_")]
print("FAIL" if shown else "ok  ", "nothing on the welcome page")
P
in_krita < "$here/document.py" > /dev/null; sleep 2
in_krita <<'P'
from animator_tools.qt import *
from krita import *
qw = Krita.instance().activeWindow().qwindow()
at = qw.findChild(QDockWidget, "animator_tools_docker")
def ck(name, ok, info=""): print("ok  " if ok else "FAIL", name, "" if ok else info)
curves, poses = at.sections["Curves"].docker, at.sections["Poses"].docker
ck("both are out again", bool(curves and poses), at.settings["separate_sections"])
if curves and poses:
    ck("the floating one floats", curves.isVisible() and curves.isFloating())
    ck("in its place", (curves.pos() - QPoint(300, 200)).manhattanLength() < 60, curves.pos())
    ck("the docked one is docked on its side", poses.isVisible() and not poses.isFloating()
       and qw.dockWidgetArea(poses) == Qt.DockWidgetArea.LeftDockWidgetArea)
    curves.close(); poses.close()
P
rm -r $T
