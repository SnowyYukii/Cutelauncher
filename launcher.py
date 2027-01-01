import base64
import gzip
import io
import json
import os
import re
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import minecraft_launcher_lib as mll
import webview
from mcstatus import JavaServer

CLIENT_ID = "b1da8dd9-fad2-49d3-8f05-6ec3793af8fd"
REDIRECT_URL = "http://localhost"

# Bei jedem neuen Release hochzählen
VERSION = "1.0"
REPO = "SnowyYukii/Cutelauncher"

MC_DIR = mll.utils.get_minecraft_directory()
# Enthält den Login-Token: diese Datei niemals weitergeben!
TOKEN_FILE = Path.home() / ".mein_launcher.json"


# Einstellungen, eigene Instanzen und Hintergrundbilder
DATA_DIR = Path.home() / "CuteLauncher"
SETTINGS_FILE = DATA_DIR / "settings.json"
DEFAULTS = {
    "lang": "en",
    "colors": ["#10b981", "#0f766e", "#5b3fc4"],
    "ram": 4,
    "java": "",
    "resolution": "854x480",
    "todos": [],
    "instances": [],
    "playtime": {},
    "last": "",
}


def read_nbt(stream, tag):
    """Liest so viel NBT, wie für servers.dat nötig ist."""
    def number(fmt):
        return struct.unpack(fmt, stream.read(struct.calcsize(fmt)))[0]
    formats = {1: ">b", 2: ">h", 3: ">i", 4: ">q", 5: ">f", 6: ">d"}
    if tag in formats:
        return number(formats[tag])
    if tag == 8:
        return stream.read(number(">H")).decode("utf-8", "replace")
    if tag == 9:
        item, count = number(">b"), number(">i")
        return [read_nbt(stream, item) for _ in range(count)]
    if tag == 10:
        result = {}
        while (item := number(">b")) != 0:
            name = read_nbt(stream, 8)
            result[name] = read_nbt(stream, item)
        return result
    if tag in (7, 11, 12):
        size = {7: 1, 11: 4, 12: 8}[tag]
        return stream.read(number(">i") * size)
    raise ValueError("Unbekannter NBT-Typ")


def load_servers(folder):
    try:
        data = (Path(folder) / "servers.dat").read_bytes()
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        stream = io.BytesIO(data)
        stream.read(1)
        read_nbt(stream, 8)
        servers = read_nbt(stream, 10).get("servers", [])
        return [(s.get("name", s["ip"]), s["ip"]) for s in servers if not s.get("hidden")]
    except (OSError, ValueError, KeyError, struct.error):
        return []


def ping(server):
    name, address = server
    try:
        status = JavaServer.lookup(address, timeout=3).status()
        return {"name": name, "address": address, "players": status.players.online}
    except Exception:
        return {"name": name, "address": address, "players": None}


def loader_of(version):
    for key, label in (("neoforge", "NeoForge"), ("fabric", "Fabric"), ("quilt", "Quilt"), ("forge", "Forge")):
        if key in version.lower():
            return label
    return "Vanilla"


def version_tuple(version):
    match = re.match(r"^(\d+)\.(\d+)", version)
    return (int(match[1]), int(match[2])) if match else (99, 0)


