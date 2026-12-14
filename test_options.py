import hashlib
import json
import plistlib
import re
from urllib.parse import urlsplit

import pytest
from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer

from bridge import Bridge, Computer
from core import LOCAL, Service
from shortcut_templates import template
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


@pytest.mark.asyncio
async def test_independent_shortcuts(tmp_path):
    # Simula os dois endereços da rede, com encaminhamento só durante o pareamento.
    a = receiver(tmp_path / "desktop", "desktop", 5000)
    b = receiver(tmp_path / "notebook", "notebook", 200)
    b.keys["local"] = "local-b"
    b.keys["push"] = "push-b"
    pc_b = PC | {"Authorization": "Bearer local-b"}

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
        code = (
            await (
                await nb.post("/options", headers=pc_b, json={"peer": "a", "mode": "receive"})
            ).json()
        )["code"]
        r = await pc.post(
            "/options", headers=PC, json={"peer": "b", "mode": "auto", "code": code}
        )
        assert r.status == 200

        async def get_links():
            await pc.get("/setup", headers=PC)
            return await (await pc.post("/links", headers=IOS, data=a.ticket)).json()

        b.bridge.idle = lambda: None
        assert (await get_links())["notebook"] is None
        b.bridge.idle = lambda: 200
        a.bridge.idle = lambda: None
        assert (await get_links())["notebook"] is None
        a.bridge.idle = lambda: 5000
        links = await get_links()
        assert links["desktop"] == "desktop"
        second = links["notebook"]
        assert second["name"] == "notebook"
        assert all(urlsplit(second[k]).netloc == b.remote for k in ("send", "read"))
        assert b.bridge.key not in json.dumps(links)
        address = urlsplit(links["activateAuto"]).path
        profile = json.loads(await (await pc.get(address, headers=IOS)).text())
        assert profile["selector"] == "desktop"
        assert profile["sendBackup"] == second["send"]
        assert profile["readBackup"] == second["read"]
        assert (await pc.get(urlsplit(links["activate"]).path, headers=IOS)).status == 403
        # O desktop e o notebook param. Cada um reinicia sozinho com a chave local.
    for original, profile in ((a, links), (b, second)):
        service = receiver(original.home, original.device, 100)
        service.keys = original.keys
        service.remote = original.remote
        assert service.bridge.key and not service.bridge.peers
        send, read = [urlsplit(profile[k]).path for k in ("send", "read")]
        headers = {"Host": service.remote, "X-Forwarded-For": IOS["X-Forwarded-For"]}
        copied = []
        service.copy = lambda value, path: copied.append(Clip(text=value))
        service.copy_files = lambda paths: copied.append(Clip(files=tuple(paths)))
        service.read_clip = lambda: copied[-1]
        async with TestClient(TestServer(service.app)) as c:
            r = await c.post(send, headers=headers, data={"item": "olá"})
            assert (
                r.status == 200 and await (await c.get(read, headers=headers)).text() == "olá"
            )
            for name, kind, raw in [
                ("foto.png", "image/png", b"imagem"),
                ("doc.pdf", "application/pdf", b"pdf"),
            ]:
                data = FormData()
                data.add_field("item", raw, filename=name, content_type=kind)
                r = await c.post(send, headers=headers, data=data)
                assert r.status == 200
                r = await c.get(read, headers=headers)
                assert r.content_type == kind and await r.read() == raw
            assert len(copied) == len(service.store.all()) == 3
            if original is a:
                continue
            service.phones["192.0.2.5"] = "another"
            wrong = headers | {"X-Forwarded-For": "192.0.2.5"}
            assert (await c.get(read, headers=wrong)).status == 403
            assert (await c.post(send, headers=wrong, data="x")).status == 403
            assert (await c.get(send.replace("/s/", "/c/"), headers=headers)).status == 403
            assert (
                await c.post(read.replace("/c/", "/s/"), headers=headers, data="x")
            ).status == 403
            service.paused.touch()
            assert (await c.get(read, headers=headers)).status == 403
            service.paused.unlink()
            service.bridge.idle = lambda: None
            assert (await c.get(read, headers=headers)).status == 403
            assert (await c.post(send, headers=headers, data="x")).status == 403
            service.bridge.idle = lambda: 100
            assert (await c.post("/options", headers=pc_b, json={"mode": "off"})).status == 200
            assert (await c.get(read, headers=headers)).status == 403
            assert (await c.post(send, headers=headers, data="x")).status == 403
            assert len(copied) == 3


