"""Builds dist/animator_tools.zip for Krita's plugin importer."""
import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
NAME = "animator_tools"

os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
target = os.path.join(ROOT, "dist", NAME + ".zip")
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
    # Krita's importer looks for an entry for the folder itself.
    archive.writestr(NAME + "/", "")
    for name in sorted(os.listdir(os.path.join(ROOT, NAME))):
        if name.endswith((".py", ".html")):
            archive.write(os.path.join(ROOT, NAME, name), NAME + "/" + name)
    archive.write(os.path.join(ROOT, NAME + ".desktop"), NAME + ".desktop")
    archive.write(os.path.join(ROOT, "actions", NAME + ".action"),
                  "actions/" + NAME + ".action")
print(target)
