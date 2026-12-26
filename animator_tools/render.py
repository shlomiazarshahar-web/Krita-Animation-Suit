"""Krita's Render Animation dialog as a section of the panel.

Krita's own dialog does the work. It is opened without being shown, the values of the
panel are put into it, and its OK button is pressed. So every format, option, warning
and overwrite question is Krita's. The panel's fields have the names that the fields
have in Krita's wdg_animationrenderer.ui, so that one name finds both.
"""
import os
import re

from krita import Krita

from . import kritaui as k
from .qt import *

ACTION = "render_animation"
# DlgAnimationRenderer up to Krita 5.2, KisDlgAnimationRenderer since then.
DIALOG = "DlgAnimationRenderer"
SUFFIXES = {"video/x-matroska": "mkv", "video/mp4": "mp4", "video/webm": "webm",
            "image/gif": "gif", "image/apng": "apng", "image/webp": "webp",
            "video/ogg": "ogv"}
SEQUENCE, VIDEO = "shouldExportOnlyImageSequence", "shouldExportOnlyVideo"


class HiddenDialog(QObject):
    """Opens Krita's render dialog, invisible, and lets `work(dialog)` use it."""

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.dialog = None

    def run(self):
        """True if Krita opened the dialog. It does not without any animation."""
        application = QApplication.instance()
        application.installEventFilter(self)
        try:
            k.trigger(ACTION)  # Returns when the dialog is closed and the render has ended.
        finally:
            application.removeEventFilter(self)
        return self.dialog is not None

    def eventFilter(self, target, event):
        # A widget gets this event before it shows for the first time.
        if (event.type() == QEvent.Type.Polish and self.dialog is None
                and target.metaObject().className().endswith(DIALOG)):
            target.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
            self.dialog = target
            QTimer.singleShot(0, self._work)
        return False

    def _work(self):
        QApplication.instance().removeEventFilter(self)
        try:
            self.work(self.dialog)
        finally:
            if self.dialog.isVisible():
                self.dialog.reject()


def _input(parent, name):
    """The widget that holds the value of a field, in the dialog or in the panel."""
    widget = parent.findChild(QWidget, name)
    if widget is not None and widget.metaObject().className() == "KisFileNameRequester":
        return widget.findChild(QLineEdit)
    return widget


def _value(widget):
    if isinstance(widget, QSpinBox):
        return widget.value()
    if isinstance(widget, QComboBox):
        return widget.currentData()
    if isinstance(widget, QLineEdit):
        return widget.text()
    return widget.isChecked()


def _set_value(widget, value):
    if isinstance(widget, QSpinBox):
        widget.setValue(value)
    elif isinstance(widget, QComboBox):
        index = widget.findData(value)
        if index >= 0:
            widget.setCurrentIndex(index)
    elif isinstance(widget, QLineEdit):
        widget.setText(value)
    else:
        widget.setChecked(value)


