# Testing

A feature is tested inside a real Krita. Reading the code or importing the module does not
show whether Krita accepts what the plugin does.

## Where

| Krita | Why |
| --- | --- |
| 6.0.5 (Qt 6) | The same source as 5.3.5, which the user has. The main test |
| 5.2.2 (Qt 5) | Ubuntu 24.04's package. Shows errors that only PyQt5 has |
| 5.3.5 on Windows | The user's own. Only they can confirm it |

Krita 5.2 has older animation code. If something fails only there, find out whether Qt 5
is the reason before you add a workaround.

Krita needs a display: on a server, run it under Xvfb. If the repository has a `tests/`
folder, use the setup and the scripts there, and add yours to it.

Tools that are used on the canvas have their scripts in `tests/canvas`. `run.sh` there runs
each script in a Krita of its own, with a real mouse, and all of them at the same time.

## Check for every feature

- [ ] The result itself: read the keys, values, tangents or pixels back and compare them
      with the expected numbers. "No error" is not a result.
- [ ] Undo returns to the exact state before, in one step. Redo works too.
- [ ] Nothing selected, one key selected, no document open: a clear message, no error.
- [ ] A locked or hidden layer, a layer without animation.
- [ ] The first frame, the last frame, and keys on neighboring frames.
- [ ] Frames, layers and curves that were not selected did not change.
- [ ] The plugin loads in both Krita versions with no error in the log.
- [ ] The shortcut works from the docker it belongs to, and with a Hebrew layout.
- [ ] Save, close and open the file again, if the feature stores anything in it.
- [ ] A screenshot, if the feature draws something or changes the panel.

After a merge, run the scripts of the features that touch the same files as well.

## Reporting

Say exactly what was tested and what was not. Windows behavior, above all the keyboard and
the pen, is not tested until the user has tried it. When they report a bug, first
reproduce it or find its cause in the source. If you can't, say so and ask one specific
question, instead of sending a guess as a fix.
