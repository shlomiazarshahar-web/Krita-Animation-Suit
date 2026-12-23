at.checks['ghosts'].setChecked(True); at.checks['trail'].setChecked(True); d.setActiveNode(m); d.waitForDone(); wait(600); vis=at.overlay and at.overlay.isVisible()
A.action("toggle_playback").trigger(); wait(700); pv=at.overlay.isVisible(); A.action("toggle_playback").trigger(); wait(700)
ck("overlay hides in playback and returns",vis and not pv and at.overlay.isVisible(),(vis,pv,at.overlay.isVisible()))
