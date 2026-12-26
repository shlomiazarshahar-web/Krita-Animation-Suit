"""The Render Animation section: it renders real files and compares them with the fields."""
import glob
import shutil
import subprocess
import time

panel, out = at.render_panel, os.path.join(os.environ["HOME"], "render")
F = panel.fields
shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
section = at.sections["Render Animation"]
errors = []
import sys
old_hook, sys.excepthook = sys.excepthook, lambda *e: errors.append(e[1])

def until(done, seconds=20):
    for _ in range(seconds * 10):
        if done(): return True
        wait(100)
    return False
def probe(path):
    text = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v",
                           "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames",
                           "-of", "default=nk=1:nw=1", path], capture_output=True, text=True).stdout
    return text.split()
def visible_dialogs():
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()
            and not w.testAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)]
seen_dialogs = []
def answer(role, picture=None):
    """Press a button of the dialog that opens during the next call."""
    def look():
        found = [w for w in visible_dialogs() if "Progress" not in w.metaObject().className()
                 and "Async" not in w.metaObject().className()]
        if not found: return
        timer.stop()
        seen_dialogs.append(found[-1].metaObject().className())
        wait(200)
        if picture: qw.screen().grabWindow(0).save(os.path.join(out, picture))
        box = found[-1].findChild(QDialogButtonBox)
        [b for b in box.buttons() if box.buttonRole(b) == role][0].click()
    timer = QTimer(interval=100); timer.timeout.connect(look); timer.start()
    return timer
B = QDialogButtonBox.ButtonRole

for s in at.sections.values(): s.set_open(False)
qw.setGeometry(0, 20, 1590, 960)
at.setFloating(True); at.setGeometry(1150, 60, 340, 800)
section.set_open(True); wait(1000)
ck("without animation it says why", not panel.hint.isHidden() and not panel.content.isEnabled())
ck("render says it too", "keyframe" in (panel.render() or ""), panel.render())

d.setActiveNode(n)
K.trigger("add_blank_frame"); d.waitForDone(); wait(300)
d.setCurrentTime(5); d.waitForDone(); wait(200)
K.trigger("add_blank_frame"); d.waitForDone(); wait(200)
n.setPixelData(bytes([0, 255, 0, 255]) * (80 * 40), 300, 300, 80, 40); d.refreshProjection()
focus = QApplication.focusWidget()
ck("it fills in by itself", until(lambda: panel.content.isEnabled()))
ck("the focus stays", QApplication.focusWidget() is focus)
ck("no dialog was seen", not visible_dialogs())
ck("formats of images and videos", F["cmbMimetype"].count() > 20 and F["cmbRenderType"].count() == 7,
   (F["cmbMimetype"].count(), F["cmbRenderType"].count()))
ck("values of the document", (F["intStart"].value(), F["intEnd"].value(), F["intWidth"].value(),
   F["intHeight"].value(), F["intFramesPerSecond"].value()) == (0, 48, 800, 600, 24), panel._values())

d.setFramesPerSecond(12); d.setPlayBackRange(2, 8); wait(900)
ck("it follows the speed and range", (F["intStart"].value(), F["intEnd"].value(),
   F["intFramesPerSecond"].value()) == (d.playBackStartTime(), d.playBackEndTime(), 12), panel._values())
F["intStart"].setValue(2); F["intEnd"].setValue(7)
F["intWidth"].setValue(400)
ck("height follows width", F["intHeight"].value() == 300, F["intHeight"].value())
F["intHeight"].setValue(150)
ck("width follows height", F["intWidth"].value() == 200, F["intWidth"].value())
F["intWidth"].setValue(401); F["intWidth"].setValue(400)

panel_video = "shouldExportOnlyVideo"
F[panel_video].setChecked(True)
F["shouldExportOnlyImageSequence"].setChecked(False)
ck("PNG while a video is made", not F["cmbMimetype"].isEnabled())
F[panel_video].setChecked(False)
ck("one kind of export stays on", F["shouldExportOnlyImageSequence"].isChecked()
   and F["cmbMimetype"].isEnabled())
F[panel_video].setChecked(True); F["shouldExportOnlyImageSequence"].setChecked(False)

def pick(kind): F["cmbRenderType"].setCurrentIndex(F["cmbRenderType"].findData(kind))
pick("video/mp4")
F["videoFilename"].setText(os.path.join(out, "a.mp4"))
at.run("render")
got = probe(out + "/a.mp4")
ck("mp4 as set", got == ["h264", "400", "300", "12/1", "6"], got)
ck("only the video is left", sorted(os.listdir(out)) == ["a.mp4", "a.mp4.log"], os.listdir(out))

pick("image/gif")
ck("the file name follows the format", F["videoFilename"].text() == out + "/a.gif", F["videoFilename"].text())
F["cmbScaleFilter"].setCurrentIndex(F["cmbScaleFilter"].findData("neighbor"))
at.run("render")
got = probe(out + "/a.gif")
ck("gif", got[:3] == ["gif", "400", "300"], got)

before = os.path.getmtime(out + "/a.gif")
def refuse():
    boxes = [w for w in visible_dialogs() if isinstance(w, QMessageBox)]
    if boxes:
        refusing.stop(); seen_dialogs.append("overwrite")
        boxes[0].button(QMessageBox.StandardButton.Abort).click()
refusing = QTimer(interval=100); refusing.timeout.connect(refuse); refusing.start()
at.run("render"); refusing.stop()
# Krita 5.2 overwrites without a question, from its own dialog too.
ck("Krita asks before it overwrites", not QT6 or seen_dialogs == ["overwrite"]
   and os.path.getmtime(out + "/a.gif") == before, seen_dialogs)

