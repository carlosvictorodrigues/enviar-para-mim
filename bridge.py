"""Escolha de computador por gesto. Somente entre dois PCs pareados explicitamente."""

import asyncio
import base64
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass

import aiohttp
from aiohttp import web


@dataclass(frozen=True)
class Computer:
    name: str
    host: str
    address: str
    ips: tuple[str, ...]
    online: bool


def equal(a, b):
    return isinstance(a, str) and hmac.compare_digest(a.encode(), b.encode())


class Bridge:
    def __init__(self, home, idle, protect, unprotect):
        self.path = home / "par.bin"
        self.protect = protect
        self.idle = idle
        self.peers = {}
        self.mode = "off"
        self.peer = self.key = self.code = ""
        self.expires = 0
        self.attempts = 0
        self.lock = asyncio.Lock()
        if self.path.is_file():
            try:
                mode, peer, key = json.loads(unprotect(self.path.read_bytes()))
                if mode in ("auto", "receive") and peer and len(key) == 43:
                    self.mode, self.peer, self.key = mode, peer, key
            except Exception:
                # Uma chave de outra conta ou máquina não libera o acesso.
                pass

    def info(self):
        return {
            "mode": self.mode,
            "peer": self.peer,
            "paired": bool(self.key),
            "code": self.code if self.attempts > 0 and time.monotonic() < self.expires else "",
            "computers": [
                {"id": k, "name": p.name, "online": p.online} for k, p in self.peers.items()
            ],
        }

    def save(self, mode, peer="", key=""):
        if key:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_bytes(self.protect(json.dumps([mode, peer, key]).encode()))
            tmp.replace(self.path)
        else:
            self.path.unlink(missing_ok=True)
        self.mode, self.peer, self.key = mode, peer, key
        self.code = ""

    async def configure(self, data):
        async with self.lock:
            mode, peer = data.get("mode"), data.get("peer")
            if mode == "off":
                self.save("off")
            elif peer not in self.peers or not peer:
                raise web.HTTPBadRequest()
            elif mode == "receive":
                self.save("receive", peer)
                self.code = f"{secrets.randbelow(100_000_000):08d}"
                self.expires = time.monotonic() + 300
                self.attempts = 5
            elif mode == "auto":
                code = data.get("code", "")
                if not isinstance(code, str) or len(code) != 8 or not code.isdigit():
                    raise web.HTTPBadRequest()
                dest = self.peers[peer]
                async with aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=6)
                ) as client:
                    async with client.post(
                        "http://" + dest.address + "/bridge/pair",
                        headers={"Host": dest.host},
                        data=code,
                        allow_redirects=False,
                    ) as r:
                        if r.status != 200:
                            raise web.HTTPForbidden()
                        key = await r.text()
                        if len(key) != 43:
                            raise web.HTTPForbidden()
                self.save("auto", peer, key)
            else:
                raise web.HTTPBadRequest()
            return web.json_response(self.info())

    def phone_key(self, local_secret, phone, action):
        """Link direto para um único iPhone. Revogar o par invalida os links de reserva."""
        if self.mode != "receive" or not self.key or not phone:
            return None
        msg = f"direct-v1:{self.key}:{phone}:{action}".encode()
        digest = hmac.digest(local_secret.encode(), msg, "sha256")
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")

    async def phone_links(self, phone):
        """Só consultado na configuração de uso único. Nenhum histórico ou conteúdo trafega."""
        other = self.peers.get(self.peer)
        key = self.key
        if self.mode != "auto" or not key or not other or self.idle() is None:
            return None
        headers = {"Host": other.host, "Authorization": "Bearer " + key, "X-Phone": phone}
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as client:
                async with client.post(
                    "http://" + other.address + "/bridge/links",
                    headers=headers,
                    allow_redirects=False,
                ) as r:
                    if r.status != 200:
                        return None
                    tokens = await r.json()
        except (aiohttp.ClientError, TimeoutError, ValueError):
            return None
        if (
            self.key != key
            or self.idle() is None
            or other != self.peers.get(self.peer)
            or not isinstance(tokens, dict)
            or not all(
                isinstance(tokens.get(k), str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", tokens[k])
                for k in ("send", "read")
            )
        ):
            return None
        # O destino vem do Tailscale local, nunca de uma URL recebida na resposta.
        url = "http://" + other.host
        return {
            "name": other.name,
            "send": url + "/s/" + tokens["send"],
            "read": url + "/c/" + tokens["read"],
        }

    def authorized_host(self, ip):
        other = self.peers.get(self.peer)
        return self.mode == "receive" and other and ip in other.ips

    async def receive(self, service, req, ip):
        if not self.authorized_host(ip) or req.method != "POST":
            raise web.HTTPForbidden()
        if req.path == "/bridge/pair":
            code = await req.text()
            async with self.lock:
                if (
                    not self.authorized_host(ip)
                    or not self.code
                    or self.attempts <= 0
                    or time.monotonic() >= self.expires
                ):
                    raise web.HTTPForbidden()
                self.attempts -= 1
                if not equal(code, self.code):
                    raise web.HTTPForbidden()
                self.save("receive", self.peer, secrets.token_urlsafe(32))
                return web.Response(text=self.key)
        if (
            not self.key
            or not equal(req.headers.get("Authorization"), "Bearer " + self.key)
            or req.headers.get("X-Phone") not in service.phones.values()
        ):
            raise web.HTTPForbidden()
        idle = self.idle()
        if req.path == "/bridge/status":
            return web.json_response({"idle": idle})
        if idle is None:
            raise web.HTTPForbidden()
        if req.path == "/bridge/links":
            phone = req.headers["X-Phone"]
            return web.json_response(
                {
                    action: self.phone_key(service.keys["local"], phone, action)
                    for action in ("send", "read")
                }
            )
        if req.path == "/bridge/read" and not service.paused.exists() and service.read_clip:
            return await service.current(req)
        if req.path == "/bridge/send":
            return await service.shortcut(req)
        raise web.HTTPForbidden()

    async def forward(self, req, phone, read):
        """Consulta só a atividade. Depois de iniciar um envio nunca o repete em outro PC."""
        other = self.peers.get(self.peer)
        if self.mode != "auto" or not self.key:
            return None

        def use_local():
            if self.idle() is None:
                raise web.HTTPForbidden()
            return None

        if not other or not other.online:
            return use_local()
        base = "http://" + other.address + "/bridge/"
        headers = {"Host": other.host, "Authorization": "Bearer " + self.key, "X-Phone": phone}
        async with aiohttp.ClientSession(auto_decompress=False) as client:
            try:
                async with client.post(
                    base + "status",
                    headers=headers,
                    allow_redirects=False,
                    timeout=aiohttp.ClientTimeout(total=1.5),
                ) as r:
                    if r.status != 200:
                        return use_local()
                    idle = (await r.json()).get("idle")
            except (aiohttp.ClientError, TimeoutError, ValueError):
                return use_local()
            local = self.idle()
            if type(idle) is not int or idle < 0:
                return use_local()
            if local is not None and local <= idle + 250:
                return None
            if self.mode != "auto" or not self.key or other != self.peers.get(self.peer):
                raise web.HTTPForbidden()
            if not read:
                headers["Content-Type"] = req.headers.get("Content-Type", "text/plain")
                if req.content_length is not None:
                    headers["Content-Length"] = str(req.content_length)
            async with client.post(
                base + ("read" if read else "send"),
                headers=headers,
                data=None if read else req.content.iter_chunked(512 * 1024),
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=None, sock_connect=5, sock_read=90),
            ) as r:
                if r.status not in (200, 204):
                    raise web.HTTPBadGateway()
                if r.status == 204:
                    return web.Response(status=204)
                clean = {
                    k: r.headers[k]
                    for k in ("Content-Type", "Content-Disposition", "Content-Length")
                    if k in r.headers
                }
                clean.update(
                    {
                        "Cache-Control": "no-store",
                        "X-Content-Type-Options": "nosniff",
                        "Content-Security-Policy": "default-src 'none'; sandbox",
                        "Referrer-Policy": "no-referrer",
                    }
                )
                resp = web.StreamResponse(headers=clean)
                await resp.prepare(req)
                async for chunk in r.content.iter_chunked(512 * 1024):
                    await resp.write(chunk)
                await resp.write_eof()
                return resp
