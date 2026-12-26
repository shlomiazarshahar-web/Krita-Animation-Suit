"""The Animator Tools docker: buttons, options and keyboard handling."""
import json

from krita import DockWidget, Krita

from . import (blocking, cleanup, curves, frames, holds, loop, marks, overlap, poses,
               retime)
from . import kritaui as k
from .bandselect import BandSelect
from .extension import EASES, HOLDS, window_actions
from .layout import HebrewShortcuts
from .normalized import NormalizedView
from .overlay import Overlay
from .qt import *
from .render import RenderPanel
from .restart import restarter
from .sections import Section
from .update import describe, updater
from .zoom import CurveZoom

EASE_LABELS = {
    "auto": ("Auto", "Smooth curve through all keys, flat at peaks"),
    "in_out": ("Ease In-Out", "Slow start and slow end"),
    "in": ("Ease In", "Slow start"),
    "out": ("Ease Out", "Slow end"),
    "strong": ("Strong", "Very slow start and end, fast middle"),
    "overshoot": ("Overshoot", "Passes the target, then settles back"),
    "anticipate": ("Anticipate", "Moves back a little first"),
    "linear": ("Linear", "Constant speed"),
    "hold": ("Hold", "Stays until the next key"),
}
DEFAULTS = {
    "normalize": False, "ghosts": False, "trail": False,
    "ghost_before": 3, "ghost_after": 3, "ghost_step": 2, "ghost_keys": False,
    "ghost_opacity": 45, "trail_range": 0, "trail_edit": False,
    "shift_trace": False, "shift_move": False, "shift_opacity": 50,
    "hebrew_shortcuts": True,
    "breakdown": 50,
    "loop_count": 3, "loop_offset": False, "retime_percent": 200,
    "retime_ripple": False, "overlap_step": 2, "overlap_from_bottom": False,
    "auto_update": True,
    "open_sections": [], "separate_sections": [],
}


