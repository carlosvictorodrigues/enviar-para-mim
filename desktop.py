import asyncio
import ctypes
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

import pystray
import win32api
import win32clipboard as cb
import win32con as wc
import win32crypt
import win32event
import win32gui
import win32job
from PIL import Image, ImageDraw, ImageGrab

from bridge import Bridge, Computer
from core import LOCAL, PORT, Service
from selection import selected_text
from winclip import copy_files, idle_ms, open_clip, read_clip

TITLE = "Enviar para mim"
HOME = Path(os.environ["LOCALAPPDATA"]) / "EnviarParaMim"
TS = Path(os.environ["PROGRAMFILES"]) / "Tailscale" / "tailscale.exe"


def keys():
    path = HOME / "acesso.bin"
    if path.exists():
        return json.loads(
            win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)[1]
        )
    data = {k: secrets.token_urlsafe(32) for k in ("local", "mobile", "push", "pull")}
    path.write_bytes(
        win32crypt.CryptProtectData(json.dumps(data).encode(), None, None, None, None, 1)
    )
    return data


def drive():
    setting = HOME / "drive.txt"
    if setting.is_file():
        d = Path(setting.read_text(encoding="utf-8-sig").strip())
        if d.is_absolute():
            return d / "Enviar para mim"
    return None


def badge():
    im = Image.new("RGBA", (128, 128))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1, 1, 126, 126), 29, fill="#1554c5")
    d.polygon([(18, 55), (110, 19), (79, 109), (57, 72), (91, 39), (49, 65)], fill="white")
    return im


def copy(value, path):
    if path:
        return copy_files([path])
    open_clip()
    try:
        cb.EmptyClipboard()
        cb.SetClipboardText(value, wc.CF_UNICODETEXT)
    finally:
        cb.CloseClipboard()


def send_files(s, files):
    count = 0
    for path in files:
        try:
            p = Path(path)
            if not p.is_file():
                continue
            with tempfile.NamedTemporaryFile(dir=HOME, delete=False, suffix=".part") as tmp:
                part = Path(tmp.name)
            try:
                shutil.copyfile(p, part)
                s.store.add(s.device, file=part, name=p.name)
                count += 1
            finally:
                part.unlink(missing_ok=True)
        except OSError:
            continue
    s.notify(f"{count} de {len(files)} arquivo(s) no histórico.")


def send_clip(s):
    try:
        open_clip()
        try:
            files = (
                cb.GetClipboardData(wc.CF_HDROP)
                if cb.IsClipboardFormatAvailable(wc.CF_HDROP)
                else None
            )
            value = (
                cb.GetClipboardData(wc.CF_UNICODETEXT)
                if cb.IsClipboardFormatAvailable(wc.CF_UNICODETEXT)
                else None
            )
        finally:
            cb.CloseClipboard()
        if files:
            send_files(s, files)
        elif value:
            s.store.add(s.device, text=value)
            s.notify("Texto disponível no iPhone pelo painel ou pelo atalho de receber.")
        else:
            im = ImageGrab.grabclipboard()
            if not isinstance(im, Image.Image):
                s.notify("Copie um texto, uma imagem ou arquivos antes de enviar.")
                return
            p = HOME / (secrets.token_hex(10) + ".part")
            try:
                im.save(p, "PNG")
                s.store.add(s.device, file=p, name=time.strftime("Captura %Y%m%d %H%M%S.png"))
                s.notify("Imagem no histórico.")
            finally:
                p.unlink(missing_ok=True)
    except Exception:
        s.notify("Não consegui enviar. Confira o tamanho ou tente de novo.")


def panel(auth, setup=False):
    webbrowser.open("http://" + LOCAL + "/#k=" + auth["local"] + ("&setup=1" if setup else ""))