# Images, only the unique ones.
F["shouldExportOnlyImageSequence"].setChecked(True); F[panel_video].setChecked(False)
F["cmbMimetype"].setCurrentIndex(F["cmbMimetype"].findData("image/jpeg"))
os.makedirs(out + "/img")
F["chkOnlyUniqueFrames"].setChecked(False)
F["dirRequester"].setText(out + "/img"); F["txtBasename"].setText("walk"); F["sequenceStart"].setValue(100)
at.run("render")
files = sorted(os.listdir(out + "/img"))
ck("six images from 100", files == ["walk%04d.jpg" % i for i in range(100, 106)]
   or files == ["walk%04d.jpeg" % i for i in range(100, 106)], files)
a_, b_ = [QImage(out + "/img/" + f) for f in (files[0], files[-1])]
ck("the drawing changes in them", a_ != b_ and b_.pixelColor(340, 320).green() > 200, b_.pixelColor(340, 320).name())
for f in files: os.remove(out + "/img/" + f)
F["chkOnlyUniqueFrames"].setChecked(True)
at.run("render")
ck("only unique frames", len(os.listdir(out + "/img")) == 2, os.listdir(out + "/img"))
F["chkOnlyUniqueFrames"].setChecked(False)

# The options of the formats are Krita's own dialogs.
seen_dialogs.clear()
t = answer(B.AcceptRole, "image_options.png"); section.content.findChild(QToolButton, "cmbMimetype_button").click(); t.stop()
F[panel_video].setChecked(True); pick("video/mp4")
t = answer(B.RejectRole, "video_options.png"); section.content.findChild(QToolButton, "cmbRenderType_button").click(); t.stop()
ck("both option dialogs open", len(seen_dialogs) == 2, seen_dialogs)
ck("the fields stay", F["intWidth"].value() == 400 and F["txtBasename"].text() == "walk")

def wheel(widget):
    point = QPointF(5, 5)
    QApplication.sendEvent(widget, QWheelEvent(point, QPointF(widget.mapToGlobal(QPoint(5, 5))),
        QPoint(), QPoint(0, 120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase, False))
ui.curves.setFocus(); old = panel._values()
for name in ("intStart", "cmbScaleFilter", "cmbRenderType"): wheel(F[name])
ck("scrolling the panel changes nothing", panel._values() == old)

F["intFramesPerSecond"].setValue(60)
ck("warning", "30 frames" in panel.warnings.text() and not panel.warnings.isHidden())
at.grab().save(out + "/panel_warning.png")
F["intFramesPerSecond"].setValue(12)
ck("no warning", panel.warnings.isHidden())
panel.use_ffmpeg("/bin/true")
ck("a wrong FFmpeg is refused", "FFmpeg" in at.status.text() and F["cmbRenderType"].count() == 7
   and F["ffmpegLocation"].text().endswith("ffmpeg"), (at.status.text(), F["ffmpegLocation"].text()))
shutil.copy("/usr/bin/ffmpeg", out + "/my_ffmpeg")
panel.use_ffmpeg(out + "/my_ffmpeg")
ck("another FFmpeg", F["ffmpegLocation"].text() == out + "/my_ffmpeg" and F["intWidth"].value() == 400
   and F["cmbRenderType"].currentData() == "video/mp4", panel._values())
F["intEnd"].setValue(1)
ck("a range that ends too early", "before" in (panel.render() or ""))
F["intEnd"].setValue(7)

# Save, then a second document.
F["videoFilename"].setText("Untitled.mp4")
d.setBatchmode(True); d.saveAs(out + "/shot.kra"); wait(900)
ck("the video takes the name of the file", F["videoFilename"].text() == "shot.mp4", F["videoFilename"].text())
F["shouldExportOnlyImageSequence"].setChecked(False)
at.run("render")
ck("it goes beside the document", probe(out + "/shot.mp4")[1:3] == ["400", "300"], glob.glob(out + "/*"))
if hasattr(d, "setAudioTracks"):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=3", out + "/s.wav"])
    ck("no sound yet", not F["chkIncludeAudio"].isEnabled())
    d.setAudioTracks([out + "/s.wav"]); wait(900)
    ck("sound can be included", F["chkIncludeAudio"].isEnabled() and F["chkIncludeAudio"].isChecked())
    F["videoFilename"].setText(out + "/sound.mp4")
    at.run("render")
    kinds = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of",
                            "default=nk=1:nw=1", out + "/sound.mp4"], capture_output=True, text=True).stdout.split()
    ck("the video has sound", sorted(kinds) == ["audio", "video"], kinds)
view = A.activeWindow().activeView()
d2 = A.createDocument(300, 200, "u", "RGBA", "U8", "", 72.0)
view2 = A.activeWindow().addView(d2); wait(1000)
ck("another document has no fields yet", not panel.content.isEnabled())
A.activeWindow().activateView(view) if hasattr(A.activeWindow(), "activateView") else view.setVisible() ; wait(1000)
ck("back to the first, all as it was", panel.content.isEnabled() and F["intWidth"].value() == 400
   and F["txtBasename"].text() == "walk", panel._values())
d2.setModified(False) if hasattr(d2, "setModified") else None

# Krita's own dialog is as before.
seen_dialogs.clear()
t = answer(B.RejectRole, "krita_dialog.png"); K.trigger("render_animation"); t.stop()
ck("File > Render Animation still shows", len(seen_dialogs) == 1 and "AnimationRenderer" in seen_dialogs[0], seen_dialogs)
section.set_open(False); section.set_open(True)
at.grab().save(out + "/panel.png")
at.setFloating(False)
sys.excepthook = old_hook
ck("no errors", not errors, errors)
print("FAILED" if fails else "ALL PASSED", fails)