class Api:
    """Alle Methoden ohne _ kann die Oberfläche (ui.html) aufrufen."""

    def __init__(self):
        self._window = None
        self._account = None
        self._pending = None
        self._update_url = None
        self._busy = False
        self._lock = threading.Lock()
        self._settings = json.loads(json.dumps(DEFAULTS))
        try:
            self._settings.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    # Hilfsfunktionen
    def _ui(self, func, *args):
        values = ",".join(json.dumps(a) for a in args)
        self._window.evaluate_js(f"ui.{func}({values})")

    def _run(self, func, *args, game=False):
        def wrapper():
            try:
                func(*args)
            except Exception as e:
                if game:
                    self._busy = False
                    self._ui("busy", False)
                self._ui("error", f"{type(e).__name__}: {e}")
        threading.Thread(target=wrapper, daemon=True).start()

    def _save(self):
        with self._lock:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            temp = SETTINGS_FILE.with_suffix(".tmp")
            temp.write_text(json.dumps(self._settings), encoding="utf-8")
            temp.replace(SETTINGS_FILE)

    def set_setting(self, key, value):
        if key in ("lang", "colors", "ram", "java", "resolution", "todos", "last"):
            self._settings[key] = value
            self._save()

    def start(self):
        self._ui("settings", self._settings)
        self._run(self._send_instances)
        self._run(self._load_versions)
        self._run(self._watch_servers)
        if TOKEN_FILE.exists():
            self._run(self._refresh_login)
        # Updates nur in der .exe
        if getattr(sys, "frozen", False):
            threading.Thread(target=self._check_update, daemon=True).start()

    def _load_versions(self):
        self._ui("versions", [v["id"] for v in mll.utils.get_version_list() if v["type"] == "release"])

    # Instanzen
    def _instances(self):
        """Eigene Instanzen plus alle Versionen aus dem normalen .minecraft-Ordner."""
        result = []
        for inst in self._settings["instances"]:
            folder = DATA_DIR / "instances" / inst["id"]
            result.append(dict(inst, folder=str(folder), own=True))
        for v in mll.utils.get_installed_versions(MC_DIR):
            result.append({"id": v["id"], "name": v["id"], "version": v["id"],
                           "loader": loader_of(v["id"]), "folder": MC_DIR, "own": False})
        return result

    def _find(self, instance_id):
        return next(i for i in self._instances() if i["id"] == instance_id)

    def _background(self, instance_id):
        safe = base64.urlsafe_b64encode(instance_id.encode()).decode()
        return DATA_DIR / "backgrounds" / safe

    def _send_instances(self):
        result = self._instances()
        for inst in result:
            inst["mods"] = len(list((Path(inst["folder"]) / "mods").glob("*.jar")))
            inst["playtime"] = self._settings["playtime"].get(inst["id"], 0)
            image = self._background(inst["id"])
            inst["image"] = image.read_text() if image.exists() else None
        self._ui("instances", result)

    def refresh(self):
        self._run(self._send_instances)

    def create_instance(self, name, version, loader):
        name = name.strip()[:40]
        if not name or not version or loader not in ("Vanilla", "Fabric", "NeoForge", "Forge", "Quilt"):
            return
        inst = {"id": "own-" + uuid.uuid4().hex[:8], "name": name, "version": version, "loader": loader}
        self._settings["instances"].append(inst)
        self._settings["last"] = inst["id"]
        self._save()
        (DATA_DIR / "instances" / inst["id"] / "mods").mkdir(parents=True, exist_ok=True)
        self._ui("select", inst["id"])
        self._run(self._send_instances)

    def remove_instance(self, instance_id):
        # Nur aus der Liste entfernen, Welten und Mods bleiben auf der Festplatte
        self._settings["instances"] = [i for i in self._settings["instances"] if i["id"] != instance_id]
        self._save()
        self._run(self._send_instances)

    def open_mods(self, instance_id):
        folder = Path(self._find(instance_id)["folder"]) / "mods"
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        else:
            webbrowser.open(folder.as_uri())

    def set_background(self, instance_id, data_url):
        image = self._background(instance_id)
        if data_url and data_url.startswith("data:image/"):
            image.parent.mkdir(parents=True, exist_ok=True)
            image.write_text(data_url)
        else:
            image.unlink(missing_ok=True)
        self._run(self._send_instances)

    def choose_java(self):
        files = self._window.create_file_dialog(webview.OPEN_DIALOG)
        if files:
            self.set_setting("java", files[0])
        return self._settings["java"]

    # Server
    def _watch_servers(self):
        while True:
            self._send_servers()
            time.sleep(60)

    def _send_servers(self):
        folders = [MC_DIR] + [str(DATA_DIR / "instances" / i["id"]) for i in self._settings["instances"]]
        servers = {address: (name, address) for f in folders for name, address in load_servers(f)}
        with ThreadPoolExecutor(8) as pool:
            self._ui("servers", list(pool.map(ping, servers.values())))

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
        skin = next((s for s in account.get("skins", []) if s.get("state") == "ACTIVE"), None)
        if skin:
            url = skin["url"].replace("http://", "https://")
            with urllib.request.urlopen(url, timeout=10) as response:
                png = base64.b64encode(response.read()).decode()
            self._ui("skin", "data:image/png;base64," + png, skin.get("variant") == "SLIM")

    # Spielstart
    def play(self, instance_id, server=None):
        if self._busy:
            return
        if not self._account:
            self._ui("needLogin")
            return
        self._busy = True
        self._ui("busy", True)
        self._run(self._start_game, instance_id, server, game=True)

    def _start_game(self, instance_id, server):
        inst = self._find(instance_id)
        total = [1]

        def progress(value):
            self._ui("progress", min(100, int(value * 100 / total[0])))

        callback = {
            "setStatus": lambda text: self._ui("status", text),
            "setMax": lambda value: total.__setitem__(0, max(1, value)),
            "setProgress": progress,
        }
        version = inst["version"]
        mll.install.install_minecraft_version(version, MC_DIR, callback=callback)
        java = self._settings["java"]
        if inst["own"] and inst["loader"] != "Vanilla":
            loader = mll.mod_loader.get_mod_loader(inst["loader"].lower())
            runtime = mll.runtime.get_version_runtime_information(version, MC_DIR)
            runtime_java = runtime and mll.runtime.get_executable_path(runtime["name"], MC_DIR)
            version = loader.install(version, MC_DIR, callback=callback, java=java or runtime_java)

        folder = Path(inst["folder"])
        folder.mkdir(parents=True, exist_ok=True)
        width, height = self._settings["resolution"].split("x")
        options = {
            "username": self._account["name"],
            "uuid": self._account["id"],
            "token": self._account["access_token"],
            "jvmArguments": [f"-Xmx{int(self._settings['ram'])}G", "-Xms1G"],
            "gameDirectory": str(folder),
            "customResolution": True,
            "resolutionWidth": width,
            "resolutionHeight": height,
        }
        if java:
            options["executablePath"] = java
        if server:
            if version_tuple(inst["version"]) >= (1, 20):
                options["quickPlayMultiplayer"] = server
            else:
                host, _, port = server.partition(":")
                options["server"], options["port"] = host, port or "25565"
        command = mll.command.get_minecraft_command(version, MC_DIR, options)

        self._ui("progress", 100)
        self._ui("status", "running")
        started = time.time()
        log = folder / "cute_launcher_game.log"
        with open(log, "w", encoding="utf-8", errors="replace") as output:
            code = subprocess.run(command, cwd=folder, stdout=output, stderr=subprocess.STDOUT,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
        played = self._settings["playtime"]
        played[instance_id] = played.get(instance_id, 0) + int(time.time() - started)
        self._save()
        self._busy = False
        self._ui("busy", False)
        self._send_instances()
        if code != 0:
            self._ui("error", f"Minecraft exited with code {code}. Log: {log}")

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
        self._ui("busy", True)
        self._ui("status", "update")
        self._run(self._install_update, self._update_url, game=True)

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
