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

The setup and the scripts are in `tests/krita`. Add yours there, as `test_<feature>.py`.

```
tests/krita/setup.sh                  # once, as root on Ubuntu 24.04: installs both Kritas
tests/krita/start.sh 6                # copies the plugin in and (re)starts Krita 6.0.5. 5 is Qt 5
tests/krita/run.sh 6 tests/krita/test_curves.py
tests/krita/exec.sh 6 any_script.py   # runs a script in the Krita that is open
```

- `run.sh` makes a new document `d` with a layer `n` and a Transform Mask `m`, and loads
  `helpers.py`: `ck(name, passed)`, `key(widget, key)`, `wait(ms)`, `at` (the docker), `ui`.
- After `setActiveNode` on 5.2.2, continue in the next script. `test_drawings_*` are an example.
- `test_update.py` needs `python3 tests/krita/update_server.py &`. It replaces the installed
  plugin. `start.sh 6 keep` then starts Krita with the version that the update installed.
- `test_restart.sh 6` checks the Restart Krita button, from outside. It starts Krita itself.
- `test_shortcuts.py` checks every default shortcut for a second owner, and with Hebrew key codes.
  Run it after a merge that brings shortcuts together.
- `test_hebrew_all.py` checks that every shortcut of Krita itself is found in a Hebrew layout.
- `test_sections.py` saves pictures of the panel, closed and open, in `/work/h6` (or `h5`).
- `test_render.py` renders real files, and needs `ffmpeg` in both Kritas (`setup.sh`). Its
  pictures of the panel and the option dialogs are in `/work/h6/render`.
- `test_overlay.py` needs `test_curves.py` before it, in the same `run.sh`.
- `tests/isolated` starts a fresh Krita for each script, several at once, and closes it:
  `python3 tests/isolated/run.py [--root /opt/ten] tests/isolated/test_*.py`. Without `--root`
  it runs on 5.2.2. Use it for tests that a full undo list or many documents would disturb.
- Real key presses: `DISPLAY=:91 xdotool key ...` (`:90` for Qt 5), after `setxkbmap il` for a
  Hebrew layout.
- Known failures on 5.2.2 only: "matrix equals Krita's" and "ghost overlaps the real frame"
  (5.2 calculates masks in another way), "S sets key" (the active layer changes late), and now and then "one undo reverts style".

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
