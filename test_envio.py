import os
from urllib.parse import quote

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from core import LOCAL, Service
from store import Store

PC = {"Host": LOCAL, "Authorization": "Bearer local-test"}
PHONE = {
    "Host": "meu-pc.example.invalid:41853",
    "Authorization": "Bearer mobile-test",
    "X-Forwarded-For": "192.0.2.55",
}


@pytest_asyncio.fixture
async def client(tmp_path):
    copied = []
    s = Service(
        tmp_path,
        None,
        {k: k + "-test" for k in ("local", "mobile", "push", "pull")},
        lambda t, p: copied.append((t, p)),
        lambda msg: None,
    )
    s.remote = PHONE["Host"]
    s.phones = {PHONE["X-Forwarded-For"]}
    async with TestClient(TestServer(s.app)) as conn:
        yield conn, copied


@pytest.mark.asyncio
async def test_text(client):
    c, copied = client
    data = "mensagem\n🥥 ação"
    for route, args in [
        ("/s/push-test", {"json": {"texto": data}}),
        ("/text", {"data": data}),
    ]:
        r = await c.post(route, headers=PHONE, **args)
        assert r.status == 200
        assert copied.pop() == (data, None)
    r = await c.post("/text", headers=PC, data="do computador")
    assert r.status == 200 and not copied
    assert await (await c.get("/r/pull-test", headers=PHONE)).text() == "do computador"
    version = (await (await c.get("/api", headers=PHONE)).json())["revision"]
    assert (await c.get("/api?rev=" + version, headers=PHONE)).status == 204


@pytest.mark.asyncio
async def test_auth(client):
    c, copied = client
    for hdr in [
        {"Authorization": ""},
        {"X-Forwarded-For": "192.0.2.1"},
        {"Origin": "https://example.invalid"},
    ]:
        assert (await c.post("/text", headers=PHONE | hdr, data="x")).status in (401, 403)
    assert (await c.get("/setup", headers=PHONE)).status == 403
    assert (await c.post("/s/pull-test", headers=PHONE, data="x")).status == 403
    assert (await c.get("/r/push-test", headers=PHONE)).status == 403
    assert not copied


@pytest.mark.asyncio
async def test_file(client):
    c, copied = client
    b = os.urandom(128 * 1024)
    for name in ["orçamento 1.pdf", "../CON.txt", "aux.jpg", "x:stream"]:
        r = await c.post("/file", data=b, headers=PHONE | {"X-Name": quote(name)})
        assert r.status == 200
        item = (await (await c.get("/api", headers=PC)).json())["items"][0]
        key = item["id"]
        assert not set("/:\\").intersection(item["name"])
        assert await (await c.get("/file/" + key, headers=PC)).read() == b
        assert (await c.post("/copy/" + key, headers=PC)).status == 200
        assert copied.pop()[1].read_bytes() == b
        assert (await c.delete("/item/" + key, headers=PC)).status == 200
        assert (await c.get("/file/" + key, headers=PC)).status == 404


def test_reconnect(tmp_path):
    drive = tmp_path / "Drive" / "Enviar para mim"
    a = Store(tmp_path / "a", drive)
    b = Store(tmp_path / "b", drive)
    f = tmp_path / "tmp"
    f.write_bytes(b"foto")
    key = a.add("iPhone", file=f, name="foto.jpg")
    a.sync()
    assert not a.online and a.get(key)[1].read_bytes() == b"foto"
    drive.parent.mkdir()
    a = Store(tmp_path / "a", drive)
    txt = a.add("PC", text="abc")
    a.sync()
    b.sync()
    assert b.get(key)[1].read_bytes() == b"foto"
    assert b.get(txt)[0]["text"] == "abc"
    b.delete(key)
    b.sync()
    a.sync()
    assert a.all() == b.all() and len(a.all()) == 1
    assert not list(drive.rglob("foto.jpg"))


def test_atalho_selecao_windows(tmp_path):
    """Isola a área de transferência real em outra estação do Windows."""
    import subprocess
    import sys

    if sys.platform != "win32":
        pytest.skip("Atalho exclusivo do Windows")
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from medir import isolate; isolate(); "
            "from test_envio import _test_selection; _test_selection()",
        ],
        check=True,
        timeout=15,
        env=dict(os.environ, EPM_TEST_HOME=str(tmp_path)),
    )


def _test_selection():
    from pathlib import Path
    from unittest.mock import patch

    import desktop as ds
    import selection

    g, w, api = ds.win32gui, ds.wc, ds.win32api
    s = Service(Path(os.environ["EPM_TEST_HOME"]), None, {}, ds.copy, lambda msg: None)
    edit = g.CreateWindowEx(
        0, "EDIT", "Antes [ação] depois", w.WS_POPUP, 0, 0, 250, 80, 0, 0, 0, None
    )
    g.SetFocus(edit)
    ds.copy("não enviar", None)
    try:
        # A estação privada não recebe eventos físicos do usuário.
        with (
            patch.object(g, "GetForegroundWindow", return_value=edit),
            patch.object(g, "RegisterHotKey"),
        ):

            def press():
                api.PostThreadMessage(
                    api.GetCurrentThreadId(), w.WM_HOTKEY, 1, (ord("C") << 16) | 3
                )
                g.PostQuitMessage(0)
                ds.hotkeys(s)

            g.SendMessage(edit, w.EM_SETSEL, 7, 11)
            press()
            assert [r["text"] for r in s.store.all()] == ["ação"]
            ds.open_clip()
            try:
                assert ds.cb.GetClipboardData(w.CF_UNICODETEXT) == "ação"
            finally:
                ds.cb.CloseClipboard()
            press()
            assert len(s.store.all()) == 2
            g.SendMessage(edit, w.EM_SETSEL, 0, 0)
            press()
            assert len(s.store.all()) == 2
            with patch.object(selection, "_request_copy", return_value=True):
                press()
                assert len(s.store.all()) == 2
            with patch.object(selection, "_focus", side_effect=[edit, None]):
                press()
                assert len(s.store.all()) == 2
    finally:
        g.DestroyWindow(edit)