def test_iphone_profile():
    for backup in (False, True):
        saved = None
        for kind in ("read", "send"):
            calls = []
            keys = []
            loading = []
            for action in plistlib.loads(template(kind, backup=backup))["WFWorkflowActions"]:
                op = action["WFWorkflowActionIdentifier"].removeprefix("is.workflow.actions.")
                params = action["WFWorkflowActionParameters"]
                if op == "documentpicker.save":
                    assert kind == "read" and params["WFSaveFileOverwrite"]
                    saved = params["WFFileDestinationPath"]
                    assert saved.endswith(".txt")
                elif op == "documentpicker.open":
                    assert saved and params["WFGetFilePath"] == saved
                    loading.append(params["UUID"])
                elif op == "getvalueforkey":
                    keys.append(params["WFDictionaryKey"])
                elif op == "runworkflow":
                    calls.append(params["WFWorkflowName"])
            assert len(loading) == (2 if kind == "read" else 1)
            assert calls == (["EPM Online"] if backup else [])
            assert kind in keys
            assert ("selector" in keys) == backup
            assert (kind + "Backup" in keys) == backup


def test_send_sources():
    # Executa os ramos do envio do plist após a validação do destino.
    def send(steps, shared, clipboard):
        variables = {"ExtensionInput": shared}
        stack, posted = [], []
        reads = 0

        def resolve(ref):
            return variables[ref.get("OutputUUID", ref["Type"])]

        for op, p in steps:
            if op == "conditional":
                mode = p["WFControlFlowMode"]
                if mode == 0:
                    active = all(stack)
                    if active:
                        assert p["WFCondition"] in (100, 101)
                        item = resolve(p["WFInput"]["Variable"]["Value"])
                        active = bool(item) == (p["WFCondition"] == 100)
                    stack.append(active)
                elif mode == 1:
                    stack[-1] = not stack[-1]
                else:
                    stack.pop()
            elif all(stack):
                if op == "getclipboard":
                    reads += 1
                    variables[p["UUID"]] = clipboard
                elif op == "downloadurl":
                    (field,) = p["WFFormValues"]["Value"]["WFDictionaryFieldValueItems"]
                    assert (
                        field["WFItemType"] == 5 and field["WFKey"]["Value"]["string"] == "item"
                    )
                    posted.append(resolve(field["WFValue"]["Value"]["Value"]))
                    variables[p["UUID"]] = {"ok": True}
                elif op == "getvalueforkey":
                    variables[p["UUID"]] = resolve(p["WFInput"]["Value"])[p["WFDictionaryKey"]]
                elif op == "exit":
                    break
        return reads, posted

    for backup in (False, True):
        shortcut = plistlib.loads(template("send", backup=backup))
        assert not shortcut["WFWorkflowNoInputBehavior"]
        steps = [
            (
                a["WFWorkflowActionIdentifier"].removeprefix("is.workflow.actions."),
                a["WFWorkflowActionParameters"],
            )
            for a in shortcut["WFWorkflowActions"]
        ]
        steps = steps[next(i for i, (op, _) in enumerate(steps) if op == "url") + 1 :]
        for value in ("Olá", b"\x89PNG", b"%PDF"):
            assert send(steps, value, "anterior") == (0, [value])
            assert send(steps, None, value) == (1, [value])
        assert send(steps, None, None) == (1, [])


