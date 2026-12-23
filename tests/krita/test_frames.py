# --- frames
wait(300); p=d.createNode("anim","paintlayer"); root.addChildNode(p,None); d.setActiveNode(p); d.waitForDone(); wait(200)
tl=ui.timeline; tm_=tl.model()
def art(node,t):
    d.setCurrentTime(t); d.waitForDone(); wait(30)
    b=node.pixelData(10,10,1,1).data(); return b[2] if b[3] else None
def paint(t,v):
    d.setCurrentTime(t); d.waitForDone(); wait(60)
    A.action("animator_tools_key").trigger(); d.waitForDone(); wait(60)
    p.setPixelData(bytes([0,0,v,255])*400,0,0,20,20)
for t,v in ((0,10),(4,40),(6,60),(9,90)): paint(t,v)
r=FR._active_row(tm_)
def keys(): return [c for c in range(30) if tm_.index(r,c).data(K.FRAME_EXISTS)]
ck("keys by action",keys()==[0,4,6,9],keys())
d.setCurrentTime(6); d.waitForDone(); wait(100); A.action("animator_tools_key").trigger(); d.waitForDone()
ck("key does not erase",art(p,6)==60, art(p,6))
before=[art(p,t) for t in range(14)]; print(before)
def clr(a,b):
    tl.selectionModel().select(QItemSelection(tm_.index(r,a),tm_.index(r,b)),K.CLEAR_AND_SELECT); wait(50)
    n=ui.history.model().rowCount() if ui.history else 0
    key(tl,Qt.Key.Key_Delete); d.waitForDone(); wait(200)
clr(4,7)
after=[art(p,t) for t in range(14)]; exp=before[:4]+[None]*4+before[8:]
ck("clear 4-7 blank, rest unmoved",after==exp,(after,keys()))
if ui.history:
    n=0
    while keys()!=[0,4,6,9] and n<40: A.action("edit_undo").trigger(); d.waitForDone(); wait(60); n+=1
    now=[art(p,t) for t in range(14)]
    print("undo presses incl. test's own time switches",n)
    ck("undo restores",now==before,(now,keys()))
clr(0,1); after=[art(p,t) for t in range(14)]
ck("clear 0-1",after==[None]*2+before[2:],(after,keys()))
print(keys())