def launch(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()


def send_selection(s, window):
    try:
        value = selected_text(window)
        if not value or not value.strip():
            s.notify("Selecione um texto e tente novamente.")
            return
        s.store.add(s.device, text=value)
        s.notify("Texto copiado e enviado.")
    except Exception:
        s.notify("Não consegui enviar a seleção. Tente novamente.")


def hotkeys(s):
    try:
        win32gui.RegisterHotKey(None, 1, wc.MOD_ALT | wc.MOD_CONTROL | 0x4000, ord("C"))
    except Exception:
        s.notify("Ctrl + Alt + C indisponível. Use o menu do ícone.")
    while True:
        ok, msg = win32gui.GetMessage(None, 0, 0)
        if ok <= 0:
            return
        if msg[1] == wc.WM_HOTKEY and msg[2] == 1:
            send_selection(s, win32gui.GetForegroundWindow())


def net_status():
    data = json.loads(
        subprocess.check_output(
            [TS, "status", "--json"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=7,
            stderr=subprocess.DEVNULL,
        )
    )
    me = data["Self"]
    if data["BackendState"] != "Running" or not me.get("DNSName"):
        raise ValueError()
    ios = {
        addr: p["ID"]
        for p in (data.get("Peer") or {}).values()
        if p.get("UserID") == me["UserID"] and p.get("OS") == "iOS"
        for addr in p["TailscaleIPs"]
    }
    pcs = {}
    for p in (data.get("Peer") or {}).values():
        if (
            p.get("UserID") != me["UserID"]
            or p.get("OS", "").lower() != "windows"
            or not p.get("DNSName")
            or not p.get("ID")
        ):
            continue
        ips = tuple(p["TailscaleIPs"])
        ip = next((ip for ip in ips if ":" not in ip), None)
        if ip:
            name = p["DNSName"].rstrip(".").lower()
            pcs[p["ID"]] = Computer(
                name.split(".")[0], f"{name}:{PORT}", f"{ip}:{PORT}", ips, bool(p.get("Online"))
            )
    return me["DNSName"].rstrip(".").lower() + ":" + str(PORT), ios, pcs


def network(s, stop):
    job = win32job.CreateJobObject(None, "")
    info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
    child = None
    try:
        while not stop.is_set():
            try:
                host, phones, pcs = net_status()
                if child is None or child.poll() is not None:
                    child = subprocess.Popen(
                        [TS, "serve", "--http=" + str(PORT), "http://" + LOCAL],
                        creationflags=subprocess.CREATE_NO_WINDOW,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    win32job.AssignProcessToJobObject(job, int(child._handle))
                    stop.wait(0.6)
                if s.bridge:
                    s.bridge.peers = pcs
                s.phones = phones
                s.remote = host if child.poll() is None else ""
            except Exception:
                s.remote = ""
                s.phones = {}
            stop.wait(10 if s.remote else 4)
    finally:
        if child and child.poll() is None:
            child.terminate()
            child.wait(3)
        job.Close()


def main():
    HOME.mkdir(exist_ok=True)
    mutex = win32event.CreateMutex(None, False, "Local\\EnviarParaMim-41854")
    running = win32api.GetLastError() == 183
    args = sys.argv[1:]
    auth = keys()
    send = args[:1] == ["--files"]
    if running:
        if send:
            from urllib.parse import quote
            from urllib.request import ProxyHandler, Request, build_opener

            http = build_opener(ProxyHandler({}))
            failed = 0
            for path in args[1:]:
                try:
                    p = Path(path)
                    with p.open("rb") as f:
                        req = Request(
                            "http://" + LOCAL + "/file",
                            data=f,
                            headers={
                                "Authorization": "Bearer " + auth["local"],
                                "X-Name": quote(p.name),
                                "Content-Length": str(p.stat().st_size),
                                "Content-Type": "application/octet-stream",
                            },
                        )
                        with http.open(req, timeout=300) as res:
                            res.read()
                except Exception:
                    failed += 1
            if failed:
                ctypes.windll.user32.MessageBoxW(
                    None,
                    f"{failed} item(ns) não enviado(s). Selecione arquivos individuais.",
                    TITLE,
                    48,
                )
        elif "--background" not in args:
            panel(auth, "--setup" in args)
        return
    stop = threading.Event()
    loop = asyncio.new_event_loop()

    def notify(msg):
        try:
            icon.notify(msg, TITLE)
        except Exception:
            pass

    s = Service(HOME, drive(), auth, copy, notify, read_clip, copy_files)
    s.bridge = Bridge(
        HOME,
        idle_ms,
        lambda data: win32crypt.CryptProtectData(data, None, None, None, None, 1),
        lambda data: win32crypt.CryptUnprotectData(data, None, None, None, 1)[1],
    )
    loop.run_until_complete(s.start())
    launch(loop.run_forever)
    launch(s.store.worker)
    net = threading.Thread(target=network, args=(s, stop), daemon=True)
    net.start()

    def setup(icon):
        icon.visible = True
        launch(hotkeys, s)
        if send:
            launch(send_files, s, args[1:])
        elif "--background" not in args:
            for _ in range(25):
                if s.remote:
                    break
                time.sleep(0.1)
            panel(auth, "--setup" in args)

    def toggle_read(icon, item):
        if s.paused.exists():
            s.paused.unlink()
        else:
            s.paused.touch()
        icon.update_menu()

    item = pystray.MenuItem
    icon = pystray.Icon(
        "EnviarParaMim",
        badge(),
        TITLE,
        menu=pystray.Menu(
            item("Abrir histórico", lambda: panel(auth), default=True),
            item("Enviar o que já copiei", lambda: launch(send_clip, s)),
            item("Permitir toque triplo", toggle_read, checked=lambda _: not s.paused.exists()),
            item("Configurar iPhone", lambda: panel(auth, True)),
            item("Sair", lambda: icon.stop()),
        ),
    )
    try:
        icon.run(setup)
    finally:
        stop.set()
        asyncio.run_coroutine_threadsafe(s.runner.cleanup(), loop).result(5)
        loop.call_soon_threadsafe(loop.stop)
        net.join(4)
        mutex.Close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(
            None,
            "Falha ao iniciar ou encerrar ("
            + type(e).__name__
            + "). Verifique o Tailscale e se a porta local 41854 está livre.",
            TITLE,
            48,
        )
