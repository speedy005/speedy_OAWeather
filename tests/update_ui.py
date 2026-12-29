"""Offline Enigma2 window and worker tests. Neither opkg nor the GUI is run on a receiver."""
import gettext
import hashlib
from io import BytesIO
import importlib.util
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
import tempfile
from threading import get_ident, Thread
from types import SimpleNamespace as NS
from unittest.mock import patch
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
v = (root / "VERSION").read_text().strip()
ipk = next((root / v).glob("*.ipk"))
data = ipk.read_bytes()
info = json.loads((root / v / "version.json").read_text())
assert info["sha256"] == hashlib.sha256(data).hexdigest()
assert info["version"] == v
thread = get_ident()
events = Queue()


class Widget:
    def __init__(self, value=""):
        self.values = [value]

    def setText(self, value):
        assert get_ident() == thread
        self.values.append(value)

    setValue = setText

    def getText(self):
        return self.values[-1]

    def lastPage(self):
        pass

    pageUp = pageDown = lastPage


class Screen(dict):
    def __init__(self, session):
        self.session = session
        self.onLayoutFinish = []
        self.closed = False

    def close(self):
        self.closed = True

    def setTitle(self, title):
        self.title = title


class Session:
    def __init__(self):
        self.calls = []

    def open(self, cls, *args, **kw):
        assert get_ident() == thread
        self.calls.append((cls, args, kw))

    def openWithCallback(self, cb, cls, *args, **kw):
        self.cb = cb
        self.open(cls, *args, **kw)


def post(fn, *args):
    events.put((fn, args))


def defer(fn, *args):
    def callbacks(done, failed):
        def worker():
            try:
                post(done, fn(*args))
            except Exception as error:
                post(failed, NS(value=error))
        Thread(target=worker, daemon=True).start()
    return NS(addCallbacks=callbacks)


box = NS(TYPE_YESNO=1, TYPE_ERROR=2)
restart = object()
sys.modules.update({
    "Components.ActionMap": NS(ActionMap=lambda *a: a[1]), "Components.Label": NS(Label=Widget),
    "Components.ProgressBar": NS(ProgressBar=Widget), "Components.ScrollLabel": NS(ScrollLabel=Widget),
    "Screens.Screen": NS(Screen=Screen), "Screens.MessageBox": NS(MessageBox=box),
    "Screens.Standby": NS(TryQuitMainloop=restart),
    "twisted.internet": NS(reactor=NS(callFromThread=post)), "twisted.internet.threads": NS(deferToThread=defer),
    "fixture": NS(__version__=v, _=str)
})
spec = importlib.util.spec_from_file_location("fixture.updater", root / "updater.py")
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
Window = u.progress_screen()
assert {e.get("name") for e in ElementTree.fromstring(Window.skin)} == {"step","percent","bar","log","heading","hint"}


class Download(BytesIO):
    def geturl(self):
        return info["url"]
    headers = {"Content-Length":str(len(data))}


def exercise():
    session = Session()
    win = Window(session, info)
    win.dismiss()
    assert not win.closed
    win.start()
    while win.running:
        fn, args = events.get(timeout=15)
        fn(*args)
    assert events.empty()
    return win, session


def success(win, session):
    values = win["bar"].values[1:]
    assert values == sorted(values) and {0, 40, 50, 75, 95, 100} <= set(values)
    assert win["percent"].getText() == "100 %"
    assert session.calls[-1][2] == {"type":1, "default":False}
    assert "opkg live" in win["log"].getText()
    session.cb(False)
    assert len(session.calls)==1
    win.dismiss()
    assert win.closed


