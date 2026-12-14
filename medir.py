"""Teste no próprio PC, com estação do Windows e histórico descartáveis."""

import asyncio
import ctypes as c
import json
import os
import secrets
import statistics
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import aiohttp


def isolate():
    u = c.windll.user32
    u.CreateWindowStationW.restype = c.c_void_p
    u.GetProcessWindowStation.restype = c.c_void_p
    h = u.CreateWindowStationW(None, 0, 0x37F, None)
    if (
        not h
        or u.GetProcessWindowStation() == h
        or not u.SetProcessWindowStation(c.c_void_p(h))
    ):
        raise RuntimeError("Estação indisponível")
    u.CreateDesktopW.restype = c.c_void_p
    d = u.CreateDesktopW("Teste", None, None, 0, 0x1FF, None)
    if not d or not u.SetThreadDesktop(c.c_void_p(d)) or u.GetProcessWindowStation() != h:
        raise RuntimeError("Área de transferência não isolada")


async def bench(home):
    import core
    import desktop as ds

    data = json.loads(subprocess.check_output([ds.TS, "status", "--json"]))
    ids = set(data["Self"]["TailscaleIPs"])
    keys = {k: secrets.token_urlsafe(32) for k in ("local", "mobile", "push", "pull")}
    s = core.Service(home, None, keys, ds.copy, lambda msg: None)
    await s.start()
    stop = threading.Event()
    th = threading.Thread(target=ds.network, args=(s, stop), daemon=True)
    th.start()
    try:
        for _ in range(50):
            if s.remote:
                break
            await asyncio.sleep(0.1)
        if not s.remote:
            raise RuntimeError("Tailscale indisponível")
        url = "http://" + s.remote
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=14)) as http:
            headers = {"Authorization": "Bearer " + keys["mobile"]}
            async with http.get(url + "/api", headers=headers) as r:
                print("Windows sem autorização de aparelho", r.status)
                assert r.status == 403
            s.phones = {ip: "loopback" for ip in ids}
            async with http.get(url + "/api") as r:
                assert r.status == 401
            ms = []
            for i in range(25):
                value = f"Teste de envio {i} çã😀\n" + ("amostra " * 60)
                start = time.perf_counter()
                async with http.post(url + "/s/" + keys["push"], json={"texto": value}) as r:
                    assert r.status == 200, r.status
                    await r.read()
                elapsed = (time.perf_counter() - start) * 1000
                ds.open_clip()
                try:
                    assert ds.cb.GetClipboardData(ds.wc.CF_UNICODETEXT) == value
                finally:
                    ds.cb.CloseClipboard()
                ms.append(elapsed)
            print(
                "25 textos confirmados e relidos. Mediana %.1f ms, máximo %.1f ms"
                % (statistics.median(ms), max(ms))
            )
            blob = os.urandom(10 * 1024 * 1024)
            start = time.perf_counter()
            async with http.post(
                url + "/file", data=blob, headers={**headers, "X-Name": "foto%20original.png"}
            ) as r:
                assert r.status == 200, r.status
                await r.read()
            elapsed = time.perf_counter() - start
            key = s.store.all()[0]["id"]
            async with http.get(url + "/file/" + key, headers=headers) as r:
                assert await r.read() == blob
            print(f"10 MiB confirmados em {elapsed:.3f} s. Download idêntico byte a byte.")
            local = "http://" + core.LOCAL
            with_headers = {"Authorization": "Bearer " + keys["local"]}
            async with http.post(local + "/copy/" + key, headers=with_headers) as r:
                assert r.status == 200, r.status
            ds.open_clip()
            try:
                files = ds.cb.GetClipboardData(ds.wc.CF_HDROP)
                assert Path(files[0]).read_bytes() == blob
            finally:
                ds.cb.CloseClipboard()
            async with http.post(
                local + "/text", headers=with_headers, data="texto do PC"
            ) as r:
                assert r.status == 200
            async with http.get(url + "/r/" + keys["pull"]) as r:
                assert await r.text() == "texto do PC"
            print("Cópia de arquivo e retorno do PC confirmados.")
    finally:
        stop.set()
        th.join(4)
        await s.runner.cleanup()


if __name__ == "__main__":
    isolate()
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(bench(Path(tmp)))
