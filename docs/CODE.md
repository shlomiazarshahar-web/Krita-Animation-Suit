# Code guide

## Modules

| File | Role |
| --- | --- |
| `extension.py` | Registers the actions, so that they can have shortcuts |
| `docker.py` | The panel, the settings, the keys of the dockers, and the link to each command |
| `kritaui.py` | The only file that knows Krita's inner widgets, roles and enums. Also `UndoGroups` |
| `frames.py` | Keyframes in the timeline |
| `cleanup.py` | Clean Dead Keys, for drawings and curves |
| `bandselect.py` | Drag selection in Krita's own curves view |
| `curves.py` | Curve styles and framing |
| `poses.py` | Pose copy, paste and mirror, breakdown. `write_key` adds a key that fits the curve |
| `blocking.py` | The switch between Blocking and Spline |
| `normalized.py` | The normalized view of the curves docker |
| `mask.py` | Calculates a Transform Mask at any frame. No interface |
| `overlay.py` | Drawing over the canvas: onion skin and motion trail |
| `trail_edit.py` | Dragging the motion trail. Its first part calculates curves without Krita |
| `shift_trace.py` | Shift and Trace |
| `canvas_input.py` | Takes the mouse and the pen on a part of the canvas |
| `pixels.py` | Reads layer content as `QImage` |
| `layout.py` | Shortcuts while the keyboard is in Hebrew |
| `qt.py` | Qt imports for both Qt versions |

## Adding a tool

1. Write the logic in a module of its own, as a function that takes what it needs
   (`ui`, `undo`, `document`). It returns `None`, or a message for the user.
2. `extension.py`: add the action. `createAction` gets `animator_tools_<name>`.
3. `actions/animator_tools.action`: add an entry of the same name.
4. `docker.py`: add the button and an entry in `self.commands`. An option also needs a
   default in `DEFAULTS`. Settings without one are dropped when they are loaded.
5. For a key that works only in one docker, add it to `_key_command`.

Keep calculations apart from Krita calls, so that they can be tested without Krita.

## Style

- Simple code that reads well. No abstraction for a need that does not exist yet.
- Comments explain why, above all where Krita behaves in an unexpected way.
- Import Qt only through `qt.py`, and use full enum names, such as
  `Qt.Key.Key_Delete`. PyQt6 has no short ones.
- No packages beyond Python's standard library, PyQt and `krita`. A user can't install
  others into Krita on Windows.
- Role numbers, class names of widgets and other facts about Krita's source belong in
  `kritaui.py`, with the header file they come from.

## Krita's source

Krita 5.3.x (Qt 5) and 6.0.x (Qt 6) are built from the same source. Read the branch
`release/6.0.5` of [KDE/krita](https://github.com/KDE/krita/tree/release/6.0.5). The
animation dockers are in `plugins/dockers/animation`, the Python API in `libs/libkis`.
Check a role, an action or an API method there before you use it. The API documentation
is partial, and answers from memory are often wrong.

## Pitfalls

### Curves

- The curves model lists only the curves of the **selected** layers and masks. Code that
  needs another layer has to select it first and restore the selection afterwards, or
  remember what it read, as `overlay.py` does.
- `ui.show_layer` and `ui.keep_layer_selection` visit other layers and bring the selection
  back. `ui.curve_layers` tells which curve belongs to which layer.
- Krita hides the tangents of a hold or linear key, but keeps them. They are back when the
  key is Bezier again.
- `kritaui.settle` handles events, so a timer or a slider can call your code again while it
  waits. See `BreakdownDrag`.
- After `setActiveNode`, Krita 5.2 updates only when the script returns to the event loop.
- `setData` with `SCALAR_VALUE` changes a key, or adds one if that frame has none. It
  works only on a channel that already exists. `add_scalar_keyframes` creates channels.
- Krita's own Bezier switch gives handles of zero length, so the curve still looks linear.
  Set the tangents too.
- Tangents are offsets from their key, in frames and in value. If a key's time spacing is
  scaled, its tangents must be scaled as well.
- The position curves hold the place of the pivot, but the mask's XML holds the place of
  the center. `mask.py` converts between them.
- `trail_edit.py` has `evaluate`, `insert_key` and `write_keys`: Krita's curve formula, a new
  key that keeps the curve's shape, and writing only what differs. Reuse them.
- Rotation is in degrees in the curves and in radians in the XML.

- Krita's curves view clears the selection when the mouse is released on an empty spot.
  To select on release, do it after that event, as `bandselect.py` does.
- Krita drags the whole selection only by its current key. Pressing another selected key
  drops the rest of the selection.

### Timeline

- `remove_frames` makes the previous drawing hold through the gap. An empty range needs a
  blank key at its start.
- `add_blank_frame` on an existing key erases its drawing.
- Frame 0 of a drawn layer always keeps a key.

### Actions

- Krita refreshes the enabled state of its actions late. Use `kritaui.trigger`.
- Image work is queued. Call `kritaui.settle(document)` before you read a result, and
  between commands that depend on each other.

### Undo

- Python cannot open an undo macro in Krita, so each change is a command of its own. Wrap
  every edit of more than one command in `with undo:`.
- For curves, `ui.edit_curves(edit)` is better: everything that `edit` sets becomes one real
  command. Krita keeps 200 undo steps by default, so many single commands push the user's
  own history out.
- Krita's first redo of a key that was added with `setData` leaves the key out.
  `UndoGroups` repairs that, so wrap such edits in `with undo:` even if they are one command.
- Undo and redo run in the background. Call `kritaui.settle` before you read the result.
- Krita counts a change of the current frame as an undo step.
- This relies on the list in Krita's undo history docker. Test undo **and** redo.

### Drawing over the canvas

- The overlay is a transparent widget. It must let the mouse through unless the user is
  in a mode that needs it, and it must hide during playback.
- To take the pointer, use `CanvasInput`. It takes only its region and leaves the rest to
  Krita. An event filter on the canvas is not enough: Krita moves its own filter in front.
- A pen event that a widget ignores goes on to the canvas, and Krita paints. Handle
  `tabletEvent` too, not only the mouse.
- Call `kritaui.settle` before an edit that starts on the canvas. The Transform tool may hold a
  change that is not in the curves yet.
- `refresh` runs every 60 ms. It has to be cheap when nothing changed.
- Reading pixels is slow. Cache the result, and drop it when a stroke ends.
- Only the Free mode of Transform Masks is supported.
- Never write helper graphics into the user's layers. Data that has to be saved with the
  document goes in an annotation, as the trail points do.

### Keyboard

- Krita sets some default shortcuts in its C++ code only, such as `Shift+S`. Two owners of one
  key block each other without a message. `test_canvas_tools.py` checks this in Krita.
- With a Hebrew layout, `event.key()` is a Hebrew letter. `layout.py` sends the Latin key
  instead, so handlers should compare `event.key()` as usual and not look at `text()`.
- To take a key from Krita, accept its `ShortcutOverride` event as well as the key press.
- Without a focus widget, Qt sends keys to the main window. A filter on the focus widget
  alone misses them, so `layout.py` follows both.
- On Windows, some Hebrew keys type punctuation, such as `/` on Q. The key code alone does
  not tell the layout, so `layout.py` asks Windows for it.
