"""The updater. Needs update_server.py running. Replaces the installed plugin in the
test profile with a changed copy, so start Krita again after it."""
import gc, io, json, os, shutil, zipfile
import animator_tools.update as U
HOME = os.path.basename(os.environ["HOME"])
SRV = "/work/%s/update" % HOME
shutil.rmtree(SRV, ignore_errors=True)
os.makedirs(SRV)
U.API, U.ARCHIVE = "http://127.0.0.1:8099/%s/api/" % HOME, "http://127.0.0.1:8099/%s/zip/" % HOME
up = U.updater
# Collecting garbage while a request runs has crashed Krita.
collect = QTimer()
collect.timeout.connect(gc.collect)
collect.start(10)
PY = os.path.dirname(U.PLUGIN)
ACTION = os.path.join(os.path.dirname(PY), "actions", "animator_tools.action")
KEEP = {}
for folder, _, names in os.walk(U.PLUGIN):
    if "__pycache__" not in folder:
        for f in names:
            KEEP["animator_tools/" + f] = open(os.path.join(folder, f), "rb").read()
KEEP["animator_tools.desktop"] = open(U.PLUGIN + ".desktop", "rb").read()
KEEP["actions/animator_tools.action"] = open(ACTION, "rb").read()

def commit(sha, branch, changes=None, drop=()):
    files = dict(KEEP, **(changes or {}))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Repo-%s/" % sha, "")
        for name, data in files.items():
            if name not in drop:
                z.writestr("Repo-%s/%s" % (sha, name), data)
    open("%s/%s.zip" % (SRV, sha), "wb").write(b.getvalue())
    head(sha, branch)

def head(sha, branch):
    json.dump({"sha": sha, "commit": {"committer": {"date": "2027-01-02T03:04:05Z"}}},
              open("%s/%s.json" % (SRV, branch), "w"))

def set_build(sha, branch):
    b = {"commit": sha, "date": "2026-01-01T00:00:00Z", "branch": branch}
    json.dump(b, open(os.path.join(U.PLUGIN, "build.json"), "w"))
    up.running = b
    up.checked = False
    up.last_message = ""

def finish():
    for _ in range(100):
        wait(50)
        if not up.busy:
            return up.last_message

def disk():
    out = {}
    for folder, _, names in os.walk(U.PLUGIN):
        if "__pycache__" not in folder:
            for f in names:
                if f != "build.json":
                    out[os.path.relpath(os.path.join(folder, f), PY)] = \
                        open(os.path.join(folder, f), "rb").read()
    out["action"] = open(ACTION, "rb").read()
    out["desktop"] = open(U.PLUGIN + ".desktop", "rb").read()
    return out

def clean():
    return not [n for n in os.listdir(PY) if "_update_" in n]

first = disk()
ck("source copy has no version", U.read_build() == {}, U.read_build())
up.checked = False
up.start_automatic()
ck("source copy is left alone", not up.busy)
ck("source copy asks first", up.needs_confirmation())

labels = [l for l in at.findChildren(QLabel)]
button = [b for b in at.findChildren(QPushButton) if b.text() == "Check for Updates"][0]

restart = [b for b in at.findChildren(QPushButton) if b.text() == "Restart Krita"][0]
set_build("aaa1", "main")
head("aaa1", "main")
button.click()
ck("button is off while busy", not button.isEnabled())
ck("no restart button yet", restart.isHidden())
ck("up to date", finish() == "The plugin is up to date", up.last_message)
ck("button is on again", button.isEnabled())
ck("message in the panel", any(l.text() == up.last_message for l in labels))

set_build("aaa1", "claude/x")
up.start_automatic()
ck("trial build is left alone", not up.busy and "claude/x" in up.last_message, up.last_message)

set_build("aaa1", "main")
for what, zipped, text in (
        ("syntax error", {"changes": {"animator_tools/new.py": b"def x(:"}}, "error in new.py"),
        ("missing file", {"drop": ("animator_tools/update.py",)}, "no update.py")):
    commit("bad1", "main", **zipped)
    up.check()
    ck(what + " refused", text in finish(), up.last_message)
    ck(what + " changes nothing", disk() == first and U.read_build()["commit"] == "aaa1" and clean())
open(SRV + "/bad1.zip", "wb").write(b"PK broken")
up.check()
ck("damaged download", "damaged" in finish() and disk() == first and clean(), up.last_message)
os.remove(SRV + "/bad1.zip")
up.check()
ck("download fails", "Could not download" in finish() and disk() == first, up.last_message)
open(SRV + "/main.json", "w").close()
up.check()
ck("rate limit", "in an hour" in finish(), up.last_message)
api = U.API
U.API = "http://127.0.0.1:8098/"
up.check()
ck("offline", "Could not check" in finish(), up.last_message)
U.API = api

# A file that can't be replaced: the old version comes back.
commit("bbb2", "main", {"animator_tools/new.py": b"x = 1\n"})
real = os.rename
def rename(a, b):
    if b.endswith(".action") and "Repo" in a:
        raise PermissionError("in use")
    real(a, b)
os.rename = rename
try:
    up.check()
    ck("locked file", "Could not replace" in finish(), up.last_message)
finally:
    os.rename = real
ck("rolled back", disk() == first and U.read_build()["commit"] == "aaa1" and clean())

set_build("aaa1", "main")
head("aaa1", "main")
open(U.RUNNING, "w").close()
up.start_automatic()
ck("check after a crash is skipped", not up.busy and "skipped" in up.last_message, up.last_message)
up.checked = False
up.start_automatic()
ck("marked while running", os.path.exists(U.RUNNING))
ck("mark is removed", finish() == "The plugin is up to date" and not os.path.exists(U.RUNNING))

# A real update, by itself, on the test branch. A file that is gone must go.
set_build("aaa1", "test")
open(os.path.join(U.PLUGIN, "gone.py"), "w").close()
action = KEEP["actions/animator_tools.action"].replace(b"Shift+G", b"Shift+J")
commit("ccc3", "test", {"animator_tools/new.py": b"x = 1\n", "actions/animator_tools.action": action})
up.start_automatic()
ck("automatic update", "Restart Krita" in finish(), up.last_message)
now = disk()
ck("restart button shows", not restart.isHidden())
ck("files replaced", now["animator_tools/new.py"] == b"x = 1\n" and now["action"] == action
   and "animator_tools/gone.py" not in now and clean())
ck("version saved", U.read_build() == {"commit": "ccc3", "branch": "test", "date": "2027-01-02T03:04:05Z"}, U.read_build())
up.check()
ck("still asks for a restart", "Restart Krita" in finish(), up.last_message)
up.running = U.read_build()
os.remove(SRV + "/test.json")
head("ccc3", "main")
up.check()
ck("test branch gone, back to main", finish() == "The plugin is up to date"
   and U.read_build()["branch"] == "main", (up.last_message, U.read_build()))
ck("action exists", Application.action("animator_tools_update") is not None)
collect.stop()
print("failed:", fails)