class RenderPanel(QWidget):

    def __init__(self, document, say):
        """`document` returns the current document, `say` shows a message."""
        super().__init__()
        self.document = document
        self.say = say
        self.fields = {}
        self.key = None  # The document that the fields belong to.
        self.seen = {}  # What that document said last: size, speed, range and file.
        self.kept = {}  # Fields of the other documents.
        self.filling = False
        self._build()
        self.content.setEnabled(False)

    # ---- interface ----------------------------------------------------------

    def _build(self):
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        self.hint = QLabel("Add a keyframe first. Krita renders only documents that "
                           "have animation")
        self.hint.setWordWrap(True)
        column.addWidget(self.hint)
        self.content = QWidget()
        column.addWidget(self.content)
        column = QVBoxLayout(self.content)
        column.setContentsMargins(0, 0, 0, 0)

        form = self._form()
        row = QHBoxLayout()
        row.addWidget(self._spin("intStart", 0, 1000000, "First frame to render"))
        row.addWidget(self._spin("intEnd", 0, 1000000, "Last frame to render"))
        form.addRow("First / last frame", row)
        column.addLayout(form)

        form = self._group(column, SEQUENCE, "Export as image sequence")
        form.addRow("File format", self._with_button(
            self._combo("cmbMimetype", "File format of the images. A video is always made "
                                       "from PNG images"),
            "...", "Options of the image format",
            lambda: self._options("bnExportOptions")))
        form.addRow("Image location", self._path("dirRequester", self._choose_directory,
                                                 "Folder for the images"))
        form.addRow("Base name", self._text("txtBasename", "Start of each image's name"))
        form.addRow("Start numbering at", self._spin("sequenceStart", 0, 1000000,
                                                     "Number of the first image"))
        form.addRow(self._check("chkOnlyUniqueFrames", "Only Unique Frames",
                                "Do not save an image again while it is held"))

        form = self._group(column, VIDEO, "Export as video")
        row = QHBoxLayout()
        row.addWidget(self._spin("intWidth", 1, 100000, "Width of the video in pixels"))
        row.addWidget(self._spin("intHeight", 1, 100000, "Height of the video in pixels"))
        form.addRow("Width / height", row)
        form.addRow("FPS", self._spin("intFramesPerSecond", 1, 1000, "Frames per second"))
        form.addRow("Filter", self._combo("cmbScaleFilter", "How the picture is scaled"))
        form.addRow("Render as", self._with_button(
            self._combo("cmbRenderType", "Video format"),
            "...", "Options of the video format",
            lambda: self._options("bnRenderOptions")))
        form.addRow("Video location", self._path("videoFilename", self._choose_video,
                                                 "The video file. Without a folder, it goes "
                                                 "beside the document"))
        form.addRow(self._check("chkIncludeAudio", "Include Audio",
                                "Add the sound of the document to the video"))
        form.addRow("FFmpeg location", self._path(
            "ffmpegLocation", self._choose_ffmpeg, "The program that makes the video"))
        self.fields["ffmpegLocation"].setReadOnly(True)
        self.version = QLabel("")
        self.version.setMinimumWidth(10)
        form.addRow("FFmpeg version", self.version)

        self.warnings = QLabel("")
        self.warnings.setWordWrap(True)
        column.addWidget(self.warnings)

        self.fields["intWidth"].valueChanged.connect(lambda _: self._keep_ratio(True))
        self.fields["intHeight"].valueChanged.connect(lambda _: self._keep_ratio(False))
        self.fields["cmbRenderType"].currentIndexChanged.connect(self._type_changed)
        for name in (SEQUENCE, VIDEO):
            self.fields[name].toggled.connect(lambda _, n=name: self._export_changed(n))
        self.fields["intFramesPerSecond"].valueChanged.connect(self._update)

    def _form(self):
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        return form

    def _group(self, column, name, title):
        box = QGroupBox(title)
        box.setCheckable(True)
        self._field(name, box, "Both kinds of export can be on at the same time")
        form = self._form()
        box.setLayout(form)
        column.addWidget(box)
        return form

    def _field(self, name, widget, tip):
        widget.setObjectName(name)
        widget.setToolTip(tip)
        self.fields[name] = widget
        if isinstance(widget, (QSpinBox, QComboBox)):
            widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            widget.installEventFilter(self)
        return widget

    def eventFilter(self, widget, event):
        # Scrolling the panel must not change the fields that pass under the pointer.
        if event.type() == QEvent.Type.Wheel and not widget.hasFocus():
            event.ignore()
            return True
        return False

    def _spin(self, name, low, high, tip):
        spin = self._field(name, QSpinBox(), tip)
        spin.setRange(low, high)
        # With two in a row, the longest number would make the panel wide.
        spin.setMinimumWidth(60)
        # Otherwise typing "19" on the way to "1920" already changes the other side.
        spin.setKeyboardTracking(False)
        return spin

    def _combo(self, name, tip):
        combo = self._field(name, QComboBox(), tip)
        combo.setMinimumContentsLength(6)
        combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        return combo

    def _text(self, name, tip):
        line = self._field(name, QLineEdit(), tip)
        line.setMinimumWidth(60)
        return line

    def _check(self, name, text, tip):
        return self._field(name, QCheckBox(text), tip)

    def _with_button(self, widget, text, tip, clicked):
        row = QHBoxLayout()
        row.addWidget(widget, 1)
        button = QToolButton()
        button.setText(text)
        button.setToolTip(tip)
        button.setObjectName(widget.objectName() + "_button")
        button.clicked.connect(lambda: clicked())
        row.addWidget(button)
        return row

    def _path(self, name, choose, tip):
        return self._with_button(self._text(name, tip), "...", "Choose", choose)

    # ---- reactions of the fields --------------------------------------------

    def _keep_ratio(self, from_width):
        if self.filling or not self.seen:
            return
        width, height = self.fields["intWidth"], self.fields["intHeight"]
        w, h = self.seen["intWidth"], self.seen["intHeight"]
        self.filling = True
        if from_width:
            height.setValue(max(1, round(width.value() * h / w)))
        else:
            width.setValue(max(1, round(height.value() * w / h)))
        self.filling = False
        self._update()

    def _type_changed(self):
        kind = self.fields["cmbRenderType"].currentData()
        if not self.filling and kind in SUFFIXES:
            path = self.fields["videoFilename"]
            base = os.path.splitext(path.text())[0]
            path.setText(base + "." + SUFFIXES[kind])
        self._update()

    def _export_changed(self, name):
        if self.filling:
            return
        # One of them has to stay on. Krita goes back to the images.
        if not self.fields[SEQUENCE].isChecked() and not self.fields[VIDEO].isChecked():
            self.fields[SEQUENCE].setChecked(True)
        self._update()

    def _update(self):
        """What depends on other fields: enabled formats, sound and warnings."""
        video = self.fields[VIDEO].isChecked()
        formats = self.fields["cmbMimetype"]
        if video:
            _set_value(formats, "image/png")
        formats.setEnabled(not video)
        kind = self.fields["cmbRenderType"].currentData() or ""
        self.fields["chkIncludeAudio"].setVisible(kind.startswith("video/"))
        # The same warnings as in Krita's dialog.
        texts = []
        fps = self.fields["intFramesPerSecond"].value()
        if video:
            if kind == "image/gif":
                if re.match(r"n?([0-3]|4\.[01])[.-]", self.version.text()):
                    texts.append("FFmpeg must be at least version 4.2 for GIF transparency.")
                if fps > 50:
                    texts.append("A GIF can't have more than 50 frames per second. "
                                 "It will get 50.")
            if fps > 30:
                texts.append("More than 30 frames per second is not widely supported.")
            if max(self.fields["intWidth"].value(), self.fields["intHeight"].value()) > 1920:
                texts.append("More than 1920 pixels is not widely supported.")
        self.warnings.setText("Warning: " + " ".join(texts) if texts else "")
        self.warnings.setVisible(bool(texts))

    # ---- the document -------------------------------------------------------

    def _facts(self, document):
        """The fields that follow the document, as they do each time the dialog opens."""
        return {"intStart": document.playBackStartTime(),
                "intEnd": document.playBackEndTime(),
                "intFramesPerSecond": document.framesPerSecond(),
                "intWidth": document.width(), "intHeight": document.height(),
                "file": document.fileName()}

    def refresh(self):
        """Follow the current document. Called again and again while the panel shows."""
        document = self.document()
        root = document.rootNode() if document is not None else None
        if root is None:
            self._leave()
            return
        key = root.uniqueId().toString()
        if key != self.key:
            self._leave()
            if key in self.kept:
                values, self.seen = self.kept.pop(key)
                self.key = key
                self._fill(values)
                self._loaded(True)
            elif not self._load(key, document):
                return
        facts = self._facts(document)
        if facts != self.seen:
            changed = {name: value for name, value in facts.items()
                       if value != self.seen[name] and name in self.fields}
            if "intWidth" in changed or "intHeight" in changed:
                # Both, so that the video keeps the shape of the image.
                changed.update(intWidth=facts["intWidth"], intHeight=facts["intHeight"])
            if facts["file"] != self.seen["file"]:
                self._rename(self.seen["file"], facts["file"])
            self.seen = facts
            self._fill(changed)
        # Krita 5.2 can't tell if there is sound. There it stays as it was at first.
        if hasattr(document, "audioTracks"):
            sound = bool(document.audioTracks())
            check = self.fields["chkIncludeAudio"]
            if sound != check.isEnabled():
                check.setEnabled(sound)
                check.setChecked(sound)

    def _leave(self):
        if self.key is not None:
            self.kept[self.key] = self._values(), self.seen
        self.key, self.seen = None, {}
        self._loaded(False)

    def _loaded(self, done):
        self.content.setEnabled(done)
        self.hint.setVisible(not done)

    def _load(self, key, document):
        """Read everything from Krita's dialog, as it is when it opens."""
        action = Krita.instance().action(ACTION)
        busy = (QApplication.activeModalWidget() or QApplication.activePopupWidget()
                or QApplication.mouseButtons() != Qt.MouseButton.NoButton)
        if busy or action is None or not action.isEnabled():
            return False
        if not HiddenDialog(self._read).run():
            return False
        self.key, self.seen = key, self._facts(document)
        self._loaded(True)
        return True

    def _read(self, dialog):
        self.filling = True
        for name in ("cmbMimetype", "cmbScaleFilter", "cmbRenderType"):
            source, combo = _input(dialog, name), self.fields[name]
            combo.clear()
            for i in range(source.count()):
                combo.addItem(source.itemText(i), source.itemData(i))
        version = dialog.findChild(QLabel, "lblFFMpegVersion")
        self.version.setText(version.text())
        self.fields["chkIncludeAudio"].setEnabled(
            _input(dialog, "chkIncludeAudio").isEnabled())
        self._fill({name: _value(_input(dialog, name)) for name in self.fields})

    def _values(self):
        return {name: _value(widget) for name, widget in self.fields.items()}

    def _fill(self, values):
        self.filling = True
        for name, value in values.items():
            _set_value(self.fields[name], value)
        self.filling = False
        self._update()

    def _rename(self, old, new):
        """After Save As, a video that was named after the document still is."""
        path = self.fields["videoFilename"]
        folder, name = os.path.split(path.text())
        base, suffix = os.path.splitext(name)
        old_base = os.path.splitext(os.path.basename(old))[0] or "Untitled"
        if folder in ("", ".") and base == old_base:
            path.setText(os.path.splitext(os.path.basename(new))[0] + suffix)

    # ---- work with Krita's dialog -------------------------------------------

    def _apply(self, dialog):
        """Put the values of the panel into Krita's dialog."""
        values = self._values()
        ffmpeg = _input(dialog, "ffmpegLocation")
        if ffmpeg.text() != values["ffmpegLocation"]:
            ffmpeg.setText(values["ffmpegLocation"])
            QMetaObject.invokeMethod(dialog, "setFFmpegPath",
                                     Qt.ConnectionType.DirectConnection,
                                     Q_ARG(str, values["ffmpegLocation"]))
        # The one that is on comes first, because the dialog does not allow none. The
        # video format changes the file name, so it comes before that.
        first = sorted((SEQUENCE, VIDEO), key=lambda name: not values[name])
        for name in first + ["cmbMimetype", "cmbRenderType"]:
            _set_value(_input(dialog, name), values[name])
        for name in ("intWidth", "intHeight"):
            # Each of them would change the other one again, with another rounding.
            _input(dialog, name).blockSignals(True)
        for name, value in values.items():
            if name not in first and name not in ("cmbMimetype", "cmbRenderType"):
                _set_value(_input(dialog, name), value)
        for name in ("intWidth", "intHeight"):
            _input(dialog, name).blockSignals(False)

    def _options(self, button):
        def work(dialog):
            self._apply(dialog)
            dialog.findChild(QToolButton, button).click()
        if not HiddenDialog(work).run():
            self.say("Add a keyframe first")

    def render(self):
        """Returns None, or a message for the user."""
        self.refresh()
        if self.key is None:
            return "Add a keyframe first. Krita renders only documents that have animation"
        for spin in self.findChildren(QSpinBox):
            spin.interpretText()  # What is typed counts without Enter too.
        if self.fields["intEnd"].value() < self.fields["intStart"].value():
            return "The last frame is before the first one"
        if self.fields[VIDEO].isChecked():
            if not self.fields["cmbRenderType"].count():
                return "Krita needs FFmpeg for a video. Choose its location first"
            if not self.fields["videoFilename"].text().strip():
                return "Enter a video location first"

        def work(dialog):
            self._apply(dialog)
            # Krita's dialogs give their buttons roles, but no standard button types.
            box = dialog.findChild(QDialogButtonBox)
            for button in box.buttons():
                if box.buttonRole(button) == QDialogButtonBox.ButtonRole.AcceptRole:
                    button.click()
                    return
        if not HiddenDialog(work).run():
            return "Krita did not open its render dialog. Try File > Render Animation"
        return None

    # ---- choosing files -----------------------------------------------------

    def _start(self, name):
        """Where a file dialog opens: the current choice, from the document's folder."""
        folder = os.path.dirname(self.seen["file"]) or QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.PicturesLocation)
        return os.path.normpath(os.path.join(folder, self.fields[name].text()))

    def _choose_directory(self):
        path = QFileDialog.getExistingDirectory(self, "Image location",
                                                self._start("dirRequester"))
        if path:
            self.fields["dirRequester"].setText(path)

    def _choose_video(self):
        suffix = SUFFIXES.get(self.fields["cmbRenderType"].currentData(), "mp4")
        # Krita asks about an existing file when it renders.
        path = QFileDialog.getSaveFileName(
            self, "Video location", self._start("videoFilename"), "*." + suffix,
            options=QFileDialog.Option.DontConfirmOverwrite)[0]
        if path:
            if not path.lower().endswith("." + suffix):
                path += "." + suffix
            self.fields["videoFilename"].setText(path)

    def _choose_ffmpeg(self):
        path = QFileDialog.getOpenFileName(self, "FFmpeg location",
                                           self._start("ffmpegLocation"))[0]
        if path:
            self.use_ffmpeg(path)

    def use_ffmpeg(self, path):
        # Krita takes any program here, and quietly shows the formats of another FFmpeg.
        process = QProcess()
        process.start(path, ["-version"])
        process.waitForFinished(5000)
        if not bytes(process.readAllStandardOutput()).startswith(b"ffmpeg version"):
            self.say("That file is not FFmpeg")
            return
        self.fields["ffmpegLocation"].setText(path)

        def work(dialog):
            self._apply(dialog)
            self._read(dialog)
        HiddenDialog(work).run()
