for x in ("AnimationCurvesDocker","KisLayerBox","PresetDocker","ColorSelectorNg","ToolOptionBox","OnionSkinsDocker"): 
    w_=qw.findChild(QDockWidget,x); w_ and w_.hide()
at.setFloating(True); at.resize(260,700); wait(400)
view=A.activeWindow().activeView(); A.action("zoom_to_fit").trigger() if A.action("zoom_to_fit") else None
at.checks['ghosts'].setChecked(True); at.checks['trail'].setChecked(True)
d.setCurrentTime(8); d.waitForDone(); wait(500); ov=at.overlay
ck("overlay shown",ov is not None and ov.isVisible() and ov.motion is not None)
wait(3000); A.action("animator_tools_trail_add").trigger(); wait(100)
M=ov._matrix(); target=ov.motion.matrix(8).map(QPointF(180,100)); wp=M.map(target)
for t_ in (QEvent.Type.MouseButtonPress,): QApplication.sendEvent(ov,QMouseEvent(t_,wp,QPointF(ov.mapToGlobal(wp.toPoint())),Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier))
wait(200); P=list(ov.points.values())[0][0]; ck("picked point maps back to layer coords",near(P[0],180,.01) and near(P[1],100,.01),P)
c=view.canvas(); c.setRotation(25); c.setMirror(True); wait(400)
def shot(n): QApplication.processEvents(); (qw.screen().grabWindow(0)).save(os.environ['HOME']+'/'+n)
shot('rot.png'); c.setMirror(False); c.setRotation(0); wait(3500)
# does the ghost land where Krita draws that frame?
def canvas_red():
    im=qw.screen().grabWindow(0,ov.mapToGlobal(QPoint(0,0)).x(),ov.mapToGlobal(QPoint(0,0)).y(),ov.width(),ov.height()).toImage()
    return im
at._set("trail",False); at._set("ghost_before",0); at._set("ghost_after",1); at._set("ghost_step",6); at._set("ghost_opacity",100); wait(400)
g=canvas_red(); at._set("ghosts",False); d.setCurrentTime(14); d.waitForDone(); wait(500); f=canvas_red()
g.save(os.environ["HOME"]+"/g.png"); f.save(os.environ["HOME"]+"/f.png"); inter=un=0
for y in range(0,g.height(),1):
    for x in range(0,g.width(),1):
        a=QColor(g.pixel(x,y)); b=QColor(f.pixel(x,y)); ga=a.blue()>180 and a.red()<150; fb=b.red()>200 and b.green()<90
        if ga or fb: un+=1; inter+= ga and fb
ck("ghost overlaps the real frame",un>50 and inter/un>.85,(inter,un))
# layer selected instead of mask, raster keys + edits refresh
at._set("ghosts",True); at._set("trail",True); d.setActiveNode(n); d.waitForDone(); wait(400); ck("motion kept when the layer is selected",at.overlay.motion is not None,at.overlay.message)
d.setActiveNode(m); d.waitForDone(); wait(300); old=at.overlay.motion.matrix(14).dx(); ui.set({ui.get(i,0,K.CHANNEL_ID)[10:]:i for i in ui.rows()}['pos_x'],12,K.SCALAR_VALUE,300.0); wait(300); ck("curve edit refreshes",at.overlay.motion.matrix(14).dx()!=old)
# group
gr=d.createGroupLayer("g"); root.addChildNode(gr,None); q=d.createNode("in","paintlayer"); gr.addChildNode(q,None); q.setPixelData(bytes([0,200,0,255])*2500,300,300,50,50); d.refreshProjection(); d.waitForDone()
import animator_tools.pixels as PX
ct=PX.read_layer(d,gr,None); ck("group content",ct is not None and ct.image is not None and abs(ct.x-300)<8 and abs(ct.y-300)<8,(ct.x,ct.y))
# save & reload points
fn=os.environ['HOME']+'/t.kra'; d.setBatchmode(True); print(d.saveAs(fn)); d2=A.openDocument(fn); A.activeWindow().addView(d2); wait(800)
ck("overlay follows document",at.overlay is not None and at.overlay.view.document()==d2); print("points",at.overlay and at.overlay.points, d2.annotationTypes())
ck("points survive save",len(at.overlay.points)==1)
d2.setModified(False); d2.close(); wait(800); print("after close", at.overlay and at.overlay.isVisible())
