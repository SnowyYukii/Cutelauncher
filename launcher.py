import json
import os
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

import minecraft_launcher_lib as mll
import webview

# Eigene Azure-App eintragen (siehe Anleitung)
CLIENT_ID = "b1da8dd9-fad2-49d3-8f05-6ec3793af8fd"
REDIRECT_URL = "http://localhost"

# Bei jedem neuen Release hochzählen
VERSION = "1.0"
REPO = "SnowyYukii/Cutelauncher"

MC_DIR = mll.utils.get_minecraft_directory()
# Enthält den Login-Token: diese Datei niemals weitergeben!
TOKEN_FILE = Path.home() / ".mein_launcher.json"


class Api:
    """Alle Methoden ohne _ kann die Oberfläche (ui.html) aufrufen."""

    def __init__(self):
        self._window = None
        self._account = None
        self._pending = None
        self._update_url = None
        self._busy = False

    # Hilfsfunktionen
    def _ui(self, func, *args):
        values = ",".join(json.dumps(a) for a in args)
        self._window.evaluate_js(f"ui.{func}({values})")

    def _run(self, func, *args):
        def wrapper():
            try:
                func(*args)
            except Exception as e:
                self._busy = False
                self._ui("buttons", self._account is not None)
                self._ui("error", f"{type(e).__name__}: {e}")
        threading.Thread(target=wrapper, daemon=True).start()

    def start(self):
        self._run(self._show_installed)
        self._run(self._load_versions)
        if TOKEN_FILE.exists():
            self._run(self._refresh_login)
        # Updates nur in der .exe
        if getattr(sys, "frozen", False):
            threading.Thread(target=self._check_update, daemon=True).start()

    # Versionen
    def _show_installed(self):
        self._ui("installed", [v["id"] for v in mll.utils.get_installed_versions(MC_DIR)])

    def _load_versions(self):
        self._ui("versions", [v["id"] for v in mll.utils.get_version_list() if v["type"] == "release"])
        self._ui("status", "Bereit")

    # Anmeldung
    def login(self):
        url, state, verifier = mll.microsoft_account.get_secure_login_data(CLIENT_ID, REDIRECT_URL)
        self._pending = (state, verifier)
        webbrowser.open(url)

    def finish_login(self, answer):
        def finish():
            state, verifier = self._pending
            code = mll.microsoft_account.parse_auth_code_url(answer.strip(), state)
            self._logged_in(mll.microsoft_account.complete_login(
                CLIENT_ID, None, REDIRECT_URL, code, verifier))
        if answer.strip():
            self._run(finish)

    def _refresh_login(self):
        token = json.loads(TOKEN_FILE.read_text())["refresh_token"]
        self._logged_in(mll.microsoft_account.complete_refresh(
            CLIENT_ID, None, REDIRECT_URL, token))

    def _logged_in(self, account):
        self._account = account
        TOKEN_FILE.write_text(json.dumps({"refresh_token": account["refresh_token"]}))
        self._ui("user", account["name"])
        self._ui("buttons", not self._busy)

    # Spielstart
    def play(self, version, ram):
        if self._busy or not self._account:
            return
        self._busy = True
        self._ui("buttons", False)
        self._run(self._start_game, version, int(ram))

    def _start_game(self, version, ram):
        mll.install.install_minecraft_version(
            version, MC_DIR, callback={"setStatus": lambda t: self._ui("status", t)})
        self._show_installed()
        options = {
            "username": self._account["name"],
            "uuid": self._account["id"],
            "token": self._account["access_token"],
            "jvmArguments": [f"-Xmx{ram}G", "-Xms1G"],
        }
        command = mll.command.get_minecraft_command(version, MC_DIR, options)
        self._ui("status", "Minecraft läuft")
        subprocess.run(command, cwd=MC_DIR)
        self._busy = False
        self._ui("status", "Bereit")
        self._ui("buttons", True)

    # Selbst-Update über GitHub Releases
    def _check_update(self):
        exe = Path(sys.executable)
        try:
            exe.with_suffix(".old").unlink(missing_ok=True)
            api = f"https://api.github.com/repos/{REPO}/releases/latest"
            with urllib.request.urlopen(api, timeout=10) as response:
                release = json.load(response)
            latest = release["tag_name"].lstrip("v")
            if tuple(map(int, latest.split("."))) <= tuple(map(int, VERSION.split("."))):
                return
            url = next(a["browser_download_url"] for a in release["assets"]
                       if a["name"] == "CuteLauncher.exe")
        except Exception:
            return  # offline oder noch kein Release: normal weitermachen
        self._update_url = url
        self._ui("update", latest)

    def update(self):
        self._busy = True
        self._ui("buttons", False)
        self._ui("status", "Lade Update...")
        self._run(self._install_update, self._update_url)

    def _install_update(self, url):
        exe = Path(sys.executable)
        new = exe.with_suffix(".new")
        urllib.request.urlretrieve(url, new)
        exe.rename(exe.with_suffix(".old"))
        new.rename(exe)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen([str(exe)], env=env)
        self._window.destroy()

def main():
    # In der .exe liegen die Dateien in einem temporären Ordner
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    api = Api()
    api._window = webview.create_window(
        "Cute Launcher", str(base / "ui.html"), js_api=api,
        width=800, height=570, resizable=False)
    webview.start()


if __name__ == "__main__":
    main()
