# Krita Animation Suit

**Animator Tools** is a free Python plugin that brings Maya-style animation tools to Krita: a motion trail you can drag, onion skins for transforms, normalized curves, one-click easing, pose copy and mirror, loops, retiming and more.

![Krita with the Animator Tools panel, a motion trail and transform onion skins](docs/images/overview.png)

**[Download the plugin (ZIP)](https://github.com/shlomiazarshahar-web/Krita-Animation-Suit/archive/refs/heads/main.zip)**

It is made for Krita 5.3 and later. This is an early version, so save your work before you try it on a real project. See [Limitations](#limitations) for what was tested.

## Install

1. [Download the ZIP](https://github.com/shlomiazarshahar-web/Krita-Animation-Suit/archive/refs/heads/main.zip). Do not unpack it.
2. In Krita, choose **Tools > Scripts > Import Python Plugin from File...** and pick the ZIP.
3. Agree to enable the plugin, then restart Krita.
4. Open the panel in **Settings > Dockers > Animator Tools**. Its tools are in sections that open and close with a click on the title. `Shift` with the click opens or closes all of them. The button beside a title opens that section in a window of its own, which can be docked anywhere in Krita.

## Try it in a minute

1. Draw something on a new paint layer, not on the white background, and add a **Transform Mask** to that layer.
2. Select the mask and press `S` to set a key. Go to a later frame, pick the Transform tool, drag the drawing, press `Enter`, and then press `S` again.
3. Press `Shift+T` for the motion trail and `Shift+G` for the onion skin.
4. In the **Animation Curves** docker, drag around the keys to select them, and open the **Curves** section of the panel and click a curve style, such as **Ease In-Out**.

## Updates

When Krita starts, the plugin looks for a new version in this repository and installs it. The panel then shows a **Restart Krita** button, which closes Krita and opens it again. Krita asks about unsaved documents first. Your settings and shortcuts stay as they are.

Turn off **Update automatically** in the panel to stop this. **Check for Updates** does the same at any time.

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
| Zoom In, Zoom Out | Mouse wheel, or `+` and `-`, in the curves docker | Zooms the curves around the pointer. `Ctrl` with the wheel, or the wheel over the frame numbers, zooms only the time. `Shift`, or the wheel over the values, zooms only the values. Drag with `Alt` and the right button to zoom each direction freely, and with the middle button to move the view. |
| Normalized | `N` in the curves docker | Draws every curve on its own 0 to 1 range, so all of them fit in one view. |
| Curve styles | | Shapes the curve between the selected keys: Auto, Ease In-Out, Ease In, Ease Out, Strong, Overshoot, Anticipate, Linear or Hold. |
| Blocking / Spline | | Makes every curve in the document hold. Click again to bring the curves back as they were, also after the file was closed. Keys that were added in blocking get the style of the key before them. |
| Copy Pose, Paste Pose | `Shift+P`, `Shift+V` | Copies the values of all curves of the selected Transform Masks at the current frame, and keys them at another frame or on another mask. Curves that are hidden in the curves docker do not change. |
| Paste Pose Mirrored | `Shift+H` | Pastes the pose mirrored from left to right: opposite rotation and shear, and a move to the other side. |
| Breakdown | `Shift+B`, drag the slider, or type a percentage and press `Enter` | Keys the current frame between the previous key (0%) and the next one (100%), on every curve of the selected masks. The slider goes from -50% to 150%, for an undershoot or an overshoot. |
| Loop | | Repeats the cycle between the first and the last selected curve keys as many times as you set, with real keys. The last key gets the value and the handle of the first, so the seam is smooth. With offset, each repeat goes on from where the last one ended. |
| Retime | | Stretches or squeezes the selected curve keys, from the first one. 200% is twice as long. The handles are scaled too, so the curve keeps its shape. Move later keys also shifts the keys that come after. |
| Overlap | | Delays each layer that is selected in the Layers docker a few frames more than the one before it, for a tail, hair or cloth. Masks and drawings of a layer move together. A negative number moves the animation earlier. |
| Transform Onion Skin | `Shift+G` | Shows ghosts of a layer that is moved by a Transform Mask. Earlier frames are red, later ones blue. |
| Motion Trail | `Shift+T` | Shows the path of the Transform Mask's anchor point, and of any other points you add. |
| Edit Motion Trail | `Shift+E` | Drag a point of the path on the canvas, and the position curves follow. White dots are keys. Dragging another dot adds a key. Hold `Shift` to keep to one axis. |
| Shift and Trace | `Shift+Q` | Shows the drawings before and after the current one on top of the canvas. |
| Move Drawings | `Shift+A` | Moves and rotates those two pictures, to line them up and draw between them. The drawings themselves do not change. |
| Render Animation | | Everything from Krita's **File > Render Animation** window, always open in the panel: frame range, image sequence, video, formats and their options. The button renders with these settings. The range, the speed and the size follow the document, and each open document keeps its own settings. |
| Shortcuts in Hebrew layout | | Makes all of Krita's shortcuts, not only this plugin's, work while the keyboard is set to Hebrew, also after you move a slider. Text fields still type Hebrew. |
| Check for Updates | | Installs the newest version of the plugin. It takes effect after a restart of Krita. |
| Restart Krita | | Closes Krita and opens it again. The button shows after an update. As an action it is always there, so it can get a shortcut. |

Tools without a shortcut can get one, and the others can be changed, in **Settings > Configure Krita > Keyboard Shortcuts**.

<details>
<summary><b>Screenshots</b></summary>

The panel:

<img src="docs/images/panel.png" alt="The Animator Tools panel" width="300">

Normalized curves, each on its own 0 to 1 range:

![Normalized curves](docs/images/normalized-curves.png)

Shift and Trace, with the drawings before and after the current one:

![Shift and Trace](docs/images/shift-and-trace.png)

</details>

For the onion skin and the motion trail, select the Transform Mask itself. After that they stay visible while you work on its layer.

## Limitations

- The onion skin and the motion trail support the Free mode of Transform Masks. Warp, Cage, Liquify and Mesh are not supported.
- Editing the motion trail changes the position only. The mask needs position keys, and it has to be the selected one.
- Shift and Trace works on paint layers in RGB, with 8 or 16 bits. The shifts are kept until the document is closed. They are not saved in the file.
- While Move Drawings is on, the left button and the pen belong to it. The middle button still pans.
- Curve handles can't be edited in the normalized view. Switch back to the regular view for that.
- A mirrored pose turns around the place where the layer was drawn, not around the middle of the canvas. The drawing itself is not flipped. Mirroring supports only the Free mode.
- To paste a pose on several masks at once, their names must be the same as when it was copied, and each name must be used once.
- Blocking / Spline skips locked layers.
- Marks and holds work on drawn frames. Krita has no colors for the keys of a Transform Mask.
- Krita gives a new drawing the mark of the drawing before it.
- On 1s, 2s and 3s do not run on a layer that has opacity keys between its drawings.
- Loop replaces the keys that are already under its repeats. If you change the cycle, run Loop again.
- Retime puts keys on whole frames, so uneven percentages round a little.
- Overlap skips layers without animation, and does not run if one of the layers it has to move is locked or hidden.
- Loop, Retime and Overlap make the clip longer if their keys need it, unless that is turned off in Krita's settings.
- The Render Animation section is empty until the document has a keyframe, because Krita renders only animations. It reads Krita's last settings once for each document, so a later change in Krita's own window does not show in the panel.
- For HDR video, use Krita's own **File > Render Animation**.
- An update always takes effect at the next start of Krita. If a new version does not work, import an older ZIP in the same way as in **Install**, and turn off **Update automatically**.
- Ghosts and trails are only drawn over the canvas. They are never part of the image or the render.
- The tools were tested on Linux, on Krita 6.0.5, which is built from the same source code as 5.3.5. On Windows only some of them were tried, on 5.3.5. macOS was not tested.

## Problems and ideas

Please [open an issue](https://github.com/shlomiazarshahar-web/Krita-Animation-Suit/issues). Say which Krita version and which system you use, and what you did just before the problem.

Pull requests are not accepted at the moment.

## Development

The rules for working on the code are in [CLAUDE.md](CLAUDE.md), with more in [docs](docs).

`python build.py` creates `dist/animator_tools.zip`, which holds only the plugin.

Krita's Python API does not cover the timeline and the curves docker, so the plugin reaches them through Qt. The numbers in `animator_tools/kritaui.py` come from the source code of Krita 5.3.5. If a later version changes them, update them there.

## License

[GNU General Public License, version 3](LICENSE). You may use, change and share the plugin. If you share a changed version, share its source code under the same license.
