try:
    from PyQt6.QtWidgets import *; from PyQt6.QtCore import *; from PyQt6.QtGui import *
except ImportError:
    from PyQt5.QtWidgets import *; from PyQt5.QtCore import *; from PyQt5.QtGui import *
A=Application
d=A.createDocument(800,600,"t","RGBA","U8","",72.0)
A.activeWindow().addView(d); A.setActiveDocument(d)
root=d.rootNode()
n=d.createNode("ball","paintlayer"); root.addChildNode(n,None)
import struct
n.setPixelData(bytes([0,0,255,255])*(80*40),100,100,80,40)
m=d.createTransformMask("tm"); n.addChildNode(m,None)
d.refreshProjection(); d.setFullClipRangeEndTime(48)
d.setActiveNode(m)
qw=A.activeWindow().qwindow()
for x in ("TimelineDocker","AnimationCurvesDocker","OnionSkinsDocker"):
    o=qw.findChild(QDockWidget,x); print(x,o)
    if o: o.show(); o.raise_()
