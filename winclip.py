"""Acesso pontual à área de transferência da sessão interativa do Windows."""

import ctypes
import io
import struct
import time
from ctypes import wintypes as wt
from pathlib import Path

import win32api
import win32clipboard as cb
import win32con as wc
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from store import LIMIT
from transfer import Clip

register_heif_opener()
PNG = cb.RegisterClipboardFormat("PNG")
EXCLUDED = cb.RegisterClipboardFormat("ExcludeClipboardContentFromMonitorProcessing")
BLOCK = cb.RegisterClipboardFormat("CanUploadToCloudClipboard")
IMAGE_EXT = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".bmp",
    ".heif",
    ".heic",
    ".webp",
    ".avif",
    ".tif",
    ".tiff",
}
PIXELS = 40_000_000


def open_clip():
    for i in range(12):
        try:
            cb.OpenClipboard()
            return
        except win32api.error:
            if i == 11:
                raise
            time.sleep(0.015)


def unlocked():
    user = ctypes.windll.user32
    user.OpenInputDesktop.restype = wt.HANDLE
    h = user.OpenInputDesktop(0, False, 1)
    if not h:
        return False
    try:
        name = ctypes.create_unicode_buffer(256)
        size = wt.DWORD()
        ok = user.GetUserObjectInformationW(
            wt.HANDLE(h), 2, name, ctypes.sizeof(name), ctypes.byref(size)
        )
        return bool(ok and name.value.lower() == "default")
    finally:
        user.CloseDesktop(wt.HANDLE(h))


class LastInput(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def idle_ms():
    if not unlocked():
        return None
    info = LastInput()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF


def safe_files(names):
    files = []
    for name in names:
        path = Path(name)
        if (
            not path.is_absolute()
            or len(path.drive) != 2
            or ":" in str(path)[2:]
            or ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3)
            or path.is_symlink()
            or path.is_junction()
            or not path.is_file()
        ):
            raise PermissionError()
        files.append(path)
    return tuple(files)


def read_clip():
    if not unlocked():
        raise PermissionError()
    open_clip()
    try:
        has = cb.IsClipboardFormatAvailable
        if has(EXCLUDED) or (has(BLOCK) and not any(cb.GetClipboardData(BLOCK)[:4])):
            raise PermissionError()
        if has(wc.CF_HDROP):
            fmt, data = "files", cb.GetClipboardData(wc.CF_HDROP)
        elif has(PNG):
            fmt, data = "png", cb.GetClipboardData(PNG)
        elif has(wc.CF_DIB):
            fmt, data = "dib", cb.GetClipboardData(wc.CF_DIB)
        elif has(wc.CF_UNICODETEXT):
            return Clip(text=cb.GetClipboardData(wc.CF_UNICODETEXT))
        else:
            return Clip()
    finally:
        cb.CloseClipboard()
    if fmt == "files":
        return Clip(files=safe_files(data))
    if fmt == "png" and data.startswith(b"\x89PNG\r\n\x1a\n"):
        end = data.rfind(b"IEND\xaeB\x60\x82")
        if end >= 0:
            return Clip(png=data[: end + 8])
    with Image.open(io.BytesIO(data), formats=["DIB", "PNG"]) as im:
        if im.width * im.height > PIXELS:
            raise ValueError()
        out = io.BytesIO()
        im.save(out, "PNG", compress_level=1)
        return Clip(png=out.getvalue())


def previews(path):
    if path.suffix.lower() in (".txt", ".text", ".utf8") and path.stat().st_size <= LIMIT:
        try:
            value = path.read_bytes().decode("utf-8-sig")
            if value and "\0" not in value:
                return [(wc.CF_UNICODETEXT, value)]
        except UnicodeError:
            pass
    if path.suffix.lower() not in IMAGE_EXT:
        return []
    try:
        with Image.open(
            path, formats=["PNG", "JPEG", "GIF", "BMP", "WEBP", "TIFF", "HEIF", "AVIF"]
        ) as im:
            if im.width * im.height > PIXELS:
                return []
            img = ImageOps.exif_transpose(im)
            png = io.BytesIO()
            img.save(png, "PNG", compress_level=1)
            bmp = io.BytesIO()
            img.convert("RGB").save(bmp, "BMP")
            return [(PNG, png.getvalue()), (wc.CF_DIB, bmp.getvalue()[14:])]
    except (OSError, ValueError, KeyError, Image.DecompressionBombError):
        return []


def copy_files(paths):
    extras = previews(paths[0]) if len(paths) == 1 else []
    data = struct.pack("<IiiII", 20, 0, 0, 0, 1) + ("\0".join(map(str, paths)) + "\0\0").encode(
        "utf-16le"
    )
    open_clip()
    try:
        cb.EmptyClipboard()
        cb.SetClipboardData(wc.CF_HDROP, data)
        for fmt, raw in extras:
            if fmt == wc.CF_UNICODETEXT:
                cb.SetClipboardText(raw, fmt)
            else:
                cb.SetClipboardData(fmt, raw)
    finally:
        cb.CloseClipboard()
