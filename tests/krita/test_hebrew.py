# Windows-like events: Hebrew key code + physical scan code
from animator_tools import layout as LY
cw=at._canvas_widget(); cw.setFocus(); wait(200)
def kev(w,heb,scan,mod=Qt.KeyboardModifier.NoModifier):
    r=[]
    for t in (QEvent.Type.ShortcutOverride,QEvent.Type.KeyPress,QEvent.Type.KeyRelease):
        e=QKeyEvent(t,heb,mod,scan+8,0,0,chr(heb)); r.append(QApplication.sendEvent(w,e))
    wait(200)
def tool(): return [b.objectName() for b in qw.findChildren(QToolButton) if b.isChecked() and ('Tool' in b.objectName())]
kev(cw,0x05D0,0x14); ck("Hebrew alef = T, move tool","KritaTransform/KisToolMove" in tool(),tool())
kev(cw,0x05E0,0x30); ck("Hebrew nun = B, brush","KritaShape/KisToolBrush" in tool(),tool())
kev(cw,0x05E0,0x30)
e0=A.action("erase_action").isChecked(); kev(cw,0x05E7,0x12); ck("E eraser toggles",A.action("erase_action").isChecked()!=e0); kev(cw,0x05E7,0x12)
p=d.createNode("anim","paintlayer"); root.addChildNode(p,None); d.setActiveNode(p); d.waitForDone(); wait(500)
d.setCurrentTime(5); d.waitForDone(); wait(200); kev(cw,0x05D3,0x1f); d.waitForDone(); wait(200)
r=FR._active_row(ui.timeline.model()); ck("S sets key",bool(ui.timeline.model().index(r,5).data(K.FRAME_EXISTS)))
nz=at.normalized.enabled; ui.curves.setFocus(); wait(100); kev(ui.curves,0x05DE,0x31); ck("N in curves",at.normalized.enabled!=nz)
# On Windows, Ctrl+Z in Hebrew arrives as Z.
cw.setFocus(); wait(100); kev(cw,0x05E0,0x30); undone=[]; A.action("edit_undo").triggered.connect(lambda *_:undone.append(1))
kev(cw,0x5A,0x2C,Qt.KeyboardModifier.ControlModifier); ck("Ctrl+Z undoes",undone==[1],undone)
at.hebrew.hebrew=False; kev(cw,0x05D6,0x2C,Qt.KeyboardModifier.ControlModifier); ck("Ctrl+zayin undoes",undone==[1,1],(undone,at.last_key.text()))
kev(cw,0x05D3,0x1f); print(at.last_key.text())
le=QLineEdit(at.widget()); le.show(); le.setFocus(); wait(100); kev(le,0x05E0,0x30); ck("typing Hebrew in a text box stays Hebrew",le.text()=="\u05e0",(le.text(),at.hebrew.widget==le)); le.deleteLater()
at.checks["hebrew_shortcuts"].setChecked(False); cw.setFocus(); wait(100); t0=tool(); kev(cw,0x05D0,0x14); ck("can be turned off",tool()==t0); at.checks["hebrew_shortcuts"].setChecked(True)
qw.findChild(QToolButton,"SvgTextTool").click(); wait(400); cw.setFocus(); wait(100); kev(cw,0x05D0,0x14); ck("text tool keeps Hebrew",tool()==["SvgTextTool"],tool()); A.action("KritaShape/KisToolBrush").trigger()
cw.setFocus(); qw.activateWindow()
