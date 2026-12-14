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
    s.phones = {PHONE["X-Forwarded-For"]: "one"}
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


def test_gestos_windows(tmp_path):
    import subprocess
    import sys

    if sys.platform != "win32":
        pytest.skip("Área de transferência do Windows")
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from medir import isolate; isolate(); "
            "from test_envio import _gestos; import asyncio; asyncio.run(_gestos())",
        ],
        check=True,
        timeout=45,
        env=dict(os.environ, EPM_TEST_HOME=str(tmp_path)),
    )


async def _gestos():
    import io
    import zipfile
    from pathlib import Path
    from unittest.mock import patch

    from aiohttp import FormData
    from PIL import Image

    import desktop as ds
    import winclip as cl

    home = Path(os.environ["EPM_TEST_HOME"])
    keys = {k: k + "-test" for k in ("local", "mobile", "push", "pull")}
    s = Service(
        home, home / "drive", keys, ds.copy, lambda _: None, cl.read_clip, cl.copy_files
    )
    s.remote = PHONE["Host"]
    s.phones = {PHONE["X-Forwarded-For"]: "one", "192.0.2.6": "two"}
    h = {k: v for k, v in PHONE.items() if k != "Authorization"}
    url = "/c/" + s.live_key("one")
    async with TestClient(TestServer(s.app)) as c:

        async def get():
            return await c.get(url, headers=h)

        async def post(data):
            res = await c.post("/s/push-test", headers=h, data=data)
            assert res.status == 200, (res.status, await res.text())

        def write(fmt, data):
            cl.open_clip()
            try:
                cl.cb.EmptyClipboard()
                cl.cb.SetClipboardData(fmt, data)
            finally:
                cl.cb.CloseClipboard()

        with patch.object(cl, "unlocked", return_value=False):
            assert (await get()).status == 403
        with patch.object(cl, "unlocked", return_value=True):
            assert (await c.get("/c/pull-test", headers=h)).status == 403
            assert (
                await c.get(url, headers=h | {"X-Forwarded-For": "192.0.2.6"})
            ).status == 403
            s.paused.touch()
            assert (await get()).status == 403
            s.paused.unlink()
            s.store.add(s.device, text="antigo")
            await post({"item": "Ação 📱 e texto"})
            assert await (await get()).text() == "Ação 📱 e texto"
            form = FormData()
            form.add_field("item", "Teste do iPhone".encode(), filename="Clipboard")
            await post(form)
            assert await (await get()).text() == "Teste do iPhone"
            img = Image.new("RGB", (64, 32), (12, 100, 235))
            bmp = io.BytesIO()
            img.save(bmp, "BMP")
            write(cl.wc.CF_DIB, bmp.getvalue()[14:])
            r = await get()
            assert (
                r.content_type == "image/png"
                and Image.open(io.BytesIO(await r.read())).tobytes() == img.tobytes()
            )
            png = io.BytesIO()
            img.save(png, "PNG")
            write(cl.PNG, png.getvalue())
            assert await (await get()).read() == png.getvalue()
            form = FormData()
            form.add_field("item", png.getvalue(), filename="Clipboard")
            await post(form)
            result = await get()
            assert result.content_type == "image/png" and await result.read() == png.getvalue()
            for fmt, ext, media in [
                ("PNG", "png", "image/png"),
                ("JPEG", "jpg", "image/jpeg"),
                ("HEIF", "heic", "image/heic"),
            ]:
                buf = io.BytesIO()
                img.save(buf, fmt)
                form = FormData()
                form.add_field(
                    "item", buf.getvalue(), filename="ação." + ext, content_type=media
                )
                await post(form)
                cl.open_clip()
                try:
                    assert cl.cb.IsClipboardFormatAvailable(cl.wc.CF_DIB)
                    assert cl.cb.IsClipboardFormatAvailable(cl.PNG)
                    copied = Path(cl.cb.GetClipboardData(cl.wc.CF_HDROP)[0])
                finally:
                    cl.cb.CloseClipboard()
                s.store.sync()
                assert copied.name == "ação." + ext and copied.read_bytes() == buf.getvalue()
                result = await get()
                assert result.content_type == media and await result.read() == buf.getvalue()
            form = FormData()
            form.add_field("item", b"documento", filename="LEIAME")
            await post(form)
            result = await get()
            assert "LEIAME" in result.headers["Content-Disposition"]
            assert await result.read() == b"documento"
            raw = os.urandom(8 * 1024 * 1024)
            form = FormData()
            form.add_field("item", raw, filename="contrato.pdf", content_type="application/pdf")
            await post(form)
            r = await get()
            assert r.content_type == "application/pdf" and await r.read() == raw
            form = FormData()
            for b in (b"abc", b"xyz"):
                form.add_field("item", b, filename="arquivo.bin")
            await post(form)
            z = zipfile.ZipFile(io.BytesIO(await (await get()).read()))
            assert [z.read(name) for name in z.namelist()] == [b"abc", b"xyz"]
            # A marca de conteúdo excluído usa um DWORD do Windows.
            write(cl.EXCLUDED, bytes(4))
            assert (await get()).status == 403
            cl.open_clip()
            cl.cb.EmptyClipboard()
            cl.cb.CloseClipboard()
            assert (await get()).status == 204
            assert await (await c.get("/r/pull-test", headers=h)).text() == "antigo"
