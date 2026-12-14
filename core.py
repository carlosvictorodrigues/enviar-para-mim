import asyncio
import base64
import hmac
import io
import secrets
import shutil
import socket
import urllib.parse
from pathlib import Path

import qrcode
from aiohttp import web

from store import LIMIT, Store

LOCAL = "127.0.0.1:41854"
PORT = 41853
ASSETS = Path(__file__).resolve().parent
OK = {"ok": True}


def qr(s):
    stream = io.BytesIO()
    qrcode.make(s, box_size=8, border=4).save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()


def eq(a, b):
    return hmac.compare_digest(a.encode(), b.encode())


class Service:
    def __init__(self, home, drive, keys, copy, notify):
        self.home = home
        self.store = Store(home / "pendentes", drive)
        self.keys = keys
        self.copy = copy
        self.notify = notify
        self.device = socket.gethostname()
        self.remote = ""
        self.phones = set()
        self.active = 0

        self.app = web.Application(middlewares=[self.guard], client_max_size=LIMIT * 6 + 4096)
        self.app.add_routes(
            [
                web.get("/", self.index),
                web.get("/api", self.api),
                web.get("/setup", self.setup),
                web.post("/text", self.text),
                web.post("/s/{key}", self.shortcut),
                web.get("/r/{key}", self.receive),
                web.post("/file", self.upload),
                web.get("/file/{id}", self.download),
                web.post("/copy/{id}", self.copy_item),
                web.delete("/item/{id}", self.delete),
            ]
        )

    @web.middleware
    async def guard(self, req, handler):
        def error(status, msg):
            return web.json_response(
                {"error": msg}, status=status, headers={"Cache-Control": "no-store"}
            )

        host = req.headers.get("Host", "").lower()
        peer = req.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
        local = host == LOCAL and "X-Forwarded-For" not in req.headers
        if not local and not (self.remote and host == self.remote and peer in self.phones):
            return error(403, "Aparelho não autorizado.")
        req["local"] = local
        if req.headers.get("Origin") not in (None, "http://" + host):
            return error(403, "Origem não permitida.")
        if req.path.startswith(("/s/", "/r/")):
            if local or not eq(
                req.match_info.get("key", ""),
                self.keys["push" if req.path.startswith("/s/") else "pull"],
            ):
                return error(403, "Atalho inválido.")
        elif req.path != "/" and not eq(
            req.headers.get("Authorization", ""),
            "Bearer " + self.keys["local" if local else "mobile"],
        ):
            return error(401, "Abra o painel pelo ícone no Windows ou escaneie o QR de novo.")
        if not local and (req.path == "/setup" or req.path.startswith("/copy/")):
            return error(403, "Abra no computador.")
        try:
            resp = await handler(req)
        except KeyError:
            return error(404, "Item não disponível.")
        except (ValueError, UnicodeError):
            return error(400, "Confira o conteúdo. O texto deve ter até 1 MB.")
        except web.HTTPException as e:
            return error(e.status, "Pedido recusado.")
        except Exception:
            return error(503, "Não foi possível concluir. Confira o espaço e tente de novo.")
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        return resp

    async def index(self, req):
        return web.Response(
            text=(ASSETS / "index.html").read_text(encoding="utf8"),
            content_type="text/html",
        )

    async def api(self, req):
        revision = f"{self.store.version}-{int(self.store.online)}-{int(bool(self.remote and self.phones))}-{int(req['local'])}"
        if req.query.get("rev") == revision:
            return web.Response(status=204)
        return web.json_response(
            {
                "revision": revision,
                "local": req["local"],
                "device": self.device,
                "drive": self.store.online,
                "remote": bool(self.remote and self.phones),
                "items": self.store.all(),
            }
        )

    async def setup(self, req):
        if not self.remote or not self.phones:
            return web.Response(
                text="<p>Abra o Tailscale nos dois aparelhos com a mesma conta e reabra a configuração. Aguardando o iPhone.</p>",
                content_type="text/html",
            )
        html = (ASSETS / "setup.html").read_text(encoding="utf8")
        url = "http://" + self.remote
        for name, value in [
            ("panel", url + "/#k=" + self.keys["mobile"]),
            ("push", url + "/s/" + self.keys["push"]),
            ("pull", url + "/r/" + self.keys["pull"]),
        ]:
            html = html.replace("@" + name + "@", qr(value))
        return web.Response(text=html, content_type="text/html")

    async def send_text(self, local, value):
        if not isinstance(value, str):
            raise ValueError()
        self.store.add(self.device if local else "iPhone", text=value)
        if not local:
            try:
                self.copy(value, None)
            except Exception:
                self.notify("Texto no histórico. Área de transferência ocupada.")
                return web.json_response(
                    {"error": "Salvo no histórico, mas o Windows não conseguiu copiar."},
                    status=409,
                )
            self.notify("Texto do iPhone pronto para colar com Ctrl + V.")
        return web.json_response(OK)

    async def text(self, req):
        return await self.send_text(req["local"], await req.text())

    async def shortcut(self, req):
        if req.content_type == "application/json":
            j = await req.json()
            value = j.get("texto") if isinstance(j, dict) else None
        elif req.content_type in (
            "multipart/form-data",
            "application/x-www-form-urlencoded",
        ):
            value = (await req.post()).get("texto")
        else:
            value = await req.text()
        return await self.send_text(False, value)

    async def receive(self, req):
        for r in self.store.all():
            if r["kind"] == "text" and r["source"] == self.device:
                return web.Response(text=r["text"])
        return web.Response(status=404, text="Nenhum texto enviado por este computador.")

    async def file_in(self, local, path, name):
        key = await asyncio.to_thread(
            self.store.add, self.device if local else "iPhone", file=path, name=name
        )
        if not local:
            self.notify("Arquivo do iPhone recebido. Abra o histórico para acessar.")
        return key

    async def upload(self, req):
        if self.active >= 3:
            raise web.HTTPTooManyRequests()
        self.active += 1
        tmp = self.home / (secrets.token_hex(12) + ".part")
        try:
            name = urllib.parse.unquote(req.headers.get("X-Name", "arquivo"))
            if (req.content_length or 0) + 512 * 1024**2 > shutil.disk_usage(self.home).free:
                raise web.HTTPInsufficientStorage()
            count = 0
            with tmp.open("xb") as f:
                async for b in req.content.iter_chunked(512 * 1024):
                    if count >= 16 * 1024**2:
                        if shutil.disk_usage(self.home).free < 512 * 1024**2:
                            raise web.HTTPInsufficientStorage()
                        count = 0
                    count += len(b)
                    await asyncio.to_thread(f.write, b)
            await self.file_in(req["local"], tmp, name)
            return web.json_response(OK)
        finally:
            self.active -= 1
            tmp.unlink(missing_ok=True)

    async def download(self, req):
        r, path = await asyncio.to_thread(self.store.get, req.match_info["id"])
        if path is None:
            raise KeyError()
        return web.FileResponse(
            path,
            headers={
                "Content-Type": "application/octet-stream",
                "Content-Disposition": "attachment; filename*=UTF-8''"
                + urllib.parse.quote(r["name"]),
            },
        )

    async def copy_item(self, req):
        r, p = await asyncio.to_thread(self.store.get, req.match_info["id"])
        if p:
            target = self.home / "copias" / r["id"] / p.name
            target.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(shutil.copyfile, p, target)
            p = target
        self.copy(r.get("text"), p)
        return web.json_response(OK)

    async def delete(self, req):
        key = req.match_info["id"]
        await asyncio.to_thread(self.store.delete, key)
        d = self.home / "copias" / key
        if d.is_dir():
            for p in d.iterdir():
                if p.is_file():
                    p.unlink()
        return web.json_response(OK)

    async def start(self):
        self.runner = web.AppRunner(self.app, access_log=None, shutdown_timeout=2)
        await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", 41854).start()
