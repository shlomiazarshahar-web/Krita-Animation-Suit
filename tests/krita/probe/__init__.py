"""Runs the scripts that run.sh drops into this Krita profile."""
import os, io, traceback, contextlib
from krita import *
try:
    from PyQt6.QtCore import QTimer
except ImportError:
    from PyQt5.QtCore import QTimer
H=os.environ['HOME']; G={}
busy=False
def tick():
    global busy
    p=H+'/cmd.py'
    if busy or not os.path.exists(p): return
    busy=True
    s=open(p).read(); os.remove(p); b=io.StringIO()
    with contextlib.redirect_stdout(b):
        try: exec(compile(s,'cmd','exec'),G)
        except Exception: traceback.print_exc(file=b)
    open(H+'/out.tmp','w').write(b.getvalue()); os.rename(H+'/out.tmp',H+'/out.txt')
    busy=False
class P(Extension):
    def setup(self): pass
    def createActions(self,w):
        self.t=QTimer(); self.t.timeout.connect(tick); self.t.start(50)
Krita.instance().addExtension(P(Krita.instance()))
