"""Transferências pedidas pelos atalhos do iPhone."""

import asyncio
import mimetypes
import os
import re
import shutil
import tempfile
import urllib.parse
import zipfile
from dataclasses import dataclass
from pathlib import Path

from aiohttp import BodyPartReader, web

from store import LIMIT, filename

CHUNK = 512 * 1024
RESERVE = 512 * 1024**2
TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".pdf": "application/pdf",
    ".zip": "application/zip",
    ".mov": "video/quicktime",
    ".mp4": "video/mp4",
    ".m4a": "audio/mp4",
}


@dataclass
class Clip:
    text: str | None = None
    png: bytes | None = None
    files: tuple[Path, ...] = ()


def check_space(home, size=0):
    if shutil.disk_usage(home).free < RESERVE + size:
        raise web.HTTPInsufficientStorage()


def file_name(raw, media, prefix):
    name = filename(urllib.parse.unquote(raw or prefix))
    if Path(name).suffix:
        return name
    ext = next((k for k, v in TYPES.items() if v == media), None)
    if not ext:
        ext = mimetypes.guess_extension(media) if media else None
    return filename(name + (ext if ext and ext != ".bin" else ""))


def detect_media(tmp):
    with tmp.open("rb") as f:
        head = f.read(16)
    for magic, kind in [
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"\xff\xd8\xff", "image/jpeg"),
        (b"GIF8", "image/gif"),
        (b"%PDF-", "application/pdf"),
        (b"PK\x03\x04", "application/zip"),
    ]:
        if head.startswith(magic):
            return kind
    if head[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1"):
        return "image/heic"
    return ""


async def read_parts(req, folder):
    """Grava os bytes originais antes de expor qualquer item no histórico."""
    check_space(folder, req.content_length or 0)
    items = []
    reader = await req.multipart()
    while (part := await reader.next()) is not None:
        if not isinstance(part, BodyPartReader) or part.name not in {
            "texto",
            "item",
            "arquivo",
        }:
            raise ValueError()
        if len(items) >= 64:
            raise web.HTTPBadRequest()
        media = part.headers.get("Content-Type", "").split(";")[0].lower()
        tmp = folder / str(len(items))
        written = 0
        with tmp.open("xb") as f:
            while chunk := await part.read_chunk(CHUNK):
                if written >= 16 * 1024**2:
                    check_space(folder)
                    written = 0
                written += len(chunk)
                await asyncio.to_thread(f.write, chunk)
        # Atalhos pode atribuir um nome genérico ao conteúdo da área de transferência.
        generic = not part.filename or part.filename.casefold() in {
            "clipboard",
            "área de transferência",
            "text",
            "texto",
            "file",
            "arquivo",
            "image",
            "imagem",
            "blob",
        }
        if generic and media in ("", "application/octet-stream"):
            media = detect_media(tmp) or media
        name = file_name(part.filename, media, "iPhone")
        if generic and media == "application/octet-stream" and tmp.stat().st_size <= LIMIT:
            try:
                value = tmp.read_bytes().decode("utf-8-sig")
                if value.strip() and all(c.isprintable() or c.isspace() for c in value):
                    items.append((value, None))
                    continue
            except UnicodeError:
                pass
        plain = generic and media in (
            "",
            "text/plain",
            "application/x-www-form-urlencoded",
        )
        if part.name == "texto" or plain:
            if tmp.stat().st_size > LIMIT:
                raise ValueError()
            text = tmp.read_bytes().decode("utf-8-sig")
            if not text.strip() or "\0" in text:
                raise ValueError()
            items.append((text, None))
        else:
            items.append((name, tmp))
    if not items:
        raise ValueError()
    return items


def make_bundle(paths, dest):
    check_space(dest.parent, sum(p.stat().st_size for p in paths))
    used = set()
    with zipfile.ZipFile(dest, "x", compression=zipfile.ZIP_STORED) as z:
        for p in paths:
            name = p.name
            i = 1
            while name.casefold() in used:
                i += 1
                name = f"{p.stem} ({i}){p.suffix}"
            used.add(name.casefold())
            z.write(p, name)


def disposition(name, image=False):
    safe = re.sub(r"[^a-zA-Z0-9._ -]", "_", name)
    mode = "inline" if image else "attachment"
    return f"{mode}; filename=\"{safe}\"; filename*=UTF-8''" + urllib.parse.quote(name, safe="")


async def reply(req, clip, home):
    if clip.png:
        return web.Response(
            body=clip.png,
            content_type="image/png",
            headers={"Content-Disposition": disposition("Captura.png", True)},
        )
    if clip.files:
        with tempfile.TemporaryDirectory(dir=home) as folder:
            if len(clip.files) > 1:
                path = Path(folder) / "Arquivos.zip"
                await asyncio.to_thread(make_bundle, clip.files, path)
            else:
                path = clip.files[0]
            kind = (
                TYPES.get(path.suffix.lower())
                or mimetypes.guess_type(path.name)[0]
                or "application/octet-stream"
            )
            if kind.startswith("text/") or kind in {
                "application/json",
                "application/xml",
                "application/javascript",
                "image/svg+xml",
            }:
                kind = "application/octet-stream"
            with path.open("rb") as f:
                resp = web.StreamResponse(
                    headers={
                        "Content-Type": kind,
                        "Content-Disposition": disposition(
                            path.name, kind.startswith("image/")
                        ),
                        "Cache-Control": "no-store",
                        "X-Content-Type-Options": "nosniff",
                        "Referrer-Policy": "no-referrer",
                        "Content-Security-Policy": "default-src 'none'; sandbox",
                    }
                )
                resp.content_length = os.fstat(f.fileno()).st_size
                await resp.prepare(req)
                while chunk := await asyncio.to_thread(f.read, CHUNK):
                    await resp.write(chunk)
                await resp.write_eof()
                return resp
    if clip.text:
        return web.Response(text=clip.text)
    return web.Response(status=204)
