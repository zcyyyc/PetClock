"""Windows user activity & workstation lock-screen monitor."""

from __future__ import annotations

import ctypes
import sys
from typing import Protocol


class ActivityMonitor(Protocol):
    """Interface for querying user inactivity and screen-lock state."""

    def idle_seconds(self) -> float: ...

    def is_screen_locked(self) -> bool: ...


if sys.platform == "win32":
    import ctypes.wintypes as wt

    class _LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]

    _DESKTOP_READOBJECTS = 0x0001
    _UOI_NAME = 2


class WindowsActivityMonitor:
    """Queries Windows keyboard/mouse idle duration and desktop lock status."""

    def __init__(self) -> None:
        self._ready = False
        if sys.platform != "win32":
            return
        try:
            self._user32 = ctypes.WinDLL("user32", use_last_error=True)
            self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            self._kernel32.GetTickCount64.argtypes = []
            self._kernel32.GetTickCount64.restype = ctypes.c_uint64

            self._user32.GetLastInputInfo.argtypes = [ctypes.POINTER(_LASTINPUTINFO)]
            self._user32.GetLastInputInfo.restype = wt.BOOL

            self._user32.OpenInputDesktop.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
            self._user32.OpenInputDesktop.restype = wt.HANDLE

            self._user32.CloseDesktop.argtypes = [wt.HANDLE]
            self._user32.CloseDesktop.restype = wt.BOOL

            self._user32.GetUserObjectInformationW.argtypes = [
                wt.HANDLE,
                ctypes.c_int,
                wt.LPVOID,
                wt.DWORD,
                ctypes.POINTER(wt.DWORD),
            ]
            self._user32.GetUserObjectInformationW.restype = wt.BOOL
            self._ready = True
        except Exception:
            self._ready = False

    def idle_seconds(self) -> float:
        """Seconds elapsed since the last keyboard or mouse input (32-bit wrap-safe)."""
        if not self._ready:
            return 0.0
        try:
            lii = _LASTINPUTINFO(cbSize=ctypes.sizeof(_LASTINPUTINFO))
            if not self._user32.GetLastInputInfo(ctypes.byref(lii)):
                return 0.0
            now32 = self._kernel32.GetTickCount64() & 0xFFFFFFFF
            elapsed_ms = (now32 - (lii.dwTime & 0xFFFFFFFF)) & 0xFFFFFFFF
            return elapsed_ms / 1000.0
        except Exception:
            return 0.0

    def is_screen_locked(self) -> bool:
        """Return True if the interactive input desktop is locked / not Default."""
        if not self._ready:
            return False
        hdesk = None
        try:
            hdesk = self._user32.OpenInputDesktop(0, False, _DESKTOP_READOBJECTS)
            if not hdesk:
                return True
            buf = ctypes.create_unicode_buffer(128)
            needed = wt.DWORD(0)
            if not self._user32.GetUserObjectInformationW(
                hdesk,
                _UOI_NAME,
                buf,
                ctypes.sizeof(buf),
                ctypes.byref(needed),
            ):
                return False
            return buf.value.strip().lower() != "default"
        except Exception:
            return False
        finally:
            if hdesk:
                try:
                    self._user32.CloseDesktop(hdesk)
                except Exception:
                    pass
