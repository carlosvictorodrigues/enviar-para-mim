import json

import pytest
from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer

from bridge import Bridge, Computer
from core import LOCAL, Service
from transfer import Clip

PC = {"Host": LOCAL, "Authorization": "Bearer local"}
IOS = {
    "Host": "desktop.invalid:41853",
    "X-Forwarded-For": "192.0.2.1",
    "Authorization": "Bearer mobile",
}


def identity(data):
    return data


def receiver(path, name, idle):
    s = Service(
        path,
        None,
        {k: k for k in ("local", "push", "pull", "mobile")},
        lambda *a: None,
        lambda v: None,
        lambda: Clip(text=name),
        lambda files: None,
    )
    s.remote = name + ".invalid:41853"
    s.phones = {IOS["X-Forwarded-For"]: "phone"}
    s.bridge = Bridge(path, lambda: idle, identity, identity)
    return s


@pytest.mark.asyncio
async def test_options(tmp_path):
    s = receiver(tmp_path, "desktop", 0)
    async with TestClient(TestServer(s.app)) as c:
        assert (await c.get("/options", headers=IOS)).status == 403
        assert (
            await c.post("/options", headers=IOS, json={"days": 7, "confirmed": True})
        ).status == 403
        assert (await c.post("/options", headers=PC, json={"days": 7})).status == 400
        assert s.store.retention_days == 0
        r = await c.post(
            "/s/push", headers=IOS, json={"texto": "http://example.invalid:41853/c/" + "x" * 43}
        )
        assert r.status == 400 and not s.store.all()
        assert (
            await c.post(
                "/options", headers=PC, data=json.dumps({"days": 30, "confirmed": True})
            )
        ).status == 200
        assert s.store.retention_days == 30
        assert (await c.get("/setup", headers=PC)).status == 200
        code = s.ticket
        assert (await c.post("/links", headers=IOS, data="errado")).status == 403
        links = await (await c.post("/links", headers=IOS, data=code)).json()
        assert links["send"].endswith("/s/push") and links["read"].endswith(
            "/c/" + s.live_key("phone")
        )
        assert 0 < links["seconds"] <= 600
        assert (await c.post("/links", headers=IOS, data=code)).status == 403
        await c.get("/setup", headers=PC)
        s.deadline = 0
        assert (await c.post("/links", headers=IOS, data=s.ticket)).status == 403


@pytest.mark.asyncio
async def test_bridge(tmp_path):
    a = receiver(tmp_path / "a", "desktop", 5000)
    b = receiver(tmp_path / "b", "notebook", 100)

    @web.middleware
    async def proxy(req, handler):
        if req.path.startswith("/bridge/"):
            req = req.clone(headers={**req.headers, "X-Forwarded-For": "192.0.2.2"})
        return await handler(req)

    b.app.middlewares.insert(0, proxy)
    async with TestClient(TestServer(b.app)) as nb, TestClient(TestServer(a.app)) as pc:
        b.bridge.peers = {"a": Computer("desktop", a.remote, "", ("192.0.2.2",), True)}
        a.bridge.peers = {
            "b": Computer("notebook", b.remote, f"127.0.0.1:{nb.port}", ("192.0.2.3",), True)
        }
        r = await nb.post("/options", headers=PC, json={"peer": "a", "mode": "receive"})
        code = (await r.json())["code"]
        assert len(code) == 8
        data = {"peer": "b", "mode": "auto", "code": code}
        assert (
            await pc.post(
                "/options",
                headers=PC,
                json=data | {"code": str((int(code) + 1) % 100000000).zfill(8)},
            )
        ).status == 403
        assert (await pc.post("/options", headers=PC, json=data)).status == 200
        assert (await pc.post("/options", headers=PC, json=data)).status == 403
        assert Bridge(a.home, lambda: 0, identity, identity).key == b.bridge.key
        assert (await nb.post("/bridge/read", headers={"Host": b.remote})).status == 403
        read = "/c/" + a.live_key("phone")
        assert await (await pc.get(read, headers=IOS)).text() == "notebook"
        r = await pc.post("/s/push", headers=IOS, json={"texto": "oi"})
        assert r.status == 200
        assert not a.store.all() and b.store.all()[0]["text"] == "oi"
        form = FormData()
        form.add_field("item", b"abc", filename="teste.pdf")
        assert (await pc.post("/s/push", headers=IOS, data=form)).status == 200
        p = b.store.get(b.store.all()[0]["id"])[1]
        assert p.read_bytes() == b"abc"
        b.read_clip = lambda: Clip(files=(p,))
        r = await pc.get(read, headers=IOS)
        assert r.content_type == "application/pdf" and await r.read() == b"abc"
        b.paused.touch()
        assert (await pc.get(read, headers=IOS)).status != 200
        b.paused.unlink()
        b.bridge.idle = lambda: None
        assert await (await pc.get(read, headers=IOS)).text() == "desktop"
        b.bridge.idle = lambda: 6000
        assert await (await pc.get(read, headers=IOS)).text() == "desktop"
        b.bridge.idle = lambda: 0
        assert (await nb.post("/options", headers=PC, json={"mode": "off"})).status == 200
        assert not b.bridge.path.exists()
        assert await (await pc.get(read, headers=IOS)).text() == "desktop"