class AnimatorToolsDocker(DockWidget):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Animator Tools")
        self.settings = dict(DEFAULTS)
        try:
            saved = json.loads(Krita.instance().readSetting("animator_tools", "options", "{}"))
            self.settings.update({key: type(DEFAULTS[key])(value)
                                  for key, value in saved.items() if key in DEFAULTS})
        except (ValueError, TypeError, AttributeError):
            pass
        # These take the pointer on the canvas, so they never start switched on.
        self.settings["trail_edit"] = self.settings["shift_move"] = False
        self.ui = self.undo = self.normalized = self.overlay = None
        self.hebrew = None
        self.pose = poses.Pose()
        self.drag = None
        self.checks = {}
        self.sections = {}
        self._build()
        self.timer = QTimer(self, interval=60)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        self.render_timer = QTimer(self, interval=400)
        self.render_timer.timeout.connect(self._refresh_render)
        self.render_timer.start()

    # ---- interface ----------------------------------------------------------

    def _build(self):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(6, 6, 6, 6)

        box, inside = self._group("Frames")
        row = QHBoxLayout()
        row.addWidget(self._button("Set Key", "key", "Key the current layer (S)"))
        row.addWidget(self._button("Clear Frames", "clear_frames",
                                   "Empty the selected frames without moving the "
                                   "rest (Shift+D, or Del in the timeline)"))
        inside.addLayout(row)
        inside.addWidget(self._button(
            "Clean Dead Keys", "clean_keys",
            "In each run of identical drawings or flat curve keys, keep only the first "
            "and the last. Works on the current layer, or on the selected keys"))
        layout.addWidget(box)

        box, inside = self._group("Drawings")
        row = QHBoxLayout()
        for name, text, keys in (("key", "Key", "Alt+1"),
                                 ("breakdown", "Breakdown", "Alt+2"),
                                 ("inbetween", "Inbetween", "Alt+3"),
                                 ("none", "None", "Alt+0")):
            tip = "Remove the mark of" if name == "none" else "Mark as %s:" % text
            button = self._button(text, "mark_" + name,
                                  "%s the selected drawings (%s)" % (tip, keys))
            if marks.MARKS[name][1]:
                color = QPixmap(10, 10)
                color.fill(QColor(marks.MARKS[name][1]))
                button.setIcon(QIcon(color))
            row.addWidget(button)
        inside.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(self._button("< Same Mark", "mark_previous",
                                   "Go to the previous drawing with the same mark "
                                   "(Alt+Left)"))
        row.addWidget(self._button("Same Mark >", "mark_next",
                                   "Go to the next drawing with the same mark (Alt+Right)"))
        inside.addLayout(row)
        row = QHBoxLayout()
        for length in HOLDS:
            row.addWidget(self._button(
                "On %ds" % length, "hold_%d" % length,
                "Hold each selected drawing for %d frame%s. Later drawings of the layer "
                "move along" % (length, "" if length == 1 else "s")))
        inside.addLayout(row)
        layout.addWidget(box)

        box, inside = self._group("Curves")
        row = QHBoxLayout()
        row.addWidget(self._check("Normalized", "normalize",
                                  "Show every curve on its own 0 to 1 range "
                                  "(N in the curves docker)"))
        row.addWidget(self._button("Frame", "frame_curves",
                                   "Zoom to the selected curves (F in the curves docker)"))
        inside.addLayout(row)
        row = QHBoxLayout()
        tip = ("Zoom the curves docker %s (%s in the curves docker, or the mouse wheel). "
               "Hold Ctrl with the wheel for time only, Shift for values only")
        row.addWidget(self._button("Zoom In", "zoom_in", tip % ("in", "+")))
        row.addWidget(self._button("Zoom Out", "zoom_out", tip % ("out", "-")))
        inside.addLayout(row)
        grid = QGridLayout()
        grid.setSpacing(3)
        for i, ease in enumerate(EASES):
            label, tip = EASE_LABELS[ease]
            grid.addWidget(self._button(label, "ease_" + ease, tip), i // 3, i % 3)
        inside.addLayout(grid)
        inside.addWidget(self._button(
            "Blocking / Spline", "blocking",
            "Make every curve in the document hold. Click again to bring the "
            "curves back as they were"))
        layout.addWidget(box)

        box, inside = self._group("Poses")
        row = QHBoxLayout()
        row.addWidget(self._button("Copy", "copy_pose",
                                   "Copy the values of the selected Transform Masks "
                                   "at this frame (Shift+P)"))
        row.addWidget(self._button("Paste", "paste_pose",
                                   "Key the copied pose at this frame (Shift+V). "
                                   "Hidden curves do not change"))
        row.addWidget(self._button("Mirror", "mirror_pose",
                                   "Paste the pose mirrored from left to right, around "
                                   "the place where the layer was drawn (Shift+H)"))
        inside.addLayout(row)
        inside.addLayout(self._breakdown_row())
        layout.addWidget(box)

        box, inside = self._group("Timing")
        grid = QGridLayout()
        for i, (text, command, tip, number, option) in enumerate((
                ("Loop", "loop",
                 "Repeat the cycle between the first and last selected curve keys. The "
                 "last key gets the value of the first. Keys under the repeats are "
                 "replaced",
                 self._spin("loop_count", 1, 100, " times"),
                 self._option("With offset", "loop_offset",
                              "Each repeat goes on from where the last one ended, for a "
                              "walk that moves forward or a wheel that turns")),
                ("Retime", "retime",
                 "Stretch or squeeze the selected curve keys, from the first one",
                 self._spin("retime_percent", 10, 1000, " %"),
                 self._option("Move later keys", "retime_ripple",
                              "Also move the keys after the selected ones, on the same "
                              "curves")),
                ("Overlap", "overlap",
                 "Delay the animation of each layer selected in the Layers docker by "
                 "this much more than the one before it, from the top down",
                 self._spin("overlap_step", -50, 50, " frames"),
                 self._option("Bottom layer first", "overlap_from_bottom",
                              "Start from the lowest of the selected layers")))):
            grid.addWidget(self._button(text, command, tip), i, 0)
            grid.addWidget(number, i, 1)
            grid.addWidget(option, i, 2)
        inside.addLayout(grid)
        layout.addWidget(box)

        box, inside = self._group("Transform Onion Skin")
        inside.addWidget(self._check("Show", "ghosts",
                                     "Ghosts of a layer moved by a Transform Mask (Shift+G)"))
        form = QFormLayout()
        row = QHBoxLayout()
        row.addWidget(self._spin("ghost_before", 0, 20))
        row.addWidget(self._spin("ghost_after", 0, 20))
        form.addRow("Before / after", row)
        row = QHBoxLayout()
        row.addWidget(self._spin("ghost_step", 1, 50))
        keys = QCheckBox("Keys only")
        keys.setChecked(self.settings["ghost_keys"])
        keys.toggled.connect(lambda on: self._set("ghost_keys", on))
        row.addWidget(keys)
        form.addRow("Every n frames", row)
        form.addRow("Opacity", self._spin("ghost_opacity", 5, 100, " %"))
        inside.addLayout(form)
        layout.addWidget(box)

        box, inside = self._group("Motion Trail")
        inside.addWidget(self._check("Show", "trail",
                                     "Path of the Transform Mask's anchor point (Shift+T)"))
        inside.addWidget(self._check("Edit", "trail_edit",
                                     "Drag a point of the path on the canvas, and the "
                                     "position curves follow. White dots are keys. Dragging "
                                     "another dot adds a key. Shift keeps to one axis "
                                     "(Shift+E)"))
        row = QHBoxLayout()
        row.addWidget(self._button("Add Point", "trail_add",
                                   "Then click a point on the canvas to follow it too"))
        clear = QPushButton("Clear Points")
        clear.clicked.connect(lambda: self.overlay and self.overlay.clear_points())
        row.addWidget(clear)
        inside.addLayout(row)
        form = QFormLayout()
        reach = self._spin("trail_range", 0, 1000)
        reach.setSpecialValueText("All frames")
        reach.setToolTip("Frames to show on each side of the current one")
        form.addRow("Range", reach)
        inside.addLayout(form)
        layout.addWidget(box)

        box, inside = self._group("Shift && Trace")
        row = QHBoxLayout()
        row.addWidget(self._check("Show", "shift_trace",
                                  "The drawings before and after the current one, on top of "
                                  "the canvas (Shift+Q). Turn Krita's own onion skin off"))
        row.addWidget(self._check("Move", "shift_move",
                                  "Drag a drawing to move it, and its round handle to "
                                  "rotate it. Click where two overlap to switch. Turn this "
                                  "off to draw. The real drawings stay as they are (Shift+A)"))
        row.addWidget(self._button("Reset", "shift_reset",
                                   "Put the shifted drawings back in place"))
        inside.addLayout(row)
        form = QFormLayout()
        form.addRow("Opacity", self._spin("shift_opacity", 5, 100, " %"))
        inside.addLayout(form)
        layout.addWidget(box)

        box, inside = self._group("Render Animation")
        self.render_panel = RenderPanel(self.document, self._say)
        inside.addWidget(self.render_panel)
        inside.addWidget(self._button(
            "Render Animation", "render",
            "Render with the settings above, the same way as File > Render Animation"))
        layout.addWidget(box)

        box, inside = self._group("Keyboard")
        inside.addWidget(self._check(
            "Shortcuts in Hebrew layout", "hebrew_shortcuts",
            "Krita's shortcuts work also when the keyboard is set to Hebrew"))
        self.last_key = QLabel("")
        self.last_key.setToolTip("The last key pressed in a Hebrew layout, as Krita got it")
        inside.addWidget(self.last_key)
        layout.addWidget(box)

        box, inside = self._group("Updates")
        inside.addWidget(self._check(
            "Update automatically", "auto_update",
            "Look for a new version when Krita starts, and install it"))
        button = self._button("Check for Updates", "update",
                              "Look for a new version now, and install it")
        inside.addWidget(button)
        inside.addWidget(QLabel(describe(updater.running)))
        news = QLabel(updater.last_message)
        news.setWordWrap(True)
        inside.addWidget(news)
        button.setEnabled(not updater.busy)
        updater.message.connect(news.setText)
        updater.busy_changed.connect(button.setDisabled)
        restart = self._button("Restart Krita", "restart",
                               "Close Krita and open it again. It asks about unsaved "
                               "documents first")
        restarter.message.connect(self._say)
        layout.addWidget(box)
        # Outside the section, so that it is seen also when the section is closed.
        layout.addWidget(restart)
        restart.setVisible(updater.needs_restart())
        updater.installed.connect(restart.show)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)
        self.setWidget(scroll)
        self.commands = {
            "key": self.set_key, "clear_frames": self.clear_frames,
            "clean_keys": self.clean_keys,
            "frame_curves": self.frame_curves,
            "zoom_in": self.zoom_in, "zoom_out": self.zoom_out, "trail_add": self.add_trail_point,
            "blocking": self.switch_blocking, "copy_pose": self.copy_pose,
            "paste_pose": self.paste_pose,
            "mirror_pose": lambda: self.paste_pose(mirror=True),
            "breakdown": self.breakdown,
            "loop": self.loop, "retime": self.retime, "overlap": self.overlap,
            "shift_reset": self.reset_shift}
        self.commands["render"] = self.render_panel.render
        self.commands["update"] = self.update_plugin
        self.commands["restart"] = restarter.request
        for ease in EASES:
            self.commands["ease_" + ease] = lambda e=ease: self.apply_ease(e)
        for name in marks.MARKS:
            self.commands["mark_" + name] = lambda n=name: self.mark(n)
        self.commands["mark_previous"] = lambda: marks.jump(self.document(), False)
        self.commands["mark_next"] = lambda: marks.jump(self.document(), True)
        for length in HOLDS:
            self.commands["hold_%d" % length] = lambda n=length: self.set_hold(n)

    def _breakdown_row(self):
        row = QHBoxLayout()
        row.addWidget(self._button("Breakdown", "breakdown",
                                   "Key this frame between the previous and the next "
                                   "key, as far as the slider shows (Shift+B)"))
        slider = QSlider(Qt.Orientation.Horizontal)
        # As far past the keys as Tween Machine's overshoot goes.
        slider.setRange(-50, 150)
        slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        slider.setTickInterval(50)
        slider.setPageStep(10)
        slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        slider.setToolTip("Drag to key this frame between the previous key (0%) and "
                          "the next one (100%). Below 0% or above 100% goes past the "
                          "keys, for an undershoot or an overshoot. The marks are at "
                          "-50, 0, 50, 100 and 150%")
        slider.setValue(self.settings["breakdown"])
        box = QSpinBox()
        box.setRange(slider.minimum(), slider.maximum())
        box.setSuffix("%")
        box.setValue(slider.value())
        box.setKeyboardTracking(False)
        box.setToolTip("Type a percentage and press Enter to key this frame")
        slider.valueChanged.connect(box.setValue)
        box.valueChanged.connect(slider.setValue)
        box.findChild(QLineEdit).returnPressed.connect(self._enter_breakdown)
        # Each step waits for Krita to draw. Until then, only the last position counts.
        self.drag_timer = QTimer(self, singleShot=True, interval=30)
        self.drag_timer.timeout.connect(lambda: self._guard(self._drag_breakdown))
        slider.sliderMoved.connect(lambda _: self.drag_timer.start())
        slider.sliderReleased.connect(self._end_breakdown_drag)
        row.addWidget(slider, 1)
        row.addWidget(box)
        self.breakdown_slider, self.breakdown_box = slider, box
        return row

    def _group(self, title):
        box = Section(title, title in self.settings["open_sections"])
        box.toggled.connect(self._section_toggled)
        box.moved.connect(self._section_moved)
        self.sections[title] = box
        return box, box.inside

    def _section_toggled(self, is_open, all_sections):
        if all_sections:
            for section in self.sections.values():
                section.set_open(is_open)
        self._set("open_sections", [title for title, section in self.sections.items()
                                    if section.is_open])

    def _section_moved(self):
        self._set("separate_sections", [title for title, section in self.sections.items()
                                        if section.docker is not None])

    def _button(self, text, command, tip):
        button = QPushButton(text)
        button.setToolTip(tip)
        button.setMinimumWidth(10)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(lambda: self.run(command))
        return button

    def _check(self, text, name, tip):
        check = QCheckBox(text)
        check.setToolTip(tip)
        check.setChecked(self.settings[name])
        check.toggled.connect(lambda on: self.toggle(name, on))
        self.checks[name] = check
        return check

    def _spin(self, name, low, high, suffix=""):
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setSuffix(suffix)
        spin.setValue(self.settings[name])
        spin.valueChanged.connect(lambda value: self._set(name, value))
        return spin

    def _option(self, text, name, tip):
        """A check box that only holds a setting of a command."""
        check = QCheckBox(text)
        check.setToolTip(tip)
        check.setChecked(self.settings[name])
        check.toggled.connect(lambda on: self._set(name, on))
        return check

    def _set(self, name, value):
        self.settings[name] = value
        Krita.instance().writeSetting("animator_tools", "options",
                                      json.dumps(self.settings))
        if self.overlay is not None:
            self.overlay.settings_changed()

    # ---- connection to Krita ------------------------------------------------

    def _connect_ui(self):
        """Find Krita's dockers. They exist only after the window is complete."""
        window = self.parent()
        while window is not None and not isinstance(window, QMainWindow):
            window = window.parent()
        if window is None:
            return False
        try:
            self.ui = k.AnimationUi(window)
        except RuntimeError as error:
            self.status.setText(str(error))
            self.timer.stop()
            return False
        self.window_ref = window
        self.undo = k.UndoGroups(self.ui, self.document)
        self.normalized = NormalizedView(self.ui, self.undo, self.document, self)
        self.normalized.set_enabled(self.settings["normalize"])
        for widget in (self.ui.curves, self.ui.tree, self.ui.timeline):
            widget.installEventFilter(self)
        self.band_select = BandSelect(self.ui, self.normalized, self)
        self.zoom = CurveZoom(self.ui, self.normalized, self)
        self.hebrew = HebrewShortcuts(window, self)
        self.hebrew.translated.connect(self._show_key)
        self.hebrew.enabled = self.settings["hebrew_shortcuts"]
        actions = {}
        for owner, found in window_actions:
            if owner == window:
                actions = found
        for name, action in actions.items():
            if name in self.checks:
                action.setCheckable(True)
                action.setChecked(self.settings[name])
                action.toggled.connect(self.checks[name].setChecked)
                self.checks[name].toggled.connect(action.setChecked)
            elif name in self.commands:
                action.triggered.connect(lambda *_, c=name: self.run(c))
        for section in self.sections.values():
            section.krita_window = window
        self.sections_to_take_out = list(self.settings["separate_sections"])
        if self.settings["auto_update"]:
            updater.start_automatic()
        return True

    def canvasChanged(self, canvas):
        if self.overlay is not None:
            self.overlay.close_overlay()
            self.overlay = None

    def _view(self):
        for window in Krita.instance().windows():
            if window.qwindow() == self.window_ref:
                return window.activeView()
        return None

    def document(self):
        view = self._view()
        return view.document() if view is not None else None

    def _canvas_widget(self):
        area = self.window_ref.findChild(QMdiArea)
        sub = area.activeSubWindow() if area is not None else None
        if sub is None:
            return None
        for scroll in sub.findChildren(QAbstractScrollArea):
            if scroll.metaObject().className() == "KisCanvasController":
                for child in scroll.viewport().children():
                    if isinstance(child, QWidget) and "Canvas" in child.metaObject().className():
                        return child
        return None

    def _tick(self):
        if self.ui is None and not self._connect_ui():
            return
        self.hebrew.attach()
        # Without a document, Krita shows its welcome page and hides the dockers.
        if self.sections_to_take_out and self.document() is not None:
            for title in self.sections_to_take_out:
                if title in self.sections and self.sections[title].docker is None:
                    self.sections[title].take_out()
            self.sections_to_take_out = []
        wanted = (self.settings["ghosts"] or self.settings["trail"]
                  or self.settings["shift_trace"])
        if self.overlay is None and wanted:
            self._make_overlay()
        if self.overlay is not None:
            self.overlay.refresh()

    def _refresh_render(self):
        if self.ui is not None and self.render_panel.isVisible():
            self.render_panel.refresh()

    def _make_overlay(self):
        view, widget = self._view(), self._canvas_widget()
        if view is None or view.document() is None or widget is None:
            return
        self.overlay = Overlay(widget, view, self.ui, self.settings, self.undo)

    # ---- keyboard -----------------------------------------------------------

    def _key_command(self, widget, event):
        """The command for a key pressed in one of the animation dockers."""
        key = event.key()
        # Plus is typed with Shift on most keyboards.
        if (key == Qt.Key.Key_Plus and widget != self.ui.timeline and not event.modifiers()
                & ~(Qt.KeyboardModifier.KeypadModifier | Qt.KeyboardModifier.ShiftModifier)):
            return self.zoom_in
        if event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            return None
        if widget == self.ui.timeline:
            return {Qt.Key.Key_Delete: self.clear_frames}.get(key)
        commands = {Qt.Key.Key_S: self.key_curves, Qt.Key.Key_F: self.frame_curves,
                    Qt.Key.Key_N: self.checks["normalize"].toggle,
                    Qt.Key.Key_Equal: self.zoom_in, Qt.Key.Key_Minus: self.zoom_out}
        if widget == self.ui.curves:
            commands[Qt.Key.Key_Delete] = self.delete_curve_keys
            commands[Qt.Key.Key_Backspace] = self.delete_curve_keys
        return commands.get(key)

    def eventFilter(self, widget, event):
        kind = event.type()
        if kind in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            command = self._key_command(widget, event)
            if command is not None:
                # Accepting the override keeps Krita's global shortcut from running.
                event.accept()
                if kind == QEvent.Type.KeyPress:
                    self._guard(command)
                return True
        return False

    # ---- commands -----------------------------------------------------------

    def _guard(self, command):
        if self.ui is None or self.document() is None:
            self._say("Open a document first")
            return
        self.status.setText("")
        message = command()
        if message:
            self._say(message)

    def _say(self, text):
        self.status.setText(text)
        view = self._view() if self.ui is not None else None
        if view is not None:
            view.showFloatingMessage(text, QIcon(), 1500, 1)

    def _show_key(self, key, result):
        self.last_key.setText("Hebrew key read as %s: %s" % (key, result))

    def run(self, name):
        if name in ("update", "restart"):
            # The only commands that need no document.
            self.commands[name]()
            return
        self._guard(self.commands[name])

    def toggle(self, name, on):
        self._set(name, on)
        if name == "normalize" and self.normalized is not None:
            self.normalized.set_enabled(on)
        elif name == "hebrew_shortcuts" and self.hebrew is not None:
            self.hebrew.enabled = on
        # A tool that is dragged on the canvas also needs to be visible.
        for shown, dragged in (("trail", "trail_edit"), ("shift_trace", "shift_move")):
            if name == dragged and on:
                self.checks[shown].setChecked(True)
            elif name == shown and not on:
                self.checks[dragged].setChecked(False)

    def set_key(self):
        document = self.document()
        node = document.activeNode()
        if node is None:
            return "Select a layer first"
        with self.undo:
            message = frames.set_key(self.ui, document, node, document.currentTime())
            self._hold_new_keys()
        return message

    def key_curves(self):
        with self.undo:
            k.trigger("add_scalar_keyframes")
            self._hold_new_keys()

    def _hold_new_keys(self):
        document = self.document()
        blocking.hold_new_keys(self.ui, document, document.activeNode(),
                               document.currentTime())

    def clear_frames(self):
        return frames.clear_frames(self.ui, self.undo, self.document())

    def clean_keys(self):
        document = self.document()
        node = document.activeNode()
        if node is None:
            return "Select a layer first"
        return cleanup.remove_dead_keys(self.ui, self.undo, document, node)

    def mark(self, name):
        return marks.mark(self.ui, self.undo, self.document(), name)

    def set_hold(self, length):
        return holds.set_hold(self.ui, self.undo, self.document(), length)

    def delete_curve_keys(self):
        # Without a selection, Krita's command deletes the keys of the current frame.
        if not self.ui.selected_keys():
            return "Select keys in the curves docker first"
        k.trigger("remove_scalar_keyframe")
        return None

    def frame_curves(self):
        if not curves.frame_curves(self.ui):
            return "There are no visible curves to frame"
        self.normalized.show_all()
        return None

    def zoom_in(self):
        return self.zoom.step(True)

    def zoom_out(self):
        return self.zoom.step(False)

    def apply_ease(self, style):
        count = curves.apply_style(self.ui, self.undo, style,
                                   self.document().currentTime())
        if not count:
            return "Select two or more keys in the curves docker first"
        return None

    def reset_shift(self):
        if self.overlay is None:
            return "Turn on Shift & Trace first"
        return self.overlay.shift_trace.reset()

    def switch_blocking(self):
        return blocking.switch(self.ui, self.undo, self.document())

    def copy_pose(self):
        document = self.document()
        return self.pose.copy(self.ui, self._view(), document.currentTime()) or (
            "Pose copied from frame %d" % document.currentTime())

    def paste_pose(self, mirror=False):
        document = self.document()
        return self.pose.paste(self.ui, self.undo, document, self._view(),
                               document.currentTime(), mirror)

    def _enter_breakdown(self):
        self.run("breakdown")
        # The next keys are shortcuts again, not text.
        canvas = self._canvas_widget() if self.ui is not None else None
        if canvas is not None:
            canvas.setFocus()

    def breakdown(self):
        self.breakdown_box.interpretText()  # What is typed counts without Enter too.
        amount = self.breakdown_slider.value()
        self._set("breakdown", amount)
        return poses.breakdown(self.ui, self.undo, self._view(),
                               self.document().currentTime(), amount / 100)

    def _drag_breakdown(self):
        if self.drag is None:
            self.drag = poses.BreakdownDrag(self.ui, self.undo, self.document(),
                                            self._view())
        return self.drag.move(self.breakdown_slider.value() / 100)

    def _end_breakdown_drag(self):
        self.drag_timer.stop()
        self._set("breakdown", self.breakdown_slider.value())
        self._guard(self._drag_breakdown)
        self.drag = None

    def loop(self):
        return loop.loop(self.ui, self.undo, self.document(),
                         self.settings["loop_count"], self.settings["loop_offset"])

    def retime(self):
        return retime.retime(self.ui, self.undo, self.document(),
                             self.settings["retime_percent"],
                             self.settings["retime_ripple"])

    def overlap(self):
        overlap.overlap(self.ui, self.undo, self.document(),
                        self._view().selectedNodes(), self.settings["overlap_step"],
                        self.settings["overlap_from_bottom"], self._say)

    def add_trail_point(self):
        if self.overlay is None:
            self._make_overlay()
        if self.overlay is None:
            return "Open a document first"
        self.checks["trail"].setChecked(True)
        self.overlay.start_picking()
        return None

    def update_plugin(self):
        if updater.needs_confirmation():
            yes = QMessageBox.StandardButton.Yes
            answer = QMessageBox.question(
                self, "Animator Tools",
                "This copy is not a regular version. Replace it with the latest approved "
                "version? Tools that are not in that version yet will be gone.",
                yes | QMessageBox.StandardButton.No)
            if answer != yes:
                return
        updater.check()
