from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from ezcad_auto_layout.models import FileType, LayoutMatch


_KEYEVENTF_KEYUP = 0x0002
_VK_RETURN = 0x0D
_NAMED_KEYS = {
    "ctrl": 0x11,
    "control": 0x11,
    "shift": 0x10,
    "alt": 0x12,
    "menu": 0x12,
    "win": 0x5B,
    "enter": _VK_RETURN,
    "return": _VK_RETURN,
    "space": 0x20,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
}

_CF_UNICODETEXT = 13
_GMEM_MOVEABLE = 0x0002
_SW_RESTORE = 9
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_PROCESS_IMAGE_BUFFER_LENGTH = 32768


class EngravingWindowNotFound(RuntimeError):
    """Raised when the engraving software window is not open.

    Carries the configured executable path so the GUI can tell the operator
    exactly which program to open by hand instead of silently launching it.
    """

    def __init__(self, exe_path: str) -> None:
        self.exe_path = exe_path
        super().__init__(f"engraving window not found: {exe_path}")


@dataclass(frozen=True)
class ImportAction:
    file_path: str
    file_type: FileType
    hotkey: str


def parse_hotkey(hotkey: str) -> list[int]:
    """Turn a string like ``"ctrl+b"`` into the virtual-key codes to press.

    Raises ValueError if any part is not a recognised key, so the settings UI
    can reject a bad shortcut before it is saved.
    """
    parts = [part.strip() for part in hotkey.split("+") if part.strip()]
    if not parts:
        raise ValueError("快捷键不能为空")
    return [_virtual_key(part) for part in parts]


def hotkey_for_file_type(
    file_type: FileType, vector_hotkey: str, bitmap_hotkey: str
) -> str:
    if file_type is FileType.BITMAP:
        return bitmap_hotkey
    if file_type is FileType.VECTOR:
        return vector_hotkey
    raise ValueError(f"unsupported file type: {file_type}")


def build_import_actions(
    matches: list[LayoutMatch], vector_hotkey: str, bitmap_hotkey: str
) -> list[ImportAction]:
    actions = []
    for match in matches:
        if match.is_blocked:
            continue
        file_type = match.material.file_type
        actions.append(
            ImportAction(
                file_path=match.material.path,
                file_type=file_type,
                hotkey=hotkey_for_file_type(file_type, vector_hotkey, bitmap_hotkey),
            )
        )
    return actions


def _virtual_key(key_name: str) -> int:
    name = key_name.strip().lower()
    if name in _NAMED_KEYS:
        return _NAMED_KEYS[name]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    if name.startswith("f") and name[1:].isdigit():
        number = int(name[1:])
        if 1 <= number <= 12:
            return 0x70 + (number - 1)
    raise ValueError(f"unsupported key: {key_name}")