def test_iphone_urls():
    # Reproduz o preenchimento de campos de texto do Atalhos com variáveis de ações.
    def expand(field, outputs):
        assert field["WFSerializationType"] == "WFTextTokenString"
        value = field["Value"]
        assert value["string"] == "\ufffc"
        ref = value["attachmentsByRange"]["{0, 1}"]
        assert ref["Type"] == "ActionOutput"
        return outputs[ref["OutputUUID"]]

    for kind, paths in (("send", ["s", "s"]), ("read", ["activate", "c"])):
        outputs, requests, hosts = {}, [], []
        for action in plistlib.loads(template(kind))["WFWorkflowActions"]:
            op = action["WFWorkflowActionIdentifier"].removeprefix("is.workflow.actions.")
            params = action["WFWorkflowActionParameters"]
            if op == "text.match":
                path = paths[len(requests)]
                url = f"http://pc.exemplo.ts.net:41853/{path}/" + "x" * 43
                outputs[params["UUID"]] = re.fullmatch(params["WFMatchTextPattern"], url)[0]
            elif op == "url":
                outputs[params["UUID"]] = expand(params["WFURLActionURL"], outputs)
            elif op in ("geturlcomponent", "downloadurl"):
                actual = expand(params["WFURL"], outputs)
                assert actual == url
                if op == "geturlcomponent":
                    hosts.append(urlsplit(actual).hostname)
                else:
                    assert params["WFHTTPMethod"] == ("POST" if kind == "send" else "GET")
                    requests.append(urlsplit(actual).path.split("/")[1])
        assert requests == paths
        assert hosts == (["pc.exemplo.ts.net"] if kind == "read" else [])


@pytest.mark.asyncio
async def test_install_and_activate(tmp_path):
    s = receiver(tmp_path, "desktop", 0)
    phone = {k: v for k, v in IOS.items() if k != "Authorization"}
    other = {**phone, "X-Forwarded-For": "192.0.2.2"}
    s.phones["192.0.2.2"] = "other"
    async with TestClient(TestServer(s.app)) as c:
        for name, digest in {
            "EPM Enviar.shortcut?v=4": "4cc0fb07ed04c0abee7dba72b787e176b291d85b897cb89e5a110bc1a07f29d6",
            "EPM Receber.shortcut?v=3": "e4cfa9061aad46acf23919527dbe42a58028e84a4ac1c9ba30aaef4f4827e17d",
            "EPM Enviar.shortcut?v=4&reserve=1": "ceca9008b9c64346eb211e43ce90b006417ef1b04c17566f3f0e06c96668001b",
            "EPM Receber.shortcut?v=3&reserve=1": "638b154742ef7af6a79fd83b36d221ded9289ec110ac98f857627472c8c40368",
        }.items():
            r = await c.get("/install/" + name, headers=phone)
            assert r.status == 200 and r.content_disposition.filename == urlsplit(name).path
            assert hashlib.sha256(await r.read()).hexdigest() == digest
        assert (await c.get("/install/acesso.bin", headers=phone)).status == 404

        async def scan():
            await c.get("/setup", headers=PC)
            result = await (await c.post("/links", headers=IOS, data=s.ticket)).json()
            assert "activateAuto" not in result
            return urlsplit(result["activate"]).path

        old = await scan()
        path = await scan()
        assert (await c.get(old, headers=phone)).status == 403
        for headers in (
            PC,
            other,
            {**phone, "Sec-Fetch-Mode": "navigate"},
            {**phone, "Sec-Purpose": "prefetch"},
        ):
            assert (await c.get(path, headers=headers)).status == 403
        assert (await c.head(path, headers=phone)).status == 403
        s.bridge.idle = lambda: None
        assert (await c.get(path, headers=phone)).status == 403
        s.bridge.idle = lambda: 0
        r = await c.get(path, headers=phone)
        assert r.status == 200 and r.headers["Cache-Control"] == "no-store"
        assert json.loads(await r.text()) == {
            "epm": "v1",
            "send": "http://" + s.remote + "/s/push",
            "read": "http://" + s.remote + "/c/" + s.live_key("phone"),
        }
        private = json.dumps(
            {"epm": "v1", "read": "http://" + s.remote + "/c/" + s.live_key("phone")}
        ).encode()
        form = FormData()
        form.add_field("item", private, filename="EnviarParaMim-v3.txt")
        assert (await c.post("/s/push", headers=phone, data=form)).status == 400
        assert (
            await c.post(
                "/file", headers={**IOS, "X-Name": "EnviarParaMim-v3.txt"}, data=private
            )
        ).status == 400
        assert not s.store.all()
        assert (await c.get(path, headers=phone)).status == 403
        path = await scan()
        s.deadline = 0
        assert (await c.get(path, headers=phone)).status == 403
