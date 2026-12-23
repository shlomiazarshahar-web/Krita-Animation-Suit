"""Runs test scripts inside a real Krita.

    python tests/isolated/run.py [--root CHROOT] tests/isolated/test_*.py

Each script gets its own Krita, all of them at the same time, with a fresh
profile, this copy of the plugin and a virtual display. Needs Xvfb and Krita, on
this machine or in the chroot given with --root (tests/krita/setup.sh makes
one). The script defines run(t), where t is the helper from harness.py.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CONFIG = """[python]
enable_animator_tools=true
enable_harness=true
"""


def start(script, chroot, display):
    name = os.path.splitext(os.path.basename(script))[0]
    home = "/tmp/krita_" + name
    outside = chroot + home
    shutil.rmtree(outside, ignore_errors=True)
    plugins = outside + "/.local/share/krita/pykrita"
    os.makedirs(plugins)
    os.makedirs(outside + "/.config")
    os.makedirs(outside + "/run", mode=0o700)
    shutil.copytree(ROOT + "/animator_tools", plugins + "/animator_tools")
    shutil.copy(ROOT + "/animator_tools.desktop", plugins)
    shutil.copytree(ROOT + "/actions", outside + "/.local/share/krita/actions")
    shutil.copy(HERE + "/harness.py", plugins)
    shutil.copy(HERE + "/harness.desktop", plugins)
    shutil.copy(script, outside + "/script.py")
    with open(outside + "/.config/kritarc", "w") as f:
        f.write(CONFIG)
    env = {"HOME": home, "XDG_RUNTIME_DIR": home + "/run", "LANG": "C.UTF-8",
           "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "QT_LOGGING_RULES": "*.debug=false",
           "PYTHONDONTWRITEBYTECODE": "1", "LIBGL_ALWAYS_SOFTWARE": "1"}
    command = ["xvfb-run", "-n", str(display), "-s", "-screen 0 1600x1000x24", "krita", "--nosplash"]
    if chroot:
        command = ["chroot", chroot] + command
    log = open(outside + "/log.txt", "w")
    time.sleep(1)  # Several X servers that start together sometimes fail.
    return name, outside, subprocess.Popen(command, env=env, stdout=log,
                                           stderr=subprocess.STDOUT)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="")
    parser.add_argument("scripts", nargs="+")
    options = parser.parse_args()
    failed = False
    # Displays of our own, so that several runs at the same time do not collide.
    display = 100 + os.getpid() % 1000 * 20
    running = [start(script, options.root.rstrip("/"), display + i)
               for i, script in enumerate(options.scripts)]
    for name, home, process in running:
        try:
            process.wait(300)
        except subprocess.TimeoutExpired:
            process.kill()
        try:
            with open(home + "/result.txt") as f:
                result = f.read()
        except FileNotFoundError:
            result = "FAILED: no result, see %s/log.txt\n" % home
        failed = failed or "FAILED" in result or "DONE" not in result
        print("== %s\n%s" % (name, result), flush=True)
    sys.exit(failed)


main()
