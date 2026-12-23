"""Helpers for the tests. Everything is global, also in the scripts that follow."""
for name in ("TimelineDocker", "AnimationCurvesDocker", "OnionSkinsDocker"):
    dock = qw.findChild(QDockWidget, name)
    dock.show()
    dock.raise_()
import os
import math
def wait(ms):
    l=QEventLoop(); QTimer.singleShot(ms,l.quit); (l.exec if hasattr(l,'exec') else l.exec_)()
def idle():
    """Krita ignores undo while it renders frames in the background."""
    free=0
    for _ in range(100):
        wait(50)
        if d.tryBarrierLock(): d.unlock(); free+=1
        else: free=0
        if free==5: return
fails=[]
def ck(name,ok,info=''):
    print('ok  ' if ok else 'FAIL',name,info if not ok else '')
    if not ok: fails.append(name)
def near(a,b,e=1e-3): return abs(a-b)<e
at=qw.findChild(QDockWidget,"animator_tools_docker"); at.show(); at.raise_(); wait(300)
ui=at.ui; import animator_tools.kritaui as K, animator_tools.mask as MK, animator_tools.frames as FR
def key(w,k,mod=Qt.KeyboardModifier.NoModifier):
    w.setFocus()
    for t in (QEvent.Type.ShortcutOverride,QEvent.Type.KeyPress,QEvent.Type.KeyRelease): QApplication.sendEvent(w,QKeyEvent(t,k,mod))
    d.waitForDone(); wait(150)
from animator_tools.docker import DEFAULTS
for a_,b_ in DEFAULTS.items():
    if a_ in at.checks: at.checks[a_].setChecked(b_)
    at._set(a_,b_)
from animator_tools.qt import QT6
