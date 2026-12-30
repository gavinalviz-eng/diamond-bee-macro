"""Everything that touches Windows: the Roblox window, keyboard, mouse, screen.

Reads screen pixels and sends ordinary input. It never opens the Roblox
process for reading, injects anything, or changes game files.
"""
import ctypes
import os
import struct
import time
import zlib
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
winmm = ctypes.WinDLL("winmm")

ROBLOX_EXE = "robloxplayerbeta.exe"
ULONG_PTR = ctypes.c_size_t


def _sig(fn, res, *args):
    fn.restype, fn.argtypes = res, list(args)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


ENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
_sig(user32.EnumWindows, wt.BOOL, ENUMPROC, wt.LPARAM)
_sig(user32.IsWindow, wt.BOOL, wt.HWND)
_sig(user32.IsWindowVisible, wt.BOOL, wt.HWND)
_sig(user32.IsIconic, wt.BOOL, wt.HWND)
_sig(user32.ShowWindow, wt.BOOL, wt.HWND, ctypes.c_int)
_sig(user32.GetWindowThreadProcessId, wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD))
_sig(user32.GetForegroundWindow, wt.HWND)
_sig(user32.SetForegroundWindow, wt.BOOL, wt.HWND)
_sig(user32.GetClientRect, wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT))
_sig(user32.ClientToScreen, wt.BOOL, wt.HWND, ctypes.POINTER(wt.POINT))
_sig(user32.GetCursorPos, wt.BOOL, ctypes.POINTER(wt.POINT))
_sig(user32.SetCursorPos, wt.BOOL, ctypes.c_int, ctypes.c_int)
_sig(user32.GetAsyncKeyState, ctypes.c_short, ctypes.c_int)
_sig(user32.SendInput, wt.UINT, wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
_sig(user32.GetDC, wt.HDC, wt.HWND)
_sig(user32.ReleaseDC, ctypes.c_int, wt.HWND, wt.HDC)
_sig(gdi32.CreateCompatibleDC, wt.HDC, wt.HDC)
_sig(gdi32.CreateDIBSection, wt.HBITMAP, wt.HDC, ctypes.POINTER(BITMAPINFOHEADER), wt.UINT,
     ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD)
_sig(gdi32.SelectObject, wt.HGDIOBJ, wt.HDC, wt.HGDIOBJ)
_sig(gdi32.DeleteObject, wt.BOOL, wt.HGDIOBJ)
_sig(gdi32.DeleteDC, wt.BOOL, wt.HDC)
_sig(gdi32.SetStretchBltMode, ctypes.c_int, wt.HDC, ctypes.c_int)
_sig(gdi32.StretchBlt, wt.BOOL, wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.DWORD)
_sig(kernel32.OpenProcess, wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
_sig(kernel32.CloseHandle, wt.BOOL, wt.HANDLE)
_sig(kernel32.QueryFullProcessImageNameW, wt.BOOL, wt.HANDLE, wt.DWORD, wt.LPWSTR,
     ctypes.POINTER(wt.DWORD))
_sig(kernel32.CreateMutexW, wt.HANDLE, ctypes.c_void_p, wt.BOOL, wt.LPCWSTR)

# name: (scan code, virtual key)
KEYS = {
    "w": (0x11, 0x57), "a": (0x1E, 0x41), "s": (0x1F, 0x53), "d": (0x20, 0x44),
    "e": (0x12, 0x45), "r": (0x13, 0x52), "i": (0x17, 0x49), "o": (0x18, 0x4F),
    "space": (0x39, 0x20), "shift": (0x2A, 0xA0), "esc": (0x01, 0x1B), "enter": (0x1C, 0x0D), "backspace": (0x0E, 0x08),
    ",": (0x33, 0xBC), ".": (0x34, 0xBE), "pgup": (0x49, 0x21), "pgdn": (0x51, 0x22),
    "1": (0x02, 0x31), "2": (0x03, 0x32), "3": (0x04, 0x33), "4": (0x05, 0x34),
    "5": (0x06, 0x35), "6": (0x07, 0x36), "7": (0x08, 0x37),
}
EXTENDED = {"pgup", "pgdn"}     # without this mark they are number pad keys
HOTKEYS = {"F1": 0x70, "F2": 0x71, "F3": 0x72, "F6": 0x75}


def setup():
    """Use real pixels on scaled displays, and 1 ms sleeps."""
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        user32.SetProcessDPIAware()
    winmm.timeBeginPeriod(1)


def single_instance():
    """Keep the returned handle. None means another copy is already open."""
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(None, False, "DiamondBeeMacroSingleInstance")
    return None if ctypes.get_last_error() == 183 else handle


def _exe_name(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    # 0x1000 = PROCESS_QUERY_LIMITED_INFORMATION: enough for the name, not for memory
    proc = kernel32.OpenProcess(0x1000, False, pid.value)
    if not proc:
        return ""
    try:
        size = wt.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        ok = kernel32.QueryFullProcessImageNameW(proc, 0, buf, ctypes.byref(size))
        return os.path.basename(buf.value).lower() if ok else ""
    finally:
        kernel32.CloseHandle(proc)


def client_rect(hwnd):
    r, p = wt.RECT(), wt.POINT(0, 0)
    if not user32.GetClientRect(hwnd, ctypes.byref(r)):
        return None
    if not user32.ClientToScreen(hwnd, ctypes.byref(p)):
        return None
    return p.x, p.y, r.right, r.bottom


def find_window(exe=ROBLOX_EXE):
    found = []

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd) and _exe_name(hwnd) == exe:
            rect = client_rect(hwnd)
            area = rect[2] * rect[3] if rect else 0
            if area > 0 or user32.IsIconic(hwnd):
                found.append((area, hwnd))
        return True

    user32.EnumWindows(ENUMPROC(visit), 0)
    return max(found)[1] if found else None


def cursor():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def is_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def _send(kind, **kw):
    inp = INPUT(type=kind)
    target = inp.u.ki if kind == 1 else inp.u.mi
    for k, v in kw.items():
        setattr(target, k, v)
    if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
        raise OSError("Windows refused the input. If Roblox runs as administrator, "
                      "run Diamond Bee as administrator too.")


def send_key(name, down):
    scan, _ = KEYS[name]
    _send(1, wScan=scan, dwFlags=0x0008 | (0 if down else 0x0002) | (0x0001 if name in EXTENDED else 0))


def send_text(text):
    """Type into a text box. Sent as characters without keys, so a game that is not in a box ignores it."""
    for char in text:
        for up in (0, 0x0002):
            _send(1, wScan=ord(char), dwFlags=0x0004 | up)


def send_wheel(notches):
    """Turn the mouse wheel. Below zero scrolls down."""
    _send(0, mouseData=(120 * notches) & 0xFFFFFFFF, dwFlags=0x0800)


def send_mouse(down):
    _send(0, dwFlags=0x0002 if down else 0x0004)


class Frame:
    """A top-down BGRA picture."""

    def __init__(self, w, h, data):
        self.w, self.h, self.data = w, h, data

    def px(self, x, y):
        i = (y * self.w + x) * 4
        d = self.data
        return d[i + 2], d[i + 1], d[i]

    def bmp(self):
        """The same pixels with a header a browser can read. Nothing to compress."""
        size = len(self.data)
        return (b"BM" + struct.pack("<IHHI", 54 + size, 0, 0, 54)
                + struct.pack("<IiiHHIIiiII", 40, self.w, -self.h, 1, 32, 0, size, 0, 0, 0, 0)
                + self.data)

    def png(self):
        rows = bytearray()
        for y in range(self.h):
            row = self.data[y * self.w * 4:(y + 1) * self.w * 4]
            rgb = bytearray(self.w * 3)
            rgb[0::3], rgb[1::3], rgb[2::3] = row[2::4], row[1::4], row[0::4]
            rows += b"\0" + rgb

        def chunk(tag, body):
            return (struct.pack(">I", len(body)) + tag + body
                    + struct.pack(">I", zlib.crc32(tag + body)))
        return (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def capture(x, y, w, h, out_w=None, out_h=None):
    """Copy a screen rectangle, optionally shrunk. Returns a Frame, or None."""
    out_w, out_h = out_w or w, out_h or h
    if min(w, h, out_w, out_h) <= 0:
        return None
    screen = user32.GetDC(None)
    if not screen:
        return None
    mem = bmp = old = None
    try:
        mem = gdi32.CreateCompatibleDC(screen)
        head = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=out_w,
                                biHeight=-out_h, biPlanes=1, biBitCount=32)
        bits = ctypes.c_void_p()
        bmp = gdi32.CreateDIBSection(mem, ctypes.byref(head), 0, ctypes.byref(bits), None, 0)
        if not bmp:
            return None
        old = gdi32.SelectObject(mem, bmp)
        gdi32.SetStretchBltMode(mem, 3)
        if not gdi32.StretchBlt(mem, 0, 0, out_w, out_h, screen, x, y, w, h, 0x00CC0020):
            return None
        gdi32.GdiFlush()
        return Frame(out_w, out_h, ctypes.string_at(bits, out_w * out_h * 4))
    finally:
        if old:
            gdi32.SelectObject(mem, old)
        if bmp:
            gdi32.DeleteObject(bmp)
        if mem:
            gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, screen)


class GameIO:
    """What the engine uses to see and control the game."""

    def __init__(self, exe=ROBLOX_EXE):
        self.hwnd, self.exe = None, exe

    now = staticmethod(time.perf_counter)
    clock = staticmethod(time.time)
    sleep = staticmethod(time.sleep)

    def exists(self):
        if self.hwnd and user32.IsWindow(self.hwnd):
            return True
        self.hwnd = find_window(self.exe)
        return self.hwnd is not None

    def ready(self):
        return self.exists() and user32.GetForegroundWindow() == self.hwnd

    def focus(self):
        if self.exists():
            if user32.IsIconic(self.hwnd):
                user32.ShowWindow(self.hwnd, 9)
            user32.SetForegroundWindow(self.hwnd)

    def rect(self):
        r = client_rect(self.hwnd) if self.exists() else None
        return r if r and r[2] > 0 and r[3] > 0 else None

    def key(self, name, down):
        send_key(name, down)

    def text(self, text):
        send_text(text)

    def mouse(self, down):
        send_mouse(down)

    def aim(self):
        r = self.rect()
        if r:
            user32.SetCursorPos(r[0] + r[2] // 2, r[1] + r[3] // 2)

    def point(self, fx, fy):
        """Put the mouse on a spot given as fractions of the window."""
        r = self.rect()
        if r:
            user32.SetCursorPos(r[0] + int(fx * r[2]), r[1] + int(fy * r[3]))
            for dx in (1, -1):          # the game notices a mouse only when it moves
                _send(0, dx=dx, dwFlags=0x0001)

    def wheel(self, notches):
        send_wheel(notches)

    def region(self, x0, y0, x1, y1):
        """Part of the game window at double size, which makes small text readable."""
        r = self.rect()
        if not r:
            return None
        left, top = int(x0 * r[2]), int(y0 * r[3])
        w, h = int(x1 * r[2]) - left, int(y1 * r[3]) - top
        grow = 2 if max(w, h) <= 2000 else 1
        return capture(r[0] + left, r[1] + top, w, h, w * grow, h * grow)

    def patch(self, fx, fy, share=0.03):
        """A small picture around a spot, as a flat list of colour values."""
        r = self.rect()
        if not r:
            return None
        side = max(8, int(share * r[3]))
        f = capture(r[0] + int(fx * r[2]) - side // 2, r[1] + int(fy * r[3]) - side // 2,
                    side, side, 8, 8)
        return [c for y in range(8) for x in range(8) for c in f.px(x, y)] if f else None

    def frame(self, out_w=None):
        r = self.rect()
        if not r:
            return None
        if not out_w or out_w >= r[2]:
            return capture(*r)
        return capture(*r, out_w, max(1, r[3] * out_w // r[2]))

    def size(self):
        """Width and height of the game's picture, or None."""
        r = self.rect()
        return (r[2], r[3]) if r else None

    def crop(self, x, y, w, h):
        """Part of the game window, point for point."""
        r = self.rect()
        return capture(r[0] + x, r[1] + y, w, h) if r else None

    def open_url(self, url):
        os.startfile(url)