class EzcadAutomation:
    def __init__(self, ezcad_exe: str):
        self.ezcad_exe = ezcad_exe

    def find_ezcad_window(self) -> int | None:
        """First visible top-level window owned by the configured engraving exe.

        Matching is by process executable only. Window-title text is ignored on
        purpose: a loose "ezcad" title match also caught unrelated windows (for
        example a file manager showing the ``Ezcad2.7.6`` project folder), which
        would defeat the not-running prompt and could send keystrokes to the
        wrong window.
        """
        target_exe = Path(self.ezcad_exe).name.casefold()
        if not target_exe:
            return None
        user32 = ctypes.windll.user32
        found: list[int] = []
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            wintypes.BOOL,
            wintypes.HWND,
            wintypes.LPARAM,
        )

        def enum_window(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            image_name = Path(self._window_process_image(hwnd)).name.casefold()
            if image_name == target_exe:
                found.append(hwnd)
                return False
            return True

        callback = callback_type(enum_window)
        user32.EnumWindows(callback, 0)
        return found[0] if found else None

    def _window_process_image(self, hwnd: int) -> str:
        """Full executable path of the process owning hwnd, or "" if unavailable."""
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""
            handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if not handle:
                return ""
            try:
                buffer = ctypes.create_unicode_buffer(_PROCESS_IMAGE_BUFFER_LENGTH)
                size = wintypes.DWORD(len(buffer))
                if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                    return ""
                return buffer.value
            finally:
                kernel32.CloseHandle(handle)
        except (AttributeError, OSError, ValueError, ctypes.ArgumentError):
            return ""

    def focus_ezcad_window(self) -> None:
        hwnd = self.find_ezcad_window()
        if hwnd is None:
            raise RuntimeError("EZCAD window not found")

        user32 = ctypes.windll.user32
        user32.ShowWindow(hwnd, _SW_RESTORE)
        if not user32.SetForegroundWindow(hwnd):
            raise RuntimeError("Failed to activate EZCAD window")

    def ensure_started(self) -> None:
        # Never auto-launch the engraving software: a second instance can clash
        # with the one already running. If no window is open, signal the GUI to
        # ask the operator to open it by hand.
        if self.find_ezcad_window() is None:
            raise EngravingWindowNotFound(self.ezcad_exe)
        self.focus_ezcad_window()

    def import_files(self, actions: list[ImportAction]) -> None:
        for action in actions:
            self.focus_ezcad_window()
            self._send_hotkey(action.hotkey)
            time.sleep(0.5)
            self._paste_file_path_and_confirm(action.file_path)
            time.sleep(0.5)

    def _send_hotkey(self, hotkey: str) -> None:
        # Press every key in order (modifiers first, main key last), then
        # release in reverse — the standard chord sequence.
        user32 = ctypes.windll.user32
        virtual_keys = parse_hotkey(hotkey)
        for vk in virtual_keys:
            user32.keybd_event(vk, 0, 0, 0)
        for vk in reversed(virtual_keys):
            user32.keybd_event(vk, 0, _KEYEVENTF_KEYUP, 0)

    def _paste_file_path_and_confirm(self, file_path: str) -> None:
        self._set_clipboard_text(file_path)
        self._send_hotkey("ctrl+v")
        time.sleep(0.1)
        user32 = ctypes.windll.user32
        user32.keybd_event(_VK_RETURN, 0, 0, 0)
        user32.keybd_event(_VK_RETURN, 0, _KEYEVENTF_KEYUP, 0)

    def _set_clipboard_text(self, text: str) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._configure_clipboard_api(user32, kernel32)

        encoded = text.encode("utf-16-le") + b"\x00\x00"
        handle = kernel32.GlobalAlloc(_GMEM_MOVEABLE, len(encoded))
        if not handle:
            raise OSError("GlobalAlloc failed")

        locked = kernel32.GlobalLock(handle)
        if not locked:
            kernel32.GlobalFree(handle)
            raise OSError("GlobalLock failed")

        ctypes.memmove(locked, encoded, len(encoded))
        kernel32.GlobalUnlock(handle)

        if not user32.OpenClipboard(None):
            kernel32.GlobalFree(handle)
            raise OSError("OpenClipboard failed")

        try:
            if not user32.EmptyClipboard():
                raise OSError("EmptyClipboard failed")
            if not user32.SetClipboardData(_CF_UNICODETEXT, handle):
                raise OSError("SetClipboardData failed")
            handle = None
        finally:
            user32.CloseClipboard()
            if handle:
                kernel32.GlobalFree(handle)

    @staticmethod
    def _configure_clipboard_api(user32: ctypes.WinDLL, kernel32: ctypes.WinDLL) -> None:
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = wintypes.LPVOID
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalUnlock.restype = wintypes.BOOL
        kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalFree.restype = wintypes.HGLOBAL

        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.EmptyClipboard.argtypes = []
        user32.EmptyClipboard.restype = wintypes.BOOL
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE
        user32.CloseClipboard.argtypes = []
        user32.CloseClipboard.restype = wintypes.BOOL
