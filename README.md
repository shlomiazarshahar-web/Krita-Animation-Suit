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
| Clean Dead Keys | | In every run of identical drawings, or of curve keys with a flat curve between them, keeps only the first and the last key. It cleans the current layer, or only the selected keys. |
| Drag selection | Drag on an empty spot of the curves docker | Selects the keys inside the rectangle. Hold `Shift` to add to the selection. |
| Mark drawings | `Alt+1` Key, `Alt+2` Breakdown, `Alt+3` Inbetween, `Alt+0` none | Colors the selected drawings in the timeline: red, blue or green. |
| Same Mark | `Alt+Left`, `Alt+Right` | Goes to the previous or next drawing with the same mark, for example from Key to Key. |
| On 1s, 2s, 3s | | Makes each selected drawing hold 1, 2 or 3 frames. Later drawings of the layer move along, and blank frames keep their length. |
| Delete curve keys | `Del` in the curves docker | Deletes the selected keys. |
| Frame | `F` in the curves docker | Zooms to the selected curves. |
| Normalized | `N` in the curves docker | Draws every curve on its own 0 to 1 range, so all of them fit in one view. |
| Curve styles | | Shapes the curve between the selected keys: Auto, Ease In-Out, Ease In, Ease Out, Strong, Overshoot, Anticipate, Linear or Hold. |
| Transform Onion Skin | `Shift+G` | Shows ghosts of a layer that is moved by a Transform Mask. Earlier frames are red, later ones blue. |
| Motion Trail | `Shift+T` | Shows the path of the Transform Mask's anchor point, and of any other points you add. |
| Shortcuts in Hebrew layout | | Makes Krita's shortcuts work while the keyboard is set to Hebrew. |

Tools without a shortcut can get one, and the others can be changed, in **Settings > Configure Krita > Keyboard Shortcuts**.

For the onion skin and the motion trail, select the Transform Mask itself. After that they stay visible while you work on its layer.

## Limitations

- The onion skin and the motion trail support the Free mode of Transform Masks. Warp, Cage, Liquify and Mesh are not supported.
- Curve handles can't be edited in the normalized view. Switch back to the regular view for that.
- Marks and holds work on drawn frames. Krita has no colors for the keys of a Transform Mask.
- Krita gives a new drawing the mark of the drawing before it.
- On 1s, 2s and 3s do not run on a layer that has opacity keys between its drawings.
- Ghosts and trails are only drawn over the canvas. They are never part of the image or the render.
- The plugin was tested on Krita 6.0.5, which is built from the same source code as 5.3.5.

## Development

The rules for contributors are in [CLAUDE.md](CLAUDE.md), with more in [docs](docs).

`python build.py` creates `dist/animator_tools.zip`, which holds only the plugin.

Krita's Python API does not cover the timeline and the curves docker, so the plugin reaches them through Qt. The numbers in `animator_tools/kritaui.py` come from the source code of Krita 5.3.5. If a later version changes them, update them there.
