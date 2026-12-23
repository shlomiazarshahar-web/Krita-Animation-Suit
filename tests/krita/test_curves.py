XML='''<!DOCTYPE transform_params><transform_params><main id="tooltransformparams"/><data mode="0"><free_transform><transformedCenter type="pointf" x="140" y="120"/><originalCenter type="pointf" x="140" y="120"/><rotationCenterOffset type="pointf" x="-30" y="10"/><transformAroundRotationCenter type="value" value="1"/><aX type="value" value="0"/><aY type="value" value="0"/><aZ type="value" value="0"/><cameraPos type="vector3d" x="0" y="0" z="1024"/><scaleX type="value" value="1"/><scaleY type="value" value="1"/><shearX type="value" value="0"/><shearY type="value" value="0"/><boundsRotation type="value" value="0"/><keepAspectRatio type="value" value="0"/><flattenedPerspectiveTransform m11="1" m12="0" m13="0" m21="0" m22="1" m23="0" m31="0" m32="0" m33="1" type="transform"/><filterId type="value" value="Bicubic"/></free_transform></data></transform_params>'''
print("active",d.activeNode().name())
print("xml",m.fromXML(XML)); d.waitForDone()

for t in (0,12,24):
    d.setCurrentTime(t); d.waitForDone(); wait(80); A.action("animator_tools_key").trigger(); d.waitForDone(); wait(80)
R={ui.get(i,0,K.CHANNEL_ID)[10:]:i for i in ui.rows()}; print(R, ui.key_times(0))
def setv(ch,vals):
    for t,v in zip((0,12,24),vals): ui.set(R[ch],t,K.SCALAR_VALUE,float(v))
V0=[ui.get(R['pos_x'],0,K.SCALAR_VALUE),ui.get(R['pos_y'],0,K.SCALAR_VALUE)]; print(V0)
setv('pos_x',(V0[0],V0[0]+250,V0[0]+500)); setv('pos_y',(V0[1]+300,V0[1],V0[1]+300)); setv('rotation_z',(0,90,180)); setv('scale_x',(1,1.6,1)); setv('shear_x',(0,.3,0)); setv('rotation_x',(0,20,0))
d.waitForDone(); wait(200)
mo=MK.MaskMotion(m,ui,0,48); worst=0
for t in range(0,30,3):
    d.setCurrentTime(t); d.waitForDone(); f=m.finalAffineTransform(); g=mo.matrix(t)
    a=f.map(QPointF(100,100)); b=g.map(QPointF(100,100)); c=f.map(QPointF(300,20)); e=g.map(QPointF(300,20))
    worst=max(worst,abs(a.x()-b.x()),abs(a.y()-b.y()),abs(c.x()-e.x()),abs(c.y()-e.y()))
ck("matrix equals Krita's",worst<0.01,worst)
d.setCurrentTime(12); d.waitForDone(); wait(100)
sm=ui.curves.selectionModel(); mdl=ui.model
def sel(*rt):
    s=QItemSelection()
    for ch,t in rt: i=mdl.index(R[ch],t); s.select(i,i)
    sm.select(s,K.CLEAR_AND_SELECT); wait(30)
def vals(ch): return [round(ui.get(R[ch],t,K.SCALAR_VALUE),2) for t in range(0,25,3)]
base=vals('pos_x')
for e in ("in_out","in","out","strong","overshoot","anticipate","auto","hold","linear"):
    sel(('pos_x',0),('pos_x',12)); A.action("animator_tools_ease_"+e).trigger(); wait(30); print(e,vals('pos_x'))
    if e=="strong": ck("strong differs from linear",vals('pos_x')!=base)
ck("linear restores",vals('pos_x')==base)
sel(('pos_x',0),('pos_x',12)); A.action("animator_tools_ease_strong").trigger(); wait(30)
if ui.history:
    idle(); A.action("edit_undo").trigger(); wait(100); ck("one undo reverts style",vals('pos_x')==base and ui.get(R['pos_x'],0,K.INTERPOLATION)==1,vals('pos_x'))
    idle(); A.action("edit_redo").trigger(); wait(100); ck("one redo",vals('pos_x')!=base and ui.get(R['pos_x'],12,K.LEFT_TANGENT) is not None)
