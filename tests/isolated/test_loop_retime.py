"""Loop and Retime, run through the docker's commands."""
from animator_tools import kritaui as k
from animator_tools.qt import *
from harness import write


def run(t):
    layer, = yield from t.new_document()
    yield from t.add_mask(layer)
    ui, settings = t.ui, t.docker.settings
    x, y, turn = (t.row("transform_" + n) for n in ("pos_x", "pos_y", "rotation_z"))

    def put(row, keys):
        def edit():
            for time, value, mode, left, right in keys:
                ui.set(row, time, k.SCALAR_VALUE, value)
                ui.set(row, time, k.INTERPOLATION, mode)
                ui.set(row, time, k.LEFT_TANGENT, QPointF(*left))
                ui.set(row, time, k.RIGHT_TANGENT, QPointF(*right))
        write(t, edit)

    def values(row, times):
        return [ui.get(row, time, k.SCALAR_VALUE) for time in times]

    def command(name, message="", **options):
        """Run a docker command, check its message, and check undo and redo."""
        settings.update(options)
        t.wait()
        before = t.curves()
        t.docker.run(name)
        t.wait()
        t.check("%s %s: message" % (name, options), t.docker.status.text(), message)
        after = t.curves()
        if message and before == after:
            return before
        others = [c for c in before if c not in ("transform_pos_x", "transform_pos_y",
                                                 "transform_rotation_z")]
        t.check("  other curves", [after[c] for c in others], [before[c] for c in others])
        for _ in range(2):
            t.press("edit_undo")
            t.check("  undo", t.curves(), before)
            t.press("edit_redo")
            t.check("  redo", t.curves(), after)
        return after

    zero = (0.0, 0.0)
    nothing = "Select the first and the last keys of the cycle first"
    t.select([])
    command("loop", nothing)
    command("retime", "Select two or more keys on different frames first")
    t.select([(x, 0), (y, 0)])
    command("loop", nothing)
    command("retime", "Select two or more keys on different frames first")

    put(x, [(0, 0.0, k.BEZIER, zero, (2.0, 10.0)), (5, 50.0, k.BEZIER, (-2.0, 0.0), (2.0, 0.0)),
            (10, 7.0, k.LINEAR, (-3.0, -15.0), zero)])
    put(turn, [(0, 0.0, k.LINEAR, zero, zero), (10, 360.0, k.LINEAR, zero, zero)])
    put(y, [(0, 1.0, k.CONSTANT, zero, zero), (4, 2.0, k.CONSTANT, zero, zero)])

    t.select([(x, 0), (x, 10)])
    y_before = t.curves()["transform_pos_y"]
    after = command("loop", loop_count=3, loop_offset=False)
    keys = after["transform_pos_x"]
    t.check("loop: frames", [key[0] for key in keys], list(range(0, 41, 5)))
    t.check("loop: values", [key[1] for key in keys], [0.0, 50.0] * 4 + [0.0])
    t.check("loop: every cycle is the same", values(x, range(10)) * 3, values(x, range(10, 40)))
    t.check("loop: seam", keys[2][2:], (k.BEZIER, k.SMOOTH, (-3.0, -15.0), (2.0, 10.0)))
    t.check("loop: not selected", after["transform_pos_y"], y_before)
    # The redo changed the selection, so select the cycle again. Fewer repeats now, with
    # the old ones still there: those under the new loop are replaced, later ones stay.
    t.select([(x, 0), (x, 5), (x, 10)])
    after = command("loop", loop_count=1, loop_offset=False)
    t.check("loop again", after["transform_pos_x"], keys)

    t.select([(turn, 0), (turn, 10)])
    after = command("loop", loop_count=2, loop_offset=True)
    t.check("offset: keys", [key[:2] for key in after["transform_rotation_z"]],
            [(0, 0.0), (10, 360.0), (20, 720.0), (30, 1080.0)])

    # A curve without a key at the end of the cycle, looped together with one that has.
    t.select([(turn, 0), (turn, 10), (y, 0), (y, 4)])
    after = command("loop", loop_count=1, loop_offset=False)
    t.check("short curve", [key[:3] for key in after["transform_pos_y"]],
            [(0, 1.0, 0), (4, 2.0, 0), (10, 1.0, 0), (14, 2.0, 0), (20, 1.0, 0)])
    t.select([(turn, 0), (y, 14)])
    command("loop", "Every selected curve needs a key on frame 0 and on frame 14")

    # Past the end of the animation, where Krita's models have no frames yet.
    t.select([(turn, 0), (turn, 10)])
    after = command("loop", loop_count=100, loop_offset=False)
    t.check("long loop", [key[0] for key in after["transform_rotation_z"]],
            list(range(0, 1011, 10)))
    t.check("long loop: frames of the model", ui.model.columnCount() > 1010)
    t.press("edit_undo")

    # Retime.
    put(x, [(time, value, k.BEZIER, (-2.0, -4.0), (2.0, 4.0))
            for time, value in ((0, 0.0), (5, 50.0), (10, 0.0))])
    t.select([(x, 0), (x, 5), (x, 10)])
    command("retime", "No room: the keys would run into keys that are not selected. "
            "Select those too, or turn on Move later keys",
            retime_percent=200, retime_ripple=False)
    before = values(x, range(41))
    after = command("retime", retime_ripple=True)["transform_pos_x"]
    t.check("retime: frames", [key[0] for key in after], [0, 10, 20, 25, 30, 35, 40, 45, 50])
    # Krita's own search for a point on the curve is this rough.
    differences = [abs(a - b) for a, b in zip(values(x, range(0, 21, 2)), before)]
    t.check("retime: same shape", max(differences) < 0.5)
    t.check("retime: later keys keep their shape", values(x, range(20, 51)), before[10:])
    t.check("retime: handles", after[1][4:], ((-4.0, -4.0), (4.0, 4.0)))
    t.select([(x, 0), (x, 10), (x, 20)])
    after = command("retime", retime_percent=50, retime_ripple=False)["transform_pos_x"]
    t.check("squeeze", [key[0] for key in after], [0, 5, 10, 25, 30, 35, 40, 45, 50])
    t.select([(x, 0), (x, 5), (x, 10)])
    after = command("retime", retime_percent=150)["transform_pos_x"]
    t.check("rounding", [key[0] for key in after][:4], [0, 8, 15, 25])
    t.check("rounding keeps smooth keys", after[1][3], k.SMOOTH)
    t.select([(x, 40), (x, 45), (x, 50)])
    command("retime", "Too short: two of the selected keys would be on the same frame",
            retime_percent=10)
    command("retime", "At 100% nothing changes. Set another length first", retime_percent=100)
    t.select([(x, 40), (x, 50)])
    after = command("retime", retime_percent=200)["transform_pos_x"]
    t.check("last keys, not all selected", [key[0] for key in after][-3:], [40, 45, 60])
