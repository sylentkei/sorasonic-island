"""Windows-spezifisches: Vollbild erkennen, Fenster oben halten, Autostart."""
from __future__ import annotations

import ctypes
import sys
import winreg
from ctypes import wintypes

user32 = ctypes.windll.user32

_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def foreground_is_fullscreen(own_hwnd: int) -> bool:
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd == own_hwnd:
        return False
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    if buf.value in _SHELL_CLASSES:
        return False
    # nur relevant, wenn auf demselben Bildschirm wie das Island
    mon = user32.MonitorFromWindow(hwnd, 2)
    if mon != user32.MonitorFromWindow(own_hwnd, 2):
        return False
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    info = _MONITORINFO()
    info.cbSize = ctypes.sizeof(_MONITORINFO)
    user32.GetMonitorInfoW(mon, ctypes.byref(info))
    m = info.rcMonitor
    return rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom


def really_visible(hwnd: int) -> bool:
    """Sichtbar laut Windows (Qt merkt nicht, wenn ein anderes Programm das Fenster versteckt)."""
    return bool(user32.IsWindowVisible(hwnd))


def show_no_activate(hwnd: int) -> None:
    user32.ShowWindow(hwnd, 4)    # SW_SHOWNOACTIVATE


def keep_on_top(hwnd: int) -> None:
    # HWND_TOPMOST, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
    user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0010)


def place_below(hwnd: int, above: int) -> None:
    """hwnd direkt unter das Fenster `above` legen (beide topmost) – SWP_NOMOVE|NOSIZE|NOACTIVATE."""
    user32.SetWindowPos(hwnd, above, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0010)


class _APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uCallbackMessage", wintypes.UINT),
                ("uEdge", wintypes.UINT), ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]


_shell32 = ctypes.windll.shell32
_shell32.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(_APPBARDATA)]
_shell32.SHAppBarMessage.restype = ctypes.c_size_t
ABM_NEW, ABM_REMOVE, ABM_QUERYPOS, ABM_SETPOS = 0, 1, 2, 3
ABE_TOP = 1
ABN_POSCHANGED = 1
APPBAR_CALLBACK = 0x0400 + 0x1A1   # WM_USER + x
# Windows schickt das an alle Fenster, wenn der Explorer (Taskleiste) neu startet – AppBars sind dann weg
TASKBAR_CREATED = ctypes.windll.user32.RegisterWindowMessageW("TaskbarCreated")


class AppBar:
    """Reserviert oben einen Streifen wie die Taskleiste – maximierte Fenster beginnen darunter."""

    def __init__(self) -> None:
        self.hwnd = 0
        self.height = 0

    @property
    def active(self) -> bool:
        return bool(self.hwnd)

    def _data(self) -> _APPBARDATA:
        abd = _APPBARDATA()
        abd.cbSize = ctypes.sizeof(_APPBARDATA)
        abd.hWnd = self.hwnd
        abd.uCallbackMessage = APPBAR_CALLBACK
        abd.uEdge = ABE_TOP
        return abd

    def set(self, hwnd: int, height_px: int) -> None:
        if self.hwnd and self.hwnd != hwnd:
            self.remove()
        if not self.hwnd:
            self.hwnd = hwnd
            if not _shell32.SHAppBarMessage(ABM_NEW, ctypes.byref(self._data())):
                self.hwnd = 0
                return
        self.height = height_px
        self.reposition()

    def reposition(self) -> None:
        if not self.hwnd:
            return
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        user32.GetMonitorInfoW(user32.MonitorFromWindow(self.hwnd, 2), ctypes.byref(info))
        abd = self._data()
        m = info.rcMonitor
        abd.rc = wintypes.RECT(m.left, m.top, m.right, m.top + self.height)
        _shell32.SHAppBarMessage(ABM_QUERYPOS, ctypes.byref(abd))
        abd.rc.bottom = abd.rc.top + self.height   # Windows darf top verschieben (z.B. Taskleiste oben)
        _shell32.SHAppBarMessage(ABM_SETPOS, ctypes.byref(abd))

    def remove(self) -> None:
        if self.hwnd:
            _shell32.SHAppBarMessage(ABM_REMOVE, ctypes.byref(self._data()))
            self.hwnd = 0

    def holds_space(self) -> bool:
        """Hält Windows den Platz wirklich frei? (Der Explorer verwirft AppBars z. B. beim Hochfahren.)"""
        if not self.hwnd or not self.height:
            return False
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        if not user32.GetMonitorInfoW(user32.MonitorFromWindow(self.hwnd, 2), ctypes.byref(info)):
            return True          # im Zweifel nichts anfassen
        return info.rcWork.top - info.rcMonitor.top >= self.height - 2


_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "Island"


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, _RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool, command: str) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(k, _RUN_NAME)
            except OSError:
                pass
