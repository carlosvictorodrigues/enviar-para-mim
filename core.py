import asyncio
import base64
import hmac
import io
import json
import re
import secrets
import shutil
import socket
import tempfile
import time
import urllib.parse
from pathlib import Path

import qrcode
from aiohttp import web

import transfer
from store import LIMIT, Store

LOCAL = "127.0.0.1:41854"
PORT = 41853
ASSETS = Path(__file__).resolve().parent
OK = {"ok": True}
IS_LOCAL = web.RequestKey("local", bool)


def qr(s):
    stream = io.BytesIO()
    qrcode.make(s, box_size=8, border=4).save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()


def eq(a, b):
    return hmac.compare_digest(a.encode(), b.encode())


class Service:
    def __init__(self, home, drive, keys, copy, notify, read_clip=None, copy_files=None):
        self.home = home
        self.store = Store(home / "pendentes", drive)
        self.keys = keys
        self.copy = copy
        self.notify = notify
        self.device = socket.gethostname()
        self.remote = ""
        self.phones = {}
        self.read_clip = read_clip
        self.copy_files = copy_files
        self.paused = home / "pausado"
        self.reading = asyncio.Lock()
        self.active = 0
        self.bridge = None
        self.ticket = ""
        self.deadline = 0
        self.activations = {}

        self.app = web.Application(middlewares=[self.guard], client_max_size=LIMIT * 6 + 4096)
        self.app.add_routes(
            [
                web.get("/", self.index),
                web.get("/api", self.api),
                web.get("/setup", self.setup),
                web.post("/links", self.links),
                web.get("/install/{name}", self.install),
                web.get("/activate/{key}", self.activate, allow_head=False),
                web.get("/options", self.options),
                web.post("/options", self.options),
                web.post("/bridge/{op}", self.bridge_request),
                web.post("/text", self.text),
                web.post("/s/{key}", self.shortcut),
                web.get("/r/{key}", self.receive),
                web.get("/c/{key}", self.current, allow_head=False),
                web.post("/file", self.upload),
                web.get("/file/{id}", self.download),
                web.post("/copy/{id}", self.copy_item),
                web.delete("/item/{id}", self.delete),
            ]
        )

    def live_key(self, node):
        # A chave antiga do histórico nunca dá acesso à área de transferência.
        digest = hmac.digest(
            self.keys["local"].encode(), ("clipboard-v1:" + node).encode(), "sha256"
        )
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")

    @web.middleware
    async def guard(self, req, handler):
        def error(status, msg):
            return web.json_response(
                {"error": msg}, status=status, headers={"Cache-Control": "no-store"}
            )

        host = req.headers.get("Host", "").lower()
        peer = req.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
        local = host == LOCAL and "X-Forwarded-For" not in req.headers
        bridge = req.path.startswith("/bridge/")
        if bridge and (
            local
            or not self.bridge
            or not self.bridge.authorized_host(peer)
            or req.headers.get("Origin")
        ):
            return error(403, "Computador não autorizado.")
        if not local and not (
            self.remote and host == self.remote and (bridge or peer in self.phones)
        ):
            return error(403, "Aparelho não autorizado.")
        req[IS_LOCAL] = local
        if req.headers.get("Origin") not in (None, "http://" + host):
            return error(403, "Origem não permitida.")
        node = self.phones.get(peer) if not local else None
        key = req.match_info.get("key", "")
        direct = False
        if node and self.bridge and req.path.startswith(("/s/", "/c/")):
            action = "read" if req.path.startswith("/c/") else "send"
            fallback = self.bridge.phone_key(self.keys["local"], node, action)
            direct = bool(fallback and eq(key, fallback))
            if direct and self.bridge.idle() is None:
                return error(403, "Desbloqueie o computador de destino.")
        if req.path.startswith("/activate/"):
            if (
                not node
                or req.method != "GET"
                or req.headers.get("Origin")
                or req.headers.get("Sec-Fetch-Mode") == "navigate"
                or any(
                    "prefetch" in req.headers.get(h, "").lower()
                    for h in ("Purpose", "Sec-Purpose")
                )
            ):
                return error(403, "Use o botão de configuração no iPhone.")
        elif req.path.startswith("/c/"):
            if (
                not node
                or self.read_clip is None
                or self.paused.exists()
                or not (direct or eq(key, self.live_key(node)))
                or req.headers.get("Sec-Fetch-Mode") == "navigate"
                or "prefetch" in req.headers.get("Purpose", "").lower()
            ):
                return error(403, "Recebimento indisponível.")
        elif req.path.startswith(("/s/", "/r/")):
            expected = self.keys["push" if req.path.startswith("/s/") else "pull"]
            if local or not (direct or eq(key, expected)):
                return error(403, "Atalho inválido.")
        elif (
            not bridge
            and req.path != "/"
            and not req.path.startswith("/install/")
            and not eq(
                req.headers.get("Authorization", ""),
                "Bearer " + self.keys["local" if local else "mobile"],
            )
        ):
            return error(401, "Abra o painel pelo ícone no Windows ou escaneie o QR de novo.")
        if not local and (req.path in ("/setup", "/options") or req.path.startswith("/copy/")):
            return error(403, "Abra no computador.")
        try:
            resp = None
            if (
                self.bridge
                and not direct
                and not local
                and (
                    (req.method == "GET" and req.path.startswith("/c/"))
                    or (req.method == "POST" and req.path.startswith("/s/"))
                )
            ):
                resp = await self.bridge.forward(req, self.phones[peer], req.method == "GET")
            if resp is None:
                resp = await handler(req)
        except PermissionError:
            return error(403, "Conteúdo protegido ou sessão bloqueada.")
        except KeyError:
            return error(404, "Item não disponível.")
        except (ValueError, UnicodeError):
            return error(400, "Confira o conteúdo. O texto deve ter até 1 MB.")
        except web.HTTPException as e:
            return error(e.status, "Pedido recusado.")
        except Exception:
            return error(503, "Não foi possível concluir. Confira o espaço e tente de novo.")
        if resp.prepared:
            return resp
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
        revision = f"{self.store.version}-{int(self.store.online)}-{int(bool(self.remote and self.phones))}-{int(req[IS_LOCAL])}"
        if req.query.get("rev") == revision:
            return web.Response(status=204)
        return web.json_response(
            {
                "revision": revision,
                "local": req[IS_LOCAL],
                "device": self.device,
                "drive": self.store.online,
                "remote": bool(self.remote and self.phones),
                "items": self.store.all(),
            }
        )

    async def bridge_request(self, req):
        ip = req.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
        return await self.bridge.receive(self, req, ip)

    async def options(self, req):
        if req.method == "POST":
            data = await req.json()
            if not isinstance(data, dict):
                raise web.HTTPBadRequest()
            if "mode" in data and self.bridge:
                return await self.bridge.configure(data)
            days = data.get("days")
            if data.get("confirmed") is not True:
                raise web.HTTPBadRequest()
            await asyncio.to_thread(self.store.set_retention, days)
        return web.json_response(
            {
                "days": self.store.retention_days,
                "counts": {str(n): self.store.expired_count(n) for n in (7, 30, 90)},
                "bridge": self.bridge.info() if self.bridge else None,
            }
        )

    async def install(self, req):
        name = req.match_info["name"]
        if name not in ("EPM Enviar.shortcut", "EPM Receber.shortcut"):
            raise web.HTTPNotFound()
        filename = "reserva-" + name if req.query.get("reserve") == "1" else name
        return web.Response(
            body=(ASSETS / "shortcuts" / filename).read_bytes(),
            content_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    async def activate(self, req):
        peer = req.headers["X-Forwarded-For"].split(",")[-1].strip()
        if time.monotonic() >= self.deadline:
            self.activations.clear()
        entry = self.activations.get(req.match_info["key"])
        if not entry or entry[:2] != (self.remote, self.phones.get(peer)):
            raise web.HTTPForbidden()
        if self.bridge and self.bridge.idle() is None:
            raise web.HTTPForbidden()
        self.activations.clear()
        # Entregar texto para que o app Atalhos salve o JSON sem converter o dicionário.
        return web.Response(text=json.dumps(entry[2]), content_type="text/plain")

    async def links(self, req):
        peer = req.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
        code = await req.text()
        if (
            req[IS_LOCAL]
            or not self.ticket
            or not eq(code, self.ticket)
            or time.monotonic() >= self.deadline
        ):
            raise web.HTTPForbidden()
        self.ticket = ""
        host, node, deadline = self.remote, self.phones[peer], self.deadline
        url = "http://" + host
        result = {
            "send": url + "/s/" + self.keys["push"],
            "read": url + "/c/" + self.live_key(node),
        }
        if self.bridge and self.bridge.mode == "auto" and self.bridge.key:
            result["desktop"] = host.split(".")[0]
            result["notebook"] = await self.bridge.phone_links(node)
        if (
            host != self.remote
            or self.phones.get(peer) != node
            or self.deadline != deadline
            or time.monotonic() >= deadline
        ):
            raise web.HTTPForbidden()

        def issue(profile):
            key = secrets.token_urlsafe(32)
            self.activations[key] = (host, node, profile)
            return url + "/activate/" + key

        profile = {"epm": "v1", "send": result["send"], "read": result["read"]}
        result["activate"] = issue(profile)
        if backup := result.get("notebook"):
            result["activateAuto"] = issue(
                {
                    **profile,
                    "selector": result["desktop"],
                    "sendBackup": backup["send"],
                    "readBackup": backup["read"],
                }
            )
        result["seconds"] = max(1, int(deadline - time.monotonic()))
        return web.json_response(result)

    async def setup(self, req):
        if not self.remote or not self.phones:
            return web.Response(
                text="<p>Abra o Tailscale nos dois aparelhos com a mesma conta e reabra a configuração. Aguardando o iPhone.</p>",
                content_type="text/html",
            )
        html = (ASSETS / "setup.html").read_text(encoding="utf8")
        url = "http://" + self.remote
        self.activations.clear()
        self.ticket = secrets.token_urlsafe(18)
        self.deadline = time.monotonic() + 600
        for name, value in [
            ("panel", url + "/#k=" + self.keys["mobile"] + "&pair=" + self.ticket),
            ("push", url + "/s/" + self.keys["push"]),
        ]:
            html = html.replace("@" + name + "@", qr(value))
        nodes = sorted(set(self.phones.values()))
        codes = "".join(
            '<figure><img alt="Receber do PC" src="'
            + qr(url + "/c/" + self.live_key(node))
            + '">'
            + (f"<figcaption>Dispositivo {i + 1}</figcaption>" if len(nodes) > 1 else "")
            + "</figure>"
            for i, node in enumerate(nodes)
        )
        html = html.replace("@live@", codes)
        return web.Response(text=html, content_type="text/html")

    @staticmethod
    def check_link(value):
        # Evita salvar no Drive o endereço privado que acabou de ser copiado no iPhone.
        if re.search(
            r"https?://[^/\s]+:41853/(?:activate/|[scr]/|#k=)[A-Za-z0-9_-]{32,}", value, re.I
        ):
            raise web.HTTPBadRequest()

    async def send_text(self, local, value):
        if not isinstance(value, str):
            raise ValueError()
        if not local:
            self.check_link(value)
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
        return await self.send_text(req[IS_LOCAL], await req.text())

    async def shortcut(self, req):
        if req.content_type == "application/json":
            j = await req.json()
            value = j.get("texto") if isinstance(j, dict) else None
        elif req.content_type == "multipart/form-data":
            return await self.from_phone(req)
        elif req.content_type == "application/x-www-form-urlencoded":
            form = await req.post()
            value = form.get("texto") or form.get("item")
        else:
            value = await req.text()
        return await self.send_text(False, value)

    async def from_phone(self, req):
        if self.active >= 3:
            raise web.HTTPTooManyRequests()
        self.active += 1
        try:
            with tempfile.TemporaryDirectory(dir=self.home) as folder:
                items = await transfer.read_parts(req, Path(folder))
                if len(items) == 1 and items[0][1] is None:
                    return await self.send_text(False, items[0][0])
                if any(path is None for _, path in items) or not self.copy_files:
                    raise ValueError()
                for name, path in items:
                    if path.stat().st_size <= 4096 and Path(name).suffix.lower() in (
                        "",
                        ".json",
                        ".url",
                        ".txt",
                        ".webloc",
                        ".text",
                    ):
                        self.check_link(path.read_bytes().decode("utf-8", errors="ignore"))
                paths = []
                for name, path in items:
                    key = await asyncio.to_thread(
                        self.store.add, "iPhone", file=path, name=name, pin=True
                    )
                    paths.append(self.home / "copias" / key / name)
                try:
                    await asyncio.to_thread(self.copy_files, paths)
                except Exception:
                    self.notify("Recebido no histórico. Não consegui copiar para o Windows.")
                    return web.json_response(
                        {"error": "Recebido somente no histórico."}, status=409
                    )
                self.notify("Recebido do iPhone. Use Ctrl + V.")
                return web.json_response(OK)
        finally:
            self.active -= 1

    async def current(self, req):
        if self.reading.locked():
            raise web.HTTPTooManyRequests()
        async with self.reading:
            clip = await asyncio.to_thread(self.read_clip)
            if not clip.text and not clip.png and not clip.files:
                self.notify("Copie um texto, uma imagem ou um arquivo antes dos três toques.")
                return web.Response(status=204)
            self.notify("O iPhone solicitou o conteúdo copiado neste PC.")
            return await transfer.reply(req, clip, self.home)

    async def receive(self, req):
        for r in self.store.all():
            if r["kind"] == "text" and r["source"] == self.device:
                return web.Response(text=r["text"])
        return web.Response(status=404, text="Nenhum texto enviado por este computador.")

    async def file_in(self, local, path, name):
        if Path(name).suffix.lower() in (".json", ".txt") and path.stat().st_size <= 4096:
            self.check_link(path.read_bytes().decode("utf-8", errors="ignore"))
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
            await self.file_in(req[IS_LOCAL], tmp, name)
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
            if not target.exists():
                await asyncio.to_thread(shutil.copyfile, p, target)
            p = target
        self.copy(r.get("text"), p)
        return web.json_response(OK)

    async def delete(self, req):
        key = req.match_info["id"]
        await asyncio.to_thread(self.store.delete, key)
        return web.json_response(OK)

    async def start(self):
        self.runner = web.AppRunner(self.app, access_log=None, shutdown_timeout=2)
        await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", 41854).start()
