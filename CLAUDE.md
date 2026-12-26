# Animator Tools: rules for every development thread

A Python plugin that gives Krita Maya-style animation tools. Its user is an animator
who comes from 3D and works mostly in the curves, on Windows, with Krita 5.3.5.

Read before you write code:

- [docs/CODE.md](docs/CODE.md): how the plugin is built, and Krita's pitfalls.
- [docs/TESTING.md](docs/TESTING.md): what must be tested before a feature is delivered.

## Working in parallel

Several threads change this plugin at the same time.

1. Start from the latest `main`, on your own branch. One branch and one pull request
   for each thread. Never push to another thread's branch.
2. Put each feature in a module of its own, `animator_tools/<feature>.py`.
3. These files are shared: `docker.py`, `extension.py`, `kritaui.py`, `overlay.py`,
   `actions/animator_tools.action`, `README.md`. Add only the lines that connect your
   feature, next to related lines. Do not rename, reorder or reformat what is there.
4. A fix in shared code that others need goes in a small pull request of its own.
5. Push early. Merge `origin/main` into your branch before you start, after another
   pull request is merged, and again before you deliver. Do not rebase a pushed branch.
6. If a merge conflicts, keep both sides' features. Test again whatever the conflict
   touched. If you are not sure what the other side meant, ask its thread.
7. Merge into `main` only after the user has approved that pull request.

## Every feature

- It works as one undo step, and undo restores exactly what was there.
- It works on the Qt 5 and Qt 6 builds of Krita.
- It says what is missing when it cannot run ("Select two or more keys first").
  It never fails silently and never changes something the user did not select.
- It has a button with a tooltip in the docker, and an action, so that the user can
  give it a shortcut. A tool that is used on many frames in a row gets a default one.
- Shortcuts must work while the keyboard is in Hebrew. See docs/CODE.md.
- It follows Maya where Maya has the same tool: same name, same behavior.
- Interface text, code, comments and README are in English.

## Shortcuts

Check a new default shortcut against this list, the open pull requests and Krita's own
defaults (`krita/krita.action`, `krita/kritamenu.action` and the tools' own shortcuts).

| Keys | Where | Tool |
| --- | --- | --- |
| `S` | everywhere | Set Key |
| `Shift+D` | everywhere | Clear Frames |
| `Shift+G` | everywhere | Transform Onion Skin |
| `Shift+T` | everywhere | Motion Trail |
| `Shift+E` | everywhere | Edit Motion Trail |
| `Shift+Q` | everywhere | Shift and Trace |
| `Shift+A` | everywhere | Shift and Trace: Move Drawings |
| `Shift+P`, `Shift+V`, `Shift+H` | everywhere | Copy, Paste and Paste Mirrored Pose |
| `Shift+B` | everywhere | Breakdown |
| `Alt+1`, `Alt+2`, `Alt+3`, `Alt+0` | everywhere | Mark as Key, Breakdown, Inbetween, none |
| `Alt+Left`, `Alt+Right` | everywhere | Previous, next drawing with the same mark |
| `Del` | timeline | Clear Frames |
| `Del`, `Backspace` | curves docker | Delete the selected keys |
| `F` | curves docker | Frame |
| `N` | curves docker | Normalized |
| `+`, `-` | curves docker | Zoom In, Zoom Out |
| Wheel, `Alt`+right drag, middle drag | curves docker | Zoom, zoom, pan |

Prefer a key that works only in the docker where it is used. It takes nothing from the
rest of Krita.

## Delivering

1. Test as docs/TESTING.md says.
2. Update the README table, its limitations, and the shortcut table above.
3. Open a pull request. Say what was tested, on which Krita, and what was not.
4. Build the ZIP with `python build.py`, from a branch that contains the latest `main`.
   Name the feature when you hand it over: installing one replaces the whole plugin, so
   a ZIP from one branch does not have the unmerged features of another.
   A ZIP built from `main` or `test` keeps itself up to date from that branch. See
   "Updates" in docs/CODE.md before you push to either.
5. A feature counts as working only after the user says so on their own computer.
