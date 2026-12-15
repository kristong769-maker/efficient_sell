"""Preserve the Windows client area across Tk's minimize/restore sequence."""

import ctypes as ct
from ctypes import wintypes as wt


WM_ERASEBKGND = 0x0014
WM_WINDOWPOSCHANGING = 0x0046
WM_WINDOWPOSCHANGED = 0x0047
WM_NCDESTROY = 0x0082
GA_ROOT = 2
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x80000
DCX_CACHE = 0x0002
SRCCOPY = 0x00CC0020
MAX_PIXELS = 16 * 1024 * 1024

user = ct.WinDLL("user32")
gdi = ct.WinDLL("gdi32")
controls = ct.WinDLL("comctl32")

# Use pointer-width handles, including the device context passed in WPARAM.
MESSAGE = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
SUBCLASS_PROC = ct.WINFUNCTYPE(ct.c_ssize_t, *MESSAGE, ct.c_size_t, ct.c_size_t)
controls.SetWindowSubclass.argtypes = (wt.HWND, SUBCLASS_PROC, ct.c_size_t, ct.c_size_t)
controls.RemoveWindowSubclass.argtypes = (wt.HWND, SUBCLASS_PROC, ct.c_size_t)
controls.DefSubclassProc.argtypes = MESSAGE
controls.DefSubclassProc.restype = ct.c_ssize_t
user.GetAncestor.argtypes = (wt.HWND, wt.UINT)
user.GetAncestor.restype = wt.HWND
user.GetWindowLongW.argtypes = (wt.HWND, ct.c_int)
user.IsIconic.argtypes = (wt.HWND,)
user.GetClientRect.argtypes = (wt.HWND, ct.POINTER(wt.RECT))
user.GetDCEx.argtypes = (wt.HWND, wt.HRGN, wt.DWORD)
user.GetDCEx.restype = wt.HDC
user.ReleaseDC.argtypes = (wt.HWND, wt.HDC)
gdi.CreateCompatibleDC.argtypes = (wt.HDC,)
gdi.CreateCompatibleDC.restype = wt.HDC
gdi.CreateCompatibleBitmap.argtypes = (wt.HDC, ct.c_int, ct.c_int)
gdi.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi.SelectObject.argtypes = (wt.HDC, wt.HANDLE)
gdi.SelectObject.restype = wt.HANDLE
gdi.BitBlt.argtypes = (wt.HDC, ct.c_int, ct.c_int, ct.c_int, ct.c_int, wt.HDC, ct.c_int, ct.c_int, wt.DWORD)
gdi.DeleteDC.argtypes = (wt.HDC,)
gdi.DeleteObject.argtypes = (wt.HANDLE,)


def client_size(hwnd):
    rect = wt.RECT()
    if not user.GetClientRect(hwnd, ct.byref(rect)):
        return 0, 0
    return rect.right, rect.bottom


class RestoreBuffer:
    """One in-memory frame, copied only at the two edges of minimization."""

    def __init__(self):
        self.dc = self.bitmap = self.previous = None
        self.size = None
        self.callback = SUBCLASS_PROC(self.handle_message)

    def release(self):
        if self.previous:
            gdi.SelectObject(self.dc, self.previous)
        if self.dc:
            gdi.DeleteDC(self.dc)
        if self.bitmap:
            gdi.DeleteObject(self.bitmap)
        self.dc = self.bitmap = self.previous = None
        self.size = None

    def capture(self, hwnd):
        width, height = client_size(hwnd)
        if min(width, height) <= 0 or width * height > MAX_PIXELS:
            return
        # The layered wrapper's own redirected client surface includes its
        # children, even if another window covers part of EasySell.
        source = user.GetDCEx(hwnd, None, DCX_CACHE)
        if not source:
            return
        try:
            self.dc = gdi.CreateCompatibleDC(source)
            if not self.dc:
                return
            self.bitmap = gdi.CreateCompatibleBitmap(source, width, height)
            if not self.bitmap:
                return
            self.previous = gdi.SelectObject(self.dc, self.bitmap)
            if self.previous and gdi.BitBlt(self.dc, 0, 0, width, height, source, 0, 0, SRCCOPY):
                self.size = (width, height)
        finally:
            user.ReleaseDC(hwnd, source)
            if not self.size:
                self.release()

    def handle_message(self, hwnd, message, wp, lp, subclass_id, _data):
        try:
            if message == WM_WINDOWPOSCHANGING and not self.size and user.IsIconic(hwnd):
                # At <Unmap> the wrapper's client area is already empty.
                self.capture(hwnd)
            elif message == WM_ERASEBKGND and self.size and not user.IsIconic(hwnd):
                # Seed the first paint before Tk remaps the individual controls.
                # Never stretch stale pixels across a DPI or monitor change.
                if client_size(hwnd) == self.size and gdi.BitBlt(wp, 0, 0, *self.size, self.dc, 0, 0, SRCCOPY):
                    self.release()
                    return 1
            elif message == WM_WINDOWPOSCHANGED and self.size and not user.IsIconic(hwnd):
                self.release()
            elif message == WM_NCDESTROY:
                controls.RemoveWindowSubclass(hwnd, self.callback, subclass_id)
                self.release()
        except (OSError, ct.ArgumentError):
            self.release()
        return controls.DefSubclassProc(hwnd, message, wp, lp)


def install(root):
    hwnd = user.GetAncestor(root.winfo_id(), GA_ROOT)
    if not hwnd or not user.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_LAYERED:
        return
    buffer = RestoreBuffer()
    if controls.SetWindowSubclass(hwnd, buffer.callback, 1, 0):
        # Native subclass callbacks must stay alive until the HWND is destroyed.
        root._restore_buffer = buffer
