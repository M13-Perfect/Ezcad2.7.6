from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from ezcad_auto_layout.models import FileType, LayoutMatch


_KEYEVENTF_KEYUP = 0x0002
_VK_CONTROL = 0x11
_VK_RETURN = 0x0D
_VK_BY_NAME = {
    "ctrl": _VK_CONTROL,
    "control": _VK_CONTROL,
    "enter": _VK_RETURN,
    "b": 0x42,
    "v": 0x56,
    "w": 0x57,
}

_CF_UNICODETEXT = 13
_GMEM_MOVEABLE = 0x0002
_SW_RESTORE = 9
_SW_SHOWNORMAL = 1
_SHELL_EXECUTE_SUCCESS_THRESHOLD = 32
_WINDOW_TITLE_BUFFER_LENGTH = 512
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_PROCESS_IMAGE_BUFFER_LENGTH = 32768


@dataclass(frozen=True)
class ImportAction:
    file_path: str
    file_type: FileType
    hotkey: tuple[str, str]


def hotkey_for_file_type(file_type: FileType) -> tuple[str, str]:
    if file_type is FileType.BITMAP:
        return ("ctrl", "w")
    if file_type is FileType.VECTOR:
        return ("ctrl", "b")
    raise ValueError(f"unsupported file type: {file_type}")


def build_import_actions(matches: list[LayoutMatch]) -> list[ImportAction]:
    actions = []
    for match in matches:
        if match.is_blocked:
            continue
        file_type = match.material.file_type
        actions.append(
            ImportAction(
                file_path=match.material.path,
                file_type=file_type,
                hotkey=hotkey_for_file_type(file_type),
            )
        )
    return actions


def _is_ezcad_window_title(title: str) -> bool:
    normalized = title.casefold()
    return "ezcad" in normalized and "auto layout" not in normalized


class EzcadAutomation:
    def __init__(self, ezcad_exe: str, startup_timeout: float = 20.0, poll_interval: float = 0.25):
        self.ezcad_exe = ezcad_exe
        self.startup_timeout = startup_timeout
        self.poll_interval = poll_interval

    def find_ezcad_window(self) -> int | None:
        # Customized EZCAD builds often rename the window title, so match by
        # the owning process executable first and fall back to the title.
        user32 = ctypes.windll.user32
        target_exe = Path(self.ezcad_exe).name.casefold()
        process_matches: list[int] = []
        title_matches: list[int] = []
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            wintypes.BOOL,
            wintypes.HWND,
            wintypes.LPARAM,
        )

        def enum_window(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True

            title = ctypes.create_unicode_buffer(_WINDOW_TITLE_BUFFER_LENGTH)
            user32.GetWindowTextW(hwnd, title, len(title))
            if "auto layout" in title.value.casefold():
                return True
            image_name = Path(self._window_process_image(hwnd)).name.casefold()
            if target_exe and image_name == target_exe:
                process_matches.append(hwnd)
                return False
            if _is_ezcad_window_title(title.value):
                title_matches.append(hwnd)
            return True

        callback = callback_type(enum_window)
        user32.EnumWindows(callback, 0)
        if process_matches:
            return process_matches[0]
        if title_matches:
            return title_matches[0]
        return None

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
        if self.find_ezcad_window() is not None:
            self.focus_ezcad_window()
            return

        exe_path = Path(self.ezcad_exe)
        if not exe_path.exists():
            raise FileNotFoundError(self.ezcad_exe)
        self._start_ezcad_process(exe_path)

        deadline = time.monotonic() + self.startup_timeout
        while time.monotonic() <= deadline:
            if self.find_ezcad_window() is not None:
                self.focus_ezcad_window()
                return
            time.sleep(self.poll_interval)
        raise RuntimeError("EZCAD window not found after startup")

    def _start_ezcad_process(self, exe_path: Path) -> None:
        shell32 = ctypes.windll.shell32
        result = shell32.ShellExecuteW(
            None,
            "open",
            str(exe_path),
            None,
            str(exe_path.parent),
            _SW_SHOWNORMAL,
        )
        if result <= _SHELL_EXECUTE_SUCCESS_THRESHOLD:
            raise OSError(f"Failed to start EZCAD: ShellExecuteW returned {result}")

    def import_files(self, actions: list[ImportAction]) -> None:
        for action in actions:
            self.focus_ezcad_window()
            self._send_hotkey(action.hotkey)
            time.sleep(0.5)
            self._paste_file_path_and_confirm(action.file_path)
            time.sleep(0.5)

    def _send_hotkey(self, hotkey: tuple[str, str]) -> None:
        user32 = ctypes.windll.user32
        modifier_vk = self._virtual_key(hotkey[0])
        key_vk = self._virtual_key(hotkey[1])

        user32.keybd_event(modifier_vk, 0, 0, 0)
        user32.keybd_event(key_vk, 0, 0, 0)
        user32.keybd_event(key_vk, 0, _KEYEVENTF_KEYUP, 0)
        user32.keybd_event(modifier_vk, 0, _KEYEVENTF_KEYUP, 0)

    def _paste_file_path_and_confirm(self, file_path: str) -> None:
        self._set_clipboard_text(file_path)
        self._send_hotkey(("ctrl", "v"))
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
    def _virtual_key(key_name: str) -> int:
        normalized = key_name.strip().lower()
        try:
            return _VK_BY_NAME[normalized]
        except KeyError as exc:
            raise ValueError(f"unsupported key: {key_name}") from exc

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
