#!/bin/bash
# test_restart.sh 5|6 : the Restart Krita button. It needs a script outside Krita, because
# the Krita that runs a test script ends here.
v=$1; here=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d)
ck() { [ "$2" = "$3" ] && echo "ok   $1" || echo "FAIL $1: got '$2', expected '$3'"; }
# in_krita : runs the script on stdin inside Krita.
in_krita() { cat > $T/script.py; "$here/exec.sh" $v $T/script.py 40; }
pid() { echo 'import os; print(os.getpid())' | in_krita; }
# Waits until another process than $1 runs the plugins.
new_pid() {
    for i in $(seq 60); do
        sleep 0.5
        for p in $(pgrep -x krita); do
            [ $p != $1 ] && tr '\0' '\n' 2>/dev/null < /proc/$p/environ | grep -qx "HOME=/work/h$v" && {
                pid; return; }
        done
    done
    echo none
}
helpers() { pgrep -f 'kill -0 "$ANIMATOR_TOOLS_PID"' | wc -l; }
# Makes a document with an unsaved change and clicks the button.
click() {
    { cat "$here/document.py"; cat <<'P'; } | in_krita > /dev/null
import os
A.setBatchmode(False)
path = os.environ["HOME"] + "/restart.kra"
d.setBatchmode(True)
d.saveAs(path)
d.setBatchmode(False)
os.utime(path, (0, 0))
d.setModified(True)
at = qw.findChild(QDockWidget, "animator_tools_docker")
b = [b for b in at.findChildren(QPushButton) if b.text() == "Restart Krita"][0]
b.click()
P
    sleep 2
}
# Presses a button in Krita's question about unsaved changes.
answer() {
    in_krita <<P
box = QApplication.activeModalWidget()
print(type(box).__name__)
QTimer.singleShot(0, box.button(QMessageBox.StandardButton.$1).click)
P
    sleep 2
}

"$here/start.sh" $v > /dev/null; sleep 2
first=$(pid)
click
ck "asks about the unsaved document" "$(answer Cancel)" QMessageBox
ck "Cancel keeps Krita open" "$(pid)" $first
ck "says so, and keeps the document" "$(in_krita <<'P'
labels = [l.text() for l in at.findChildren(QLabel)]
print("Krita was not closed, so it did not restart" in labels, d.modified(), len(A.documents()))
P
)" "True True 1"
ck "no helper waits after Cancel" $(helpers) 0

echo 'd.setModified(False); d.close()' | in_krita
click
answer Yes > /dev/null
second=$(new_pid $first)
ck "Yes restarts Krita" "$([ "$second" != none ] && [ "$second" != $first ] && echo yes)" yes
ck "the document was saved" "$([ $(stat -c %Y /work/h$v/restart.kra) -gt 0 ] && echo yes)" yes
ck "the plugin runs again" "$(in_krita <<'P'
import animator_tools.restart as R
print(R.restarter.command)
P
)" None

echo 'from krita import *' | in_krita
click
answer No > /dev/null
third=$(new_pid $second)
echo 'from animator_tools.qt import *; from krita import *' | in_krita
ck "No restarts Krita" "$([ "$third" != none ] && [ "$third" != $second ] && echo yes)" yes

echo 'QTimer.singleShot(0, Krita.instance().action("file_quit").trigger)' | in_krita
sleep 5
ck "a normal quit does not restart" "$(for p in $(pgrep -x krita); do tr '\0' '\n' 2>/dev/null < /proc/$p/environ | grep -x "HOME=/work/h$v"; done)" ""
ck "no helper is left" $(helpers) 0
rm -r $T
