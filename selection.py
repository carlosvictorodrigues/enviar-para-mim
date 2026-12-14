import ctypes
import time
from ctypes import wintypes as wt

import win32api
import win32clipboard as cb
import win32con as wc
import win32gui
import win32process


class _GuiThreadInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("flags", wt.DWORD),
        ("active", wt.HWND),
        ("focus", wt.HWND),
        ("capture", wt.HWND),
        ("menu", wt.HWND),
        ("move", wt.HWND),
        ("caret", wt.HWND),
        ("rect", wt.RECT),
    ]


class _Keyboard(ctypes.Structure):
    _fields_ = [
        ("vk", wt.WORD),
        ("scan", wt.WORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _Input(ctypes.Structure):
    # INPUT inclui uma união cujo maior membro é MOUSEINPUT.
    _fields_ = [("type", wt.DWORD), ("key", _Keyboard), ("padding", wt.DWORD * 2)]


def _focus(window):
    if not window or win32gui.GetForegroundWindow() != window:
        return None
    thread, _ = win32process.GetWindowThreadProcessId(window)
    info = _GuiThreadInfo()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetGUIThreadInfo(thread, ctypes.byref(info)):
        return None
    return info.focus or window


def _press_copy(terminal):
    # Ctrl+Insert evita interromper processos em terminais sem seleção.
    key = wc.VK_INSERT if terminal else ord("C")
    ext = wc.KEYEVENTF_EXTENDEDKEY if terminal else 0
    events = (_Input * 4)(
        _Input(1, _Keyboard(wc.VK_CONTROL)),
        _Input(1, _Keyboard(key, 0, ext)),
        _Input(1, _Keyboard(key, 0, ext | wc.KEYEVENTF_KEYUP)),
        _Input(1, _Keyboard(wc.VK_CONTROL, 0, wc.KEYEVENTF_KEYUP)),
    )
    return ctypes.windll.user32.SendInput(4, events, ctypes.sizeof(_Input)) == 4


def _request_copy(window, focus):
    cls = win32gui.GetClassName(focus).lower()
    if cls == "edit" or cls.startswith("richedit"):
        if win32gui.GetWindowLong(focus, wc.GWL_STYLE) & wc.ES_PASSWORD:
            return False
        _, sel = win32gui.SendMessageTimeout(
            focus, wc.EM_GETSEL, 0, 0, wc.SMTO_ABORTIFHUNG, 200
        )
        if sel != -1 and (sel & 0xFFFF) == (sel >> 16):
            return False
        win32gui.SendMessageTimeout(focus, wc.WM_COPY, 0, 0, wc.SMTO_ABORTIFHUNG, 400)
        return True
    return _press_copy(
        win32gui.GetClassName(window)
        in {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "mintty"}
    )


def selected_text(window):
    focus = _focus(window)
    if not focus:
        return None
    pid = win32process.GetWindowThreadProcessId(focus)[1]
    # O evento global chega enquanto o usuário ainda está soltando a combinação.
    deadline = time.monotonic() + 2
    keys = (wc.VK_CONTROL, wc.VK_MENU, wc.VK_SHIFT, wc.VK_LWIN, wc.VK_RWIN, ord("C"))
    while any(win32api.GetAsyncKeyState(k) & 0x8000 for k in keys):
        if time.monotonic() >= deadline or _focus(window) != focus:
            return None
        time.sleep(0.01)
    if _focus(window) != focus:
        return None
    before = cb.GetClipboardSequenceNumber()
    if not _request_copy(window, focus):
        return None
    deadline = time.monotonic() + 0.9
    while time.monotonic() < deadline:
        if _focus(window) != focus:
            return None
        if cb.GetClipboardSequenceNumber() != before:
            try:
                cb.OpenClipboard()
            except win32api.error:
                time.sleep(0.01)
                continue
            try:
                owner = cb.GetClipboardOwner()
                if not owner or win32process.GetWindowThreadProcessId(owner)[1] != pid:
                    return None
                if cb.IsClipboardFormatAvailable(wc.CF_UNICODETEXT):
                    return cb.GetClipboardData(wc.CF_UNICODETEXT)
                return None
            finally:
                cb.CloseClipboard()
        time.sleep(0.01)
    return None
