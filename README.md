# Krita Animation Suit

**Animator Tools** is a Python plugin that brings Maya-style animation helpers to Krita 5.3 and later.

## Install

1. Download this repository with **Code > Download ZIP**.
2. In Krita, choose **Tools > Scripts > Import Python Plugin from File...** and pick the ZIP.
3. Agree to enable the plugin, then restart Krita.
4. Open the panel in **Settings > Dockers > Animator Tools**.

## Tools

| Tool | Shortcut | What it does |
| --- | --- | --- |
| Set Key | `S` | Adds a keyframe to the current layer. It never erases an existing drawing. |
| Clear Frames | `Shift+D`, or `Del` in the timeline | Empties the selected frames. All other frames stay in place. |
| Delete curve keys | `Del` in the curves docker | Deletes the selected keys. |
| Frame | `F` in the curves docker | Zooms to the selected curves. |
| Normalized | `N` in the curves docker | Draws every curve on its own 0 to 1 range, so all of them fit in one view. |
| Curve styles | | Shapes the curve between the selected keys: Auto, Ease In-Out, Ease In, Ease Out, Strong, Overshoot, Anticipate, Linear or Hold. |
| Transform Onion Skin | `Shift+G` | Shows ghosts of a layer that is moved by a Transform Mask. Earlier frames are red, later ones blue. |
| Motion Trail | `Shift+T` | Shows the path of the Transform Mask's anchor point, and of any other points you add. |
| Edit Motion Trail | `Shift+E` | Drag a point of the path on the canvas, and the position curves follow. White dots are keys. Dragging another dot adds a key. Hold `Shift` to keep to one axis. |
| Shift and Trace | `Shift+Q` | Shows the drawings before and after the current one on top of the canvas. |
| Move Drawings | `Shift+A` | Moves and rotates those two pictures, to line them up and draw between them. The drawings themselves do not change. |
| Shortcuts in Hebrew layout | | Makes Krita's shortcuts work while the keyboard is set to Hebrew. |

You can change the shortcuts in **Settings > Configure Krita > Keyboard Shortcuts**.

For the onion skin and the motion trail, select the Transform Mask itself. After that they stay visible while you work on its layer.

## Limitations

- The onion skin and the motion trail support the Free mode of Transform Masks. Warp, Cage, Liquify and Mesh are not supported.
- Editing the motion trail changes the position only. The mask needs position keys, and it has to be the selected one.
- Shift and Trace works on paint layers in RGB, with 8 or 16 bits. The shifts are kept until the document is closed. They are not saved in the file.
- While Move Drawings is on, the left button and the pen belong to it. The middle button still pans.
- Curve handles can't be edited in the normalized view. Switch back to the regular view for that.
- Ghosts and trails are only drawn over the canvas. They are never part of the image or the render.
- The plugin was tested on Krita 6.0.5, which is built from the same source code as 5.3.5.

## Development

The rules for contributors are in [CLAUDE.md](CLAUDE.md), with more in [docs](docs).

`python build.py` creates `dist/animator_tools.zip`, which holds only the plugin.

Krita's Python API does not cover the timeline and the curves docker, so the plugin reaches them through Qt. The numbers in `animator_tools/kritaui.py` come from the source code of Krita 5.3.5. If a later version changes them, update them there.
