from krita import Extension

EASES = ("auto", "in_out", "in", "out", "strong", "overshoot", "anticipate",
         "linear", "hold")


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
                ("frame_curves", "Frame Selected Curves"),
                ("normalize", "Normalized Curves View"),
                ("blocking", "Switch Blocking / Spline"),
                ("copy_pose", "Copy Pose"),
                ("paste_pose", "Paste Pose"),
                ("mirror_pose", "Paste Pose Mirrored"),
                ("breakdown", "Breakdown"),
                ("ghosts", "Transform Onion Skin"),
                ("trail", "Motion Trail"),
                ("trail_add", "Add Motion Trail Point"),
                ("trail_edit", "Edit Motion Trail"),
                ("shift_trace", "Shift and Trace"),
                ("shift_move", "Shift and Trace: Move Drawings"),
                ("shift_reset", "Shift and Trace: Reset")):
            actions[name] = window.createAction("animator_tools_" + name, text, menu)
        for ease in EASES:
            actions["ease_" + ease] = window.createAction(
                "animator_tools_ease_" + ease,
                "Curve Style: " + ease.replace("_", " ").title(), menu)
