"""The Windows program: the same app, with its own window and an icon next to the clock. Data in %LOCALAPPDATA%\\Compta Winbooks.

--hidden : no window, only the icon. It keeps Winbooks in step.
--quit   : asks the running program to stop (used by the installer).
"""
import ctypes
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import httpx

HOME = Path(os.environ.setdefault("COMPTA_DATA", str(Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Compta Winbooks")))
URL = f"http://127.0.0.1:{os.environ.get('COMPTA_PORT') or 8765}"


def running() -> bool:
    try:
        return "server" in httpx.get(URL + "/api/session", timeout=2, trust_env=False).json()
    except (httpx.HTTPError, ValueError, TypeError):
        return False


def window(*_):
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        edge = Path(os.environ.get(base) or "x") / "Microsoft/Edge/Application/msedge.exe"
        if edge.exists():
            return subprocess.Popen([str(edge), f"--app={URL}", "--window-size=1500,950"])
    webbrowser.open(URL)


def stop_running():
    try:
        httpx.post(URL + "/api/quit", headers={"x-compta": "1"}, timeout=5, trust_env=False)
    except httpx.HTTPError:
        return  # not running
    for _ in range(50):
        if not running():
            break
        time.sleep(0.2)
    time.sleep(1)  # the time to release its files


def main():
    if "--quit" in sys.argv:
        return stop_running()
    show = "--hidden" not in sys.argv
    if running():
        return show and window()
    HOME.mkdir(parents=True, exist_ok=True)
    log = HOME / "journal.txt"
    if log.exists() and log.stat().st_size > 2_000_000:
        log.replace(log.with_suffix(".old.txt"))
    sys.stdout = sys.stderr = log.open("a", encoding="utf-8", buffering=1)  # a program with a window has no console
    import pystray
    from PIL import Image

    from . import agent
    from .app import app, server
    icon = pystray.Icon("compta", Image.open(Path(__file__).with_name("logo.ico")), "Compta Winbooks",
                        pystray.Menu(pystray.MenuItem("Ouvrir", window, default=True), pystray.MenuItem("Quitter", lambda icon, _: icon.stop())))
    agent.told = lambda text: icon.notify(text, "Compta Winbooks")
    app.post("/api/quit")(lambda: threading.Timer(0.3, icon.stop).start())
    web = server()
    threading.Thread(target=web.run, daemon=True).start()
    for _ in range(100):
        if web.started:
            break
        time.sleep(0.1)
    else:
        ctypes.windll.user32.MessageBoxW(0, f"Le programme n'a pas pu démarrer. Un autre programme utilise peut-être l'adresse {URL}.\n\nDétails : {log}", "Compta Winbooks", 0x10)
        sys.exit(1)
    if show:
        window()
    icon.run()
    web.should_exit = True
    time.sleep(0.5)
    os._exit(0)  # do not wait for a model that is still answering: unfinished readings start again next time (pipeline.recover)


if __name__ == "__main__":
    main()