sel(('pos_x',0),('pos_x',12),('pos_x',24),('pos_y',0),('pos_y',12),('pos_y',24),('rotation_z',0),('rotation_z',12),('rotation_z',24)); A.action("animator_tools_ease_auto").trigger(); wait(50); print(vals('pos_x'),vals('pos_y'))
cd_=ui.curves_docker; tddock=qw.findChild(QDockWidget,"TimelineDocker")
for x in ("OnionSkinsDocker",): qw.findChild(QDockWidget,x).hide()
qw.resizeDocks([cd_],[330],Qt.Orientation.Vertical); wait(300)
sel(('pos_y',12)); key(ui.curves,Qt.Key.Key_F); wait(200)
vr=[ui.curves.visualRect(mdl.index(R['pos_y'],t)) for t in (0,12,24)]; vp=ui.curves.viewport().rect(); print(vr,vp)
ck("F frames selected curve",all(vp.contains(x.center()) for x in vr) and vr[2].center().x()>vp.width()*.6 and abs(vr[0].center().y()-vr[1].center().y())>vp.height()*.5)
ck("hidden curves restored",all(ui.is_visible(i) for i in ui.rows()))
qw.grab().save(os.path.join(os.environ['HOME'],'native.png'))
key(ui.curves,Qt.Key.Key_N); wait(300); ck("N normalizes",at.normalized.enabled)
sel(('scale_x',24)); key(ui.curves,Qt.Key.Key_Delete); wait(100)
ck("Del removes only that key",ui.key_times(R['scale_x'])==[0,12] and ui.key_times(R['pos_x'])==[0,12,24])
idle(); A.action("edit_undo").trigger(); d.waitForDone(); wait(100); ck("undo del",ui.key_times(R['scale_x'])==[0,12,24])
sm.clearSelection(); key(ui.curves,Qt.Key.Key_Delete); ck("Del w/o selection harmless",ui.key_times(R['pos_x'])==[0,12,24])
# mouse in normalized mode
nv=at.normalized; nv._load(); w=nv.viewport
def ms(t,pos,btn=Qt.MouseButton.LeftButton,mod=Qt.KeyboardModifier.NoModifier):
    b=btn if t!=QEvent.Type.MouseButtonRelease else Qt.MouseButton.NoButton
    QApplication.sendEvent(w,QMouseEvent(t,QPointF(pos),QPointF(w.mapToGlobal(QPoint(int(pos.x()),int(pos.y())))),btn,b,mod))
T=QEvent.Type
def drag(a,b):
    ms(T.MouseButtonPress,a); ms(T.MouseMove,(a+b)/2); ms(T.MouseMove,b); ms(T.MouseButtonRelease,b); d.waitForDone(); wait(150)
a=QPointF(nv._x(12),nv._y(R['pos_y'],V0[1])); h=w.height()-36; before=[ui.get(R['pos_y'],t,K.SCALAR_VALUE) for t in (0,12,24)]
others=vals('pos_x')
sz=ui.time_header.defaultSectionSize()
drag(a,a+QPointF(3*sz,-h*.5)); s=ui.selected_keys(); print(s,ui.key_times(R['pos_y']))
hit=[r for r in s]
ck("drag moved key 12->15",len(hit)==1 and ui.key_times(hit[0])==[0,15,24],(s,[ui.key_times(r) for r in ui.rows()]))
for i in range(1):
    if ui.history: idle(); A.action("edit_undo").trigger(); d.waitForDone(); wait(200); ck("one undo reverts drag",all(ui.key_times(r)==[0,12,24] for r in ui.rows()),[ui.key_times(r) for r in ui.rows()])
drag(QPointF(nv._x(10),2),QPointF(nv._x(14),w.height()-2)); ck("rubber band",set(sum(ui.selected_keys().values(),[]))=={12} and len(ui.selected_keys())==9,ui.selected_keys())
sm.clearSelection(); qw.grab().save(os.path.join(os.environ['HOME'],'norm.png'))
