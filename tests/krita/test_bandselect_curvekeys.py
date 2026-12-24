print("active",d.activeNode().name()); d.waitForDone()
for t in (0,6,12,18,24,30):
    d.setCurrentTime(t); d.waitForDone(); wait(60); A.action("animator_tools_key").trigger(); d.waitForDone(); wait(60)
R={ui.get(i,0,K.CHANNEL_ID)[10:]:i for i in ui.rows()}
base=ui.get(R['pos_x'],0,K.SCALAR_VALUE)
for t,v in zip((0,6,12,18,24,30),(0,50,50,50,50,90)): ui.set(R['pos_x'],t,K.SCALAR_VALUE,float(base+v))
d.waitForDone(); wait(100)
sm=ui.curves.selectionModel(); mdl=ui.model; w=ui.curves.viewport()
qw.resizeDocks([ui.curves_docker],[330],Qt.Orientation.Vertical); wait(300)
s=QItemSelection(); i=mdl.index(R['pos_x'],0); s.select(i,i); sm.select(s,K.CLEAR_AND_SELECT); key(ui.curves,Qt.Key.Key_F); wait(200)
c=lambda t:QPointF(ui.curves.visualRect(mdl.index(R['pos_x'],t)).center())
T=QEvent.Type
def ms(t,pos,mod=Qt.KeyboardModifier.NoModifier):
    b=Qt.MouseButton.LeftButton if t!=T.MouseButtonRelease else Qt.MouseButton.NoButton
    QApplication.sendEvent(w,QMouseEvent(t,QPointF(pos),QPointF(w.mapToGlobal(QPoint(int(pos.x()),int(pos.y())))),Qt.MouseButton.LeftButton if t!=T.MouseMove else Qt.MouseButton.NoButton,b,mod))
def drag(a,b,mod=Qt.KeyboardModifier.NoModifier,shot=None):
    ms(T.MouseButtonPress,a,mod); ms(T.MouseMove,(a+b)/2,mod); ms(T.MouseMove,b,mod); wait(60)
    if shot: qw.grab().save(os.path.join(os.environ['HOME'],shot))
    ms(T.MouseButtonRelease,b,mod); d.waitForDone(); wait(120)
allk={r:ui.key_times(r) for r in ui.rows()}
drag(c(6)+QPointF(-20,-25),c(18)+QPointF(20,25),shot='band.png'); s1=ui.selected_keys()
ck("band selects 6..18",s1.get(R['pos_x'])==[6,12,18],s1); ck("band hidden",not at.band_select.band.isVisible())
drag(c(30)+QPointF(-20,-15),c(30)+QPointF(15,15),Qt.KeyboardModifier.ShiftModifier); s1=ui.selected_keys()
ck("shift adds",s1.get(R['pos_x'])==[6,12,18,30],s1)
ck("nothing moved",{r:ui.key_times(r) for r in ui.rows()}==allk)
drag(c(12),c(12)+QPointF(0,-30)); v=ui.get(R['pos_x'],12,K.SCALAR_VALUE); ck("dragging a key still moves the selection",v>base+51 and ui.get(R['pos_x'],18,K.SCALAR_VALUE)>base+51,v)
idle(); A.action("edit_undo").trigger(); d.waitForDone(); wait(200); ck("undo drag",near(ui.get(R['pos_x'],12,K.SCALAR_VALUE),base+50))
drag(c(6)+QPointF(5,40),c(6)+QPointF(9,45)); ck("empty area clears",not ui.selected_keys(),ui.selected_keys())
# handles
def sel(*ts):
    s=QItemSelection()
    for t in ts: i=mdl.index(R['pos_x'],t); s.select(i,i)
    sm.select(s,K.CLEAR_AND_SELECT); wait(50)
sel(24,30); A.action("animator_tools_ease_strong").trigger(); d.waitForDone(); wait(200); sel(24); sm.setCurrentIndex(mdl.index(R['pos_x'],24),K.NO_UPDATE)
tg=ui.get(R['pos_x'],24,K.RIGHT_TANGENT); h=c(24)+QPointF(tg.x()*ui.time_header.defaultSectionSize(),-tg.y()*(at.band_select._pixels_per_unit() or 0)); print(tg,c(24),h)
drag(h,h+QPointF(10,-20)); t2=ui.get(R['pos_x'],24,K.RIGHT_TANGENT); ck("handle still draggable",t2!=tg and near(ui.get(R['pos_x'],24,K.SCALAR_VALUE),base+50),(tg,t2))
idle(); A.action("edit_undo").trigger(); d.waitForDone(); wait(150)
# dead curve keys: 6,12,18,24 are equal; other channels flat 0..30
sm.clearSelection(); at.run("clean_keys"); d.waitForDone(); wait(200); print(at.status.text())
kt={n_:ui.key_times(i) for n_,i in R.items()}
ck("dead curve keys",kt['pos_x']==[0,6,24,30] and all(v_==[0,30] for n_,v_ in kt.items() if n_!='pos_x'),kt)
ck("curve unchanged",near(ui.get(R['pos_x'],15,K.SCALAR_VALUE),base+50) and near(ui.get(R['pos_x'],3,K.SCALAR_VALUE),base+25))
if ui.history: idle(); A.action("edit_undo").trigger(); d.waitForDone(); wait(300); ck("one undo",{r:ui.key_times(r) for r in ui.rows()}==allk,ui.key_times(R['pos_x']))
sel(6,12,18); at.run("clean_keys"); d.waitForDone(); wait(200); ck("only the selected keys",ui.key_times(R['pos_x'])==[0,6,18,24,30] and ui.key_times(R['pos_y'])==allk[R['pos_y']],ui.key_times(R['pos_x']))
print("fails",fails)
