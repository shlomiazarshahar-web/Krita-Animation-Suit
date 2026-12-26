"""Updates the plugin from its GitHub repository.

build.json says which commit is installed, and from which branch. The plugin follows
that branch: `main` holds the approved version, `test` the one that waits for a test.
Builds of any other branch are never replaced without asking.
"""
import io
import json
import os
import shutil
import tempfile
import zipfile

from .qt import *

NAME = "animator_tools"
CHANNELS = ("main", "test")
API = "https://api.github.com/repos/shlomiazarshahar-web/Krita-Animation-Suit/commits/"
ARCHIVE = "https://codeload.github.com/shlomiazarshahar-web/Krita-Animation-Suit/zip/"
PLUGIN = os.path.dirname(os.path.abspath(__file__))
# Exists while an automatic check runs. If it is there when Krita starts, the last check
# did not end, perhaps because Krita crashed. Then the next start must be a safe one.
RUNNING = os.path.join(PLUGIN, "update_check.running")


class UpdateError(Exception):
    """An update that cannot be installed. The text is for the user."""


def read_build(folder=PLUGIN):
    """The installed commit, date and branch. Empty for a copy of the source code."""
    try:
        with open(os.path.join(folder, "build.json"), encoding="utf-8") as file:
            build = json.load(file)
        # Git fills in the commit only when it makes an archive.
        if build["commit"].startswith("$"):
            return {}
        return {key: str(build[key]) for key in ("commit", "date", "branch")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def describe(build):
    if not build:
        return "Version: unknown (source code)"
    text = "Version: %s, %s" % (build["date"][:10], build["commit"][:7])
    return text if build["branch"] == "main" else text + " (%s)" % build["branch"]


def install(data, build, plugin=PLUGIN):
    """Replace the plugin's files with those of a GitHub archive.

    Everything is unpacked and checked first. If a file can't be replaced, the
    old version is put back.
    """
    pykrita = os.path.dirname(plugin)
    actions = os.path.join(os.path.dirname(pykrita), "actions")
    # In the same folder, so that moving the files is a rename.
    work = None
    try:
        work = tempfile.mkdtemp(prefix=NAME + "_update_", dir=pykrita)
        new = _unpack(data, build, work)
        os.makedirs(actions, exist_ok=True)
        _swap([(os.path.join(new, NAME), plugin),
               (os.path.join(new, NAME + ".desktop"), plugin + ".desktop"),
               (os.path.join(new, "actions", NAME + ".action"),
                os.path.join(actions, NAME + ".action"))],
              os.path.join(work, "old"))
    except OSError as error:
        raise UpdateError("Could not replace the plugin's files: %s" % error)
    finally:
        if work:
            shutil.rmtree(work, ignore_errors=True)


def _unpack(data, build, work):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(work)
            root = archive.namelist()[0].split("/")[0]
    except (zipfile.BadZipFile, IndexError, EOFError):
        raise UpdateError("The download is damaged. Try again")
    new = os.path.join(work, root)
    package = os.path.join(new, NAME)
    for path in (os.path.join(package, "__init__.py"),
                 os.path.join(package, "update.py"),
                 os.path.join(new, NAME + ".desktop"),
                 os.path.join(new, "actions", NAME + ".action")):
        if not os.path.isfile(path):
            raise UpdateError("The new version has no %s, so it was not installed"
                              % os.path.basename(path))
    # A file that this Krita's Python can't read would leave the user without a plugin.
    for folder, _, names in os.walk(package):
        for name in names:
            if name.endswith(".py"):
                with open(os.path.join(folder, name), "rb") as file:
                    try:
                        compile(file.read(), name, "exec")
                    except (SyntaxError, ValueError):
                        raise UpdateError("The new version has an error in %s, so it "
                                          "was not installed" % name)
    with open(os.path.join(package, "build.json"), "w", encoding="utf-8") as file:
        json.dump(build, file)
    return new


def _swap(pairs, old):
    os.mkdir(old)
    done = []
    try:
        for i, (source, target) in enumerate(pairs):
            backup = os.path.join(old, str(i))
            if os.path.exists(target):
                os.rename(target, backup)
            done.append((backup, target))
            os.rename(source, target)
    except OSError:
        for backup, target in reversed(done):
            if os.path.isdir(target):
                shutil.rmtree(target)
            elif os.path.exists(target):
                os.remove(target)
            if os.path.exists(backup):
                os.rename(backup, target)
        raise


class Updater(QObject):
    """Checks, downloads and installs, without holding up Krita.

    There is one for all of Krita's windows.
    """

    message = pyqtSignal(str)
    busy_changed = pyqtSignal(bool)
    installed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.running = read_build()
        self.busy = False
        self.checked = False
        self.last_message = ""
        self.network = self.reply = self.done = None

    def start_automatic(self):
        """The check when Krita starts."""
        if self.checked:
            return
        self.checked = True
        if not self.running:
            return
        if self.running["branch"] not in CHANNELS:
            self._say("This is a trial build of %s. It does not update by itself"
                      % self.running["branch"])
            return
        if os.path.exists(RUNNING):
            self._clear_running()
            self._say("The last automatic check did not finish, so this one was skipped. "
                      "You can use Check for Updates")
            return
        try:
            open(RUNNING, "w").close()
        except OSError:
            pass  # The check itself needs no such file.
        self.check()

    def needs_confirmation(self):
        """Whether an update would replace something other than an older version."""
        return read_build().get("branch") not in CHANNELS

    def check(self):
        if self.busy:
            return
        if QNetworkAccessManager is None:
            self._say("This Krita has no network support for plugins")
            return
        branch = read_build().get("branch")
        self._set_busy(True)
        self._say("Checking for updates...")
        self._find(branch if branch in CHANNELS else "main")

    def _find(self, branch):
        self._get(API + branch, lambda status, data, error:
                  self._found(branch, status, data, error))

    def _found(self, branch, status, data, error):
        if branch != "main" and status in (404, 422):
            # The test is over and its branch was deleted.
            self._find("main")
            return
        if status in (403, 429):
            self._finish("GitHub allows no more checks right now. Try again in an hour")
            return
        if error:
            self._finish("Could not check for updates: " + error)
            return
        try:
            found = json.loads(data.decode("utf-8"))
            build = {"commit": found["sha"], "branch": branch,
                     "date": found["commit"]["committer"]["date"]}
        except (ValueError, KeyError, TypeError):
            self._finish("Could not check for updates: GitHub sent an unexpected answer")
            return
        installed = read_build()
        if installed.get("commit") == build["commit"]:
            if installed != build:
                # The same version, now on another branch.
                try:
                    with open(os.path.join(PLUGIN, "build.json"), "w",
                              encoding="utf-8") as file:
                        json.dump(build, file)
                except OSError as problem:
                    self._finish("Could not save the version: %s" % problem)
                    return
            if self.needs_restart():
                self._finish_installed()
            else:
                self._finish("The plugin is up to date")
            return
        self._say("Downloading the new version...")
        self._get(ARCHIVE + build["commit"], lambda status, data, error:
                  self._downloaded(build, data, error))

    def _downloaded(self, build, data, error):
        if error:
            self._finish("Could not download the update: " + error)
            return
        try:
            install(data, build)
        except UpdateError as problem:
            self._finish(str(problem))
            return
        self._finish_installed()

    def needs_restart(self):
        """Whether a newer version is installed than the one that runs."""
        return read_build().get("commit") != self.running.get("commit")

    def _finish_installed(self):
        self._finish("The new version is installed. Restart Krita to use it")
        self.installed.emit()

    def _get(self, url, done):
        if self.network is None:
            self.network = QNetworkAccessManager(self)
            self.network.finished.connect(self._received)
        request = QNetworkRequest(QUrl(url))
        # GitHub refuses requests without a user agent.
        request.setRawHeader(b"User-Agent", b"animator-tools-updater")
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        request.setTransferTimeout(30000)
        self.done = done
        self.reply = self.network.get(request)

    def _received(self, reply):
        # Not a function connected to the reply itself: Python's garbage collector
        # clears that one while Qt still calls it, which crashes Krita.
        done, self.done, self.reply = self.done, None, None
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        failed = reply.error() != QNetworkReply.NetworkError.NoError
        error = reply.errorString() if failed else ""
        data = bytes(reply.readAll())
        reply.deleteLater()
        done(status, data, error)

    def _clear_running(self):
        try:
            os.remove(RUNNING)
        except OSError:
            pass

    def _finish(self, text):
        self._clear_running()
        self._set_busy(False)
        self._say(text)

    def _set_busy(self, busy):
        self.busy = busy
        self.busy_changed.emit(busy)

    def _say(self, text):
        self.last_message = text
        self.message.emit(text)


updater = Updater()