with tempfile.TemporaryDirectory() as td:
    temp = Path(td)
    # Exercise the installed release against a disposable next-version fixture.
    old = ipk
    trial = temp / "trial"
    subprocess.run(["dpkg-deb", "-R", old, trial], check=True)
    plugin = trial / "usr/lib/enigma2/python/Plugins/Extensions/speedy_OAWeather"
    assert (plugin / "updater.py").read_bytes() == (root / "updater.py").read_bytes()
    future = "2099.1.1"
    (plugin / "VERSION").write_text(future+"\n")
    index = json.loads((plugin / "installed.json").read_bytes())
    index["version"] = future
    index["files"]["Plugins/Extensions/speedy_OAWeather/VERSION"] = hashlib.sha256((plugin/"VERSION").read_bytes()).hexdigest()
    (plugin / "installed.json").write_text(json.dumps(index))
    control = trial / "DEBIAN/control"
    control.write_text(control.read_text().replace(v+"-r0", future+"-r0"))
    package = temp / u.filename(future)
    subprocess.run(["dpkg-deb","--root-owner-group","-Zgzip","--build",trial,package],check=True)
    data = package.read_bytes()
    Download.headers = {"Content-Length":str(len(data))}
    info.update(version=future, url=u.RAW+"packages/"+package.name, sha256=hashlib.sha256(data).hexdigest())
    dest = temp / "receiver"
    u.BASE = dest / "usr/lib/enigma2/python"
    u.PLUGIN = u.BASE / "Plugins/Extensions/speedy_OAWeather"
    u.BACKUPS = temp / "backups"
    opkg = temp / "opkg"
    opkg.write_text("""#!/bin/sh
set -eu
echo "opkg live"
if [ -f "$TESTROOT/both" ]; then echo "both failed" >&2; exit 10; fi
if [ "$1" = install ] && [ -f "$TESTROOT/fail" ]; then echo "simulated opkg failure" >&2; exit 9; fi
if [ "$1" = install ] && [ -f "$TESTROOT/noop" ]; then exit 0; fi
if [ "$1" = --force-downgrade ]; then shift 2; fi
test "$1" = install
dpkg-deb -x "$2" "$TESTROOT"
""")
    opkg.chmod(0o755)
    os.environ.update(PATH=td+":"+os.environ["PATH"], TESTROOT=str(dest))
    u.urlopen = lambda *a, **k: Download(data)
    def reset():
        subprocess.run(["dpkg-deb","-x",old,dest],check=True)
        u._restart = False
        u._ = str

    reset()
    u._ = str
    reset()
    class Manifest(BytesIO):
        headers = {}
        def geturl(self):
            return u.RAW+"version.json"
    with patch.object(u, "urlopen", lambda *a, **k: Manifest(json.dumps(info).encode())):
        assert u.check() == info
    for field in ("branch", "url", "repository", "package", "version", "sha256"):
        with patch.object(u, "urlopen", lambda *a, **k: Manifest(json.dumps({**info,field:"bad"}).encode())):
            try:
                u.check()
            except ValueError:
                continue
            raise AssertionError(field)
    print("OK verified metadata, six invalid manifests rejected")
    for mo in sorted(root.glob("locale/*/LC_MESSAGES/*.mo")):
        with mo.open("rb") as f:
            u._ = gettext.GNUTranslations(f).gettext
        win, session = exercise()
        success(win, session)
        question = session.calls[0][1][0]
        assert question == u._("Installation successful. Would you like to restart the GUI now?")
        if mo.parents[1].name == "de":
            assert question == "Installation erfolgreich. Möchtest du die GUI jetzt neu starten?"
        assert u._restart and u.run("check")==u._("Restart Enigma2.")
        reset()
    print("OK 15 languages, worker, live output, verified install, 100%, No, restart lock")
    win, session = exercise()
    session.cb(True)
    assert session.calls[-1][:2] == (restart, (3,))
    print("OK Yes requests GUI restart only")
    for fault in ("both", "fail", "noop", "modified", "sha256", "space", "redirect", "truncated"):
        reset()
        flag = dest/fault
        flag.touch()
        if fault == "modified":
            (u.BASE/"Components/Converter/speedy_OAWeather.py").write_bytes(b"edited")
        with patch.object(u, "urlopen", u.urlopen), patch.object(u,"backup",u.backup):
            if fault == "sha256":
                u.urlopen = lambda *a, **k: Download(b"X"+data[1:])
            if fault == "space":
                u.backup = lambda *a: (_ for _ in ()).throw(OSError(28, "space"))
            if fault == "redirect":
                def bad(*a, **k):
                    stream = Download(data)
                    stream.geturl = lambda: "https://invalid.example/"
                    return stream
                u.urlopen = bad
            if fault == "truncated":
                u.urlopen = lambda *a, **k: Download(data[:-1])
            win, session = exercise()
        flag.unlink()
        assert win.percent < 100 and session.calls[-1][2]["type"]==2
        reason = session.calls[-1][1][0]
        assert {"both":"Rollback failed:", "fail":"simulated opkg failure","noop":"installed.json","modified":"Converter/speedy_OAWeather.py",
                "sha256":"SHA-256","space":"free space","redirect":"address","truncated":"Incomplete"}[fault] in reason
        if fault in ("fail","noop"):
            assert "Backup restored" in reason
            u.confirm_version(v)
        assert (u.PLUGIN/"VERSION").read_text().strip()==v
        print("OK",fault)
