"""Builds dist/animator_tools.zip for Krita's plugin importer."""
import json
import os
import subprocess
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "animator_tools"



def git(*args):
    return subprocess.check_output(("git", "-C", ROOT) + args, text=True).strip()


# The updater reads this. It follows the branch only if that is `main` or `test`.
build = {"commit": git("rev-parse", "HEAD"), "date": git("log", "-1", "--format=%cI"),
         "branch": git("rev-parse", "--abbrev-ref", "HEAD")}
if git("status", "--porcelain", "--", NAME, "actions", NAME + ".desktop"):
    build["branch"] += " with local changes"

os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
target = os.path.join(ROOT, "dist", NAME + ".zip")
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
    # Krita's importer looks for an entry for the folder itself.
    archive.writestr(NAME + "/", "")
    for name in sorted(os.listdir(os.path.join(ROOT, NAME))):
        if name.endswith((".py", ".html")):
            archive.write(os.path.join(ROOT, NAME, name), NAME + "/" + name)
    archive.writestr(NAME + "/build.json", json.dumps(build))
    archive.write(os.path.join(ROOT, NAME + ".desktop"), NAME + ".desktop")
    archive.write(os.path.join(ROOT, "actions", NAME + ".action"),
                  "actions/" + NAME + ".action")
    archive.write(os.path.join(ROOT, "LICENSE"), NAME + "/LICENSE")
print(target)
