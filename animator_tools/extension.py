from krita import Extension

EASES = ("auto", "in_out", "in", "out", "strong", "overshoot", "anticipate",
         "linear", "hold")
HOLDS = (1, 2, 3)


# [(main window, {name: action})]. Each window's docker looks up its own actions here.
window_actions = []


class AnimatorToolsExtension(Extension):
    """Registers the actions, so that they can get shortcuts in Krita's settings.

    The docker of the same window does the work: it connects to these actions.
    """

    def setup(self):
        pass

    def createActions(self, window):
        menu = "tools/scripts"
        actions = {}
        window_actions.append((window.qwindow(), actions))
        for name, text in (
                ("key", "Set Key (current layer)"),
                ("clear_frames", "Clear Frames (leave blank)"),
                ("clean_keys", "Clean Dead Keys"),
                ("mark_key", "Mark Drawing: Key"),
                ("mark_breakdown", "Mark Drawing: Breakdown"),
                ("mark_inbetween", "Mark Drawing: Inbetween"),
                ("mark_none", "Mark Drawing: None"),
                ("mark_previous", "Previous Drawing with the Same Mark"),
                ("mark_next", "Next Drawing with the Same Mark"),
                ("frame_curves", "Frame Selected Curves"),
                ("zoom_in", "Zoom In Curves"),
                ("zoom_out", "Zoom Out Curves"),
                ("loop", "Loop Selected Keys"),
                ("retime", "Retime Selected Keys"),
                ("overlap", "Overlap Selected Layers"),
                ("normalize", "Normalized Curves View"),
                ("blocking", "Switch Blocking / Spline"),
                ("copy_pose", "Copy Pose"),
                ("paste_pose", "Paste Pose"),
                ("mirror_pose", "Paste Pose Mirrored"),
                ("breakdown", "Breakdown"),
                ("ghosts", "Transform Onion Skin"),
                ("trail", "Motion Trail"),
                ("trail_add", "Add Motion Trail Point"),
                ("update", "Check for Animator Tools Updates"),
                ("restart", "Restart Krita"),
                ("trail_edit", "Edit Motion Trail"),
                ("shift_trace", "Shift and Trace"),
                ("shift_move", "Shift and Trace: Move Drawings"),
                ("shift_reset", "Shift and Trace: Reset"),
                ("render", "Render Animation with the Panel's Settings")):
            actions[name] = window.createAction("animator_tools_" + name, text, menu)
        for ease in EASES:
            actions["ease_" + ease] = window.createAction(
                "animator_tools_ease_" + ease,
                "Curve Style: " + ease.replace("_", " ").title(), menu)
        for length in HOLDS:
            actions["hold_%d" % length] = window.createAction(
                "animator_tools_hold_%d" % length, "Hold Drawings: On %ds" % length, menu)
