import json
import os
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

import minecraft_launcher_lib as mll

# Eigene Azure-App eintragen (siehe Anleitung)
CLIENT_ID = "b1da8dd9-fad2-49d3-8f05-6ec3793af8fd"
REDIRECT_URL = "http://localhost"

# Bei jedem neuen Release hochzählen
VERSION = "1.0"
REPO = "SnowyYukii/Cutelauncher"

MC_DIR = mll.utils.get_minecraft_directory()
# Enthält den Login-Token: diese Datei niemals weitergeben!
TOKEN_FILE = Path.home() / ".mein_launcher.json"


class Launcher:
    def __init__(self, root):
        self.root = root
        self.account = None
        root.title("Cute Launcher")
        self.style_window()
        root.resizable(False, False)

        frame = ttk.Frame(root, padding=30)
        frame.grid()
        ttk.Label(frame, text="♥ Cute Launcher ♥", style="Title.TLabel").grid(
            row=0, column=0, pady=(0, 15))

        self.login_btn = ttk.Button(frame, text="Mit Microsoft anmelden", command=self.login)
        self.login_btn.grid(row=1, column=0, sticky="ew", pady=5)

        tabs = ttk.Notebook(frame)
        tabs.grid(row=2, column=0, sticky="nsew", pady=10)
        home = ttk.Frame(tabs, padding=10)
        new = ttk.Frame(tabs, padding=10)
        tabs.add(home, text="Startseite")
        tabs.add(new, text="Neue Version")

        # Startseite: installierte Versionen
        ttk.Label(home, text="Installierte Versionen").grid(row=0, column=0, sticky="w")
        self.installed = tk.Listbox(home, height=8, width=36, exportselection=False,
                                    font=("Segoe UI", 11), bg="white", fg="#6b2d47",
                                    selectbackground="#ff7aa8", borderwidth=0)
        self.installed.grid(row=1, column=0, pady=5)
        self.installed.bind("<Double-Button-1>", lambda e: self.play_installed())
        self.play_btn = ttk.Button(home, text="Spielen", command=self.play_installed, state="disabled")
        self.play_btn.grid(row=2, column=0, sticky="ew", pady=5)

        # Neue Version installieren
        ttk.Label(new, text="Version").grid(row=0, column=0, sticky="w")
        self.version = ttk.Combobox(new, state="readonly", width=20)
        self.version.grid(row=0, column=1, pady=5)
        self.new_btn = ttk.Button(new, text="Installieren & spielen", command=self.play_new, state="disabled")
        self.new_btn.grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)

        settings = ttk.Frame(frame)
        settings.grid(row=3, column=0)
        ttk.Label(settings, text="RAM (GB)").grid(row=0, column=0, padx=5)
        self.ram = tk.IntVar(value=4)
        ttk.Spinbox(settings, from_=2, to=16, textvariable=self.ram, width=5).grid(row=0, column=1)

        self.status = ttk.Label(frame, text="Lade Versionen...", width=40)
        self.status.grid(row=4, column=0, pady=(10, 0))

        self.show_installed()
        self.run_async(self.load_versions)
        # Updates nur in der .exe
        if getattr(sys, "frozen", False):
            threading.Thread(target=self.check_update, daemon=True).start()
        if TOKEN_FILE.exists():
            self.run_async(self.refresh_login)

    # Aussehen
    def style_window(self):
        pink, dark, text = "#ffe4ef", "#ff7aa8", "#6b2d47"
        self.root.configure(bg=pink)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background=pink, foreground=text, font=("Segoe UI", 11))
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("TButton", background=dark, foreground="white",
                        borderwidth=0, padding=10)
        style.map("TButton", background=[("disabled", "#f3bfd1"), ("active", "#ff5c93")])
        style.configure("TCombobox", fieldbackground="white", padding=4)
        style.configure("TSpinbox", fieldbackground="white", padding=4)

    # Hilfsfunktionen
    def run_async(self, func, *args):
        def wrapper():
            try:
                func(*args)
            except Exception as e:
                msg = f"{type(e).__name__}: {e}"
                self.root.after(0, lambda: self.fail(msg))
        threading.Thread(target=wrapper, daemon=True).start()

    def set_status(self, text):
        self.root.after(0, lambda: self.status.config(text=text[:60]))

    def fail(self, msg):
        self.status.config(text="Fehler")
        if self.account:
            self.set_buttons("normal")
        messagebox.showerror("Fehler", msg)

    # Selbst-Update über GitHub Releases
    def check_update(self):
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
        self.root.after(0, lambda: self.ask_update(latest, url))

    def ask_update(self, latest, url):
        if messagebox.askyesno("Update", f"Version {latest} ist da. Jetzt aktualisieren?"):
            self.set_status("Lade Update...")
            self.set_buttons("disabled")
            self.run_async(self.install_update, url)

    def install_update(self, url):
        exe = Path(sys.executable)
        new = exe.with_suffix(".new")
        urllib.request.urlretrieve(url, new)
        exe.rename(exe.with_suffix(".old"))
        new.rename(exe)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen([str(exe)], env=env)
        self.root.after(0, self.root.destroy)

    # Versionen
    def load_versions(self):
        versions = [v["id"] for v in mll.utils.get_version_list() if v["type"] == "release"]

        def update():
            self.version["values"] = versions
            self.version.current(0)
            self.status.config(text="Bereit")
        self.root.after(0, update)

    # Anmeldung
    def login(self):
        url, state, verifier = mll.microsoft_account.get_secure_login_data(CLIENT_ID, REDIRECT_URL)
        webbrowser.open(url)
        answer = simpledialog.askstring(
            "Anmeldung",
            "Melde dich im Browser an und füge danach die komplette\n"
            "Adresse aus der Adresszeile hier ein:",
        )
        if not answer:
            return

        def finish():
            code = mll.microsoft_account.parse_auth_code_url(answer, state)
            self.logged_in(mll.microsoft_account.complete_login(
                CLIENT_ID, None, REDIRECT_URL, code, verifier))
        self.run_async(finish)

    def refresh_login(self):
        token = json.loads(TOKEN_FILE.read_text())["refresh_token"]
        self.logged_in(mll.microsoft_account.complete_refresh(
            CLIENT_ID, None, REDIRECT_URL, token))

    def logged_in(self, account):
        self.account = account
        TOKEN_FILE.write_text(json.dumps({"refresh_token": account["refresh_token"]}))

        def update():
            self.login_btn.config(text=f"Angemeldet als {account['name']}")
            self.set_buttons("normal")
        self.root.after(0, update)

    # Installierte Versionen
    def show_installed(self):
        self.installed.delete(0, "end")
        for v in mll.utils.get_installed_versions(MC_DIR):
            self.installed.insert("end", v["id"])
        if self.installed.size():
            self.installed.selection_set(0)

    def set_buttons(self, state):
        self.play_btn.config(state=state)
        self.new_btn.config(state=state)

    # Spielstart
    def play_installed(self):
        selection = self.installed.curselection()
        if selection:
            self.play(self.installed.get(selection[0]))

    def play_new(self):
        self.play(self.version.get())

    def play(self, version):
        # Doppelklick ignorieren, solange Spielen gesperrt ist
        if not version or str(self.play_btn["state"]) == "disabled":
            return
        ram = self.ram.get()
        self.set_buttons("disabled")
        self.run_async(self.start_game, version, ram)

    def start_game(self, version, ram):
        mll.install.install_minecraft_version(
            version, MC_DIR, callback={"setStatus": self.set_status})
        self.root.after(0, self.show_installed)
        options = {
            "username": self.account["name"],
            "uuid": self.account["id"],
            "token": self.account["access_token"],
            "jvmArguments": [f"-Xmx{ram}G", "-Xms1G"],
        }
        command = mll.command.get_minecraft_command(version, MC_DIR, options)
        self.set_status("Minecraft läuft")
        subprocess.run(command, cwd=MC_DIR)
        self.set_status("Bereit")
        self.root.after(0, lambda: self.set_buttons("normal"))


if __name__ == "__main__":
    window = tk.Tk()
    Launcher(window)
    window.mainloop()
