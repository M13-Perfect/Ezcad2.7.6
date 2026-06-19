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

# Moving the file-open dialog off the visible desktop ("无感导入").
_SWP_NOSIZE = 0x0001
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_OFFSCREEN_XY = -32000  # the same far-offscreen slot Windows uses for minimized windows
_DIALOG_WAIT_SECONDS = 1.5

# EZCAD「变换」(Ctrl+T) 对话框 —— 用于"导入后自动居中"。控件 ID 来自真机探测
# (EzCad2.7.6 定制版,见 tools/inspect_transform_dialog.py)。该对话框是分页的,
# 只有当前激活标签页的控件可见,所以按【控件ID + 可见】来定位。
_WM_COMMAND = 0x0111
_WM_CLOSE = 0x0010
_WM_SETTEXT = 0x000C
_BM_CLICK = 0x00F5
_BM_GETCHECK = 0x00F0
_BST_CHECKED = 1
_MF_BYPOSITION = 0x0400
_TRANSFORM_MOVE_TAB_ID = 1128   # 对话框级"移动"标签 radio
_TRANSFORM_X_EDIT_ID = 1066     # 位置 X 输入框
_TRANSFORM_Y_EDIT_ID = 1081     # 位置 Y 输入框
_TRANSFORM_APPLY_ID = 1105      # 「应用(A)」按钮
_TRANSFORM_RELATIVE_ID = 1448   # 「相对位置」复选框
_TRANSFORM_WAIT_SECONDS = 1.5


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
        if not match.is_importable:  # only unsupported types are skipped; a missing rule still imports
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
        # Only un-minimize. Do NOT SW_RESTORE a maximized (or normal) window —
        # SW_RESTORE un-maximizes EZCAD back to its smaller "restored" size,
        # which is exactly the window-shrink the operator complained about. For
        # a seamless import we leave a visible window's size/state untouched.
        if user32.IsIconic(hwnd):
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

    def import_files(self, actions: list[ImportAction], auto_center: bool = False) -> None:
        for action in actions:
            self.focus_ezcad_window()
            before = self._snapshot_windows()
            self._send_hotkey(action.hotkey)
            # Hide EZCAD's Open dialog off-screen before it lingers, then feed it
            # the path as usual — the operator never sees the file picker.
            self._suppress_open_dialog(before)
            self._paste_file_path_and_confirm(action.file_path)
            time.sleep(0.5)
            if auto_center:
                # The just-imported object is selected; drop it on the field
                # origin (居中) the same way the operator does it by hand.
                self.center_selected_at_origin()
                time.sleep(0.2)

    def _snapshot_windows(self) -> set[int]:
        """Handles of the currently visible top-level windows, for diffing.

        Taken just before the import hotkey so the newly-spawned Open dialog can
        be told apart from everything already on screen.
        """
        user32 = ctypes.windll.user32
        handles: set[int] = set()
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            wintypes.BOOL,
            wintypes.HWND,
            wintypes.LPARAM,
        )

        def enum_window(hwnd: int, _lparam: int) -> bool:
            if user32.IsWindowVisible(hwnd):
                handles.add(int(hwnd))
            return True

        callback = callback_type(enum_window)
        user32.EnumWindows(callback, 0)
        return handles

    def _suppress_open_dialog(self, before: set[int]) -> None:
        """Move EZCAD's file-open dialog off the visible desktop ("无感导入").

        Importing via the hotkey makes EZCAD pop a standard Open dialog; we can't
        skip it (it is how EZCAD takes the path) but we can shove it off-screen
        the instant it appears. It stays the active window, so the subsequent
        clipboard-paste + Enter still land in it — the operator just never sees
        it. Best-effort: if no matching dialog shows up within the timeout, we
        fall back to a short wait and import proceeds exactly as before.
        """
        target_exe = Path(self.ezcad_exe).name.casefold()
        deadline = time.monotonic() + _DIALOG_WAIT_SECONDS
        while time.monotonic() < deadline:
            for hwnd in self._snapshot_windows() - before:
                try:
                    image = Path(self._window_process_image(hwnd)).name.casefold()
                except (OSError, ValueError, ctypes.ArgumentError):
                    continue
                if image == target_exe:
                    self._move_window_offscreen(hwnd)
                    time.sleep(0.15)  # let the dialog settle before typing into it
                    return
            time.sleep(0.02)
        time.sleep(0.5)  # dialog never detected; give EZCAD the original grace period

    def _move_window_offscreen(self, hwnd: int) -> None:
        user32 = ctypes.windll.user32
        user32.SetWindowPos(
            hwnd,
            0,
            _OFFSCREEN_XY,
            _OFFSCREEN_XY,
            0,
            0,
            _SWP_NOSIZE | _SWP_NOZORDER | _SWP_NOACTIVATE,
        )

    # ----- 导入后自动居中(驱动「变换」对话框) -----------------------
    def center_selected_at_origin(self) -> bool:
        """把当前选中的对象放到场地原点 (0,0) 即居中。

        通过窗口消息驱动 EZCAD 的「变换(Ctrl+T)」对话框:确保「相对位置」关闭,
        位置 X/Y 填 0,点「应用」。尽力而为——定位不到对话框/控件时返回 False
        且不抛异常,绝不让它拖垮导入本身。
        """
        try:
            return self._center_via_transform_dialog()
        except (OSError, ValueError, ctypes.ArgumentError):
            return False

    def _center_via_transform_dialog(self) -> bool:
        user32 = ctypes.windll.user32
        self._configure_transform_api(user32)
        dialog = self._find_transform_dialog()
        if dialog is None:
            self._open_transform_dialog()
            dialog = self._wait_for_transform_dialog()
        if dialog is None:
            return False
        move_tab = user32.GetDlgItem(dialog, _TRANSFORM_MOVE_TAB_ID)
        if move_tab:
            user32.SendMessageW(move_tab, _BM_CLICK, 0, 0)  # 切到「移动」标签
            time.sleep(0.1)
        x_edit = self._visible_descendant_by_id(dialog, _TRANSFORM_X_EDIT_ID)
        y_edit = self._visible_descendant_by_id(dialog, _TRANSFORM_Y_EDIT_ID)
        apply_button = self._visible_descendant_by_id(dialog, _TRANSFORM_APPLY_ID)
        relative = self._visible_descendant_by_id(dialog, _TRANSFORM_RELATIVE_ID)
        if not (x_edit and y_edit and apply_button):
            return False
        if relative and user32.SendMessageW(relative, _BM_GETCHECK, 0, 0) == _BST_CHECKED:
            user32.SendMessageW(relative, _BM_CLICK, 0, 0)  # 关掉「相对位置」→ 绝对(0,0)
        self._set_window_text(x_edit, "0")
        self._set_window_text(y_edit, "0")
        user32.SendMessageW(apply_button, _BM_CLICK, 0, 0)
        # Close the 变换 panel so it never lingers and gets mistaken for the main
        # window on the next import; it re-opens cheaply when next needed.
        user32.PostMessageW(dialog, _WM_CLOSE, 0, 0)
        return True

    @staticmethod
    def _configure_transform_api(user32: ctypes.WinDLL) -> None:
        user32.SendMessageW.restype = wintypes.LPARAM
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.GetDlgItem.restype = wintypes.HWND
        user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

    def _find_transform_dialog(self) -> int | None:
        target_exe = Path(self.ezcad_exe).name.casefold()
        user32 = ctypes.windll.user32
        found: list[int] = []
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
        )

        def enum_window(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            if "变换" in self._window_text(hwnd):
                image = Path(self._window_process_image(hwnd)).name.casefold()
                if not target_exe or image == target_exe:
                    found.append(hwnd)
                    return False
            return True

        callback = callback_type(enum_window)
        user32.EnumWindows(callback, 0)
        return found[0] if found else None

    def _wait_for_transform_dialog(self, timeout: float = _TRANSFORM_WAIT_SECONDS) -> int | None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            dialog = self._find_transform_dialog()
            if dialog is not None:
                return dialog
            time.sleep(0.05)
        return None

    def _open_transform_dialog(self) -> None:
        main = self.find_ezcad_window()
        if main is None:
            return
        command = self._transform_menu_command(main)
        if command:
            ctypes.windll.user32.PostMessageW(main, _WM_COMMAND, command, 0)
        else:
            # Fallback: focus EZCAD and send the Ctrl+T accelerator.
            self.focus_ezcad_window()
            self._send_hotkey("ctrl+t")

    def _transform_menu_command(self, main_hwnd: int) -> int | None:
        user32 = ctypes.windll.user32
        user32.GetMenu.restype = wintypes.HMENU
        user32.GetMenu.argtypes = [wintypes.HWND]
        user32.GetSubMenu.restype = wintypes.HMENU
        user32.GetSubMenu.argtypes = [wintypes.HMENU, ctypes.c_int]
        user32.GetMenuItemID.restype = wintypes.UINT
        user32.GetMenuItemID.argtypes = [wintypes.HMENU, ctypes.c_int]
        user32.GetMenuItemCount.argtypes = [wintypes.HMENU]
        user32.GetMenuItemCount.restype = ctypes.c_int
        user32.GetMenuStringW.argtypes = [
            wintypes.HMENU, wintypes.UINT, wintypes.LPWSTR, ctypes.c_int, wintypes.UINT
        ]
        user32.GetMenuStringW.restype = ctypes.c_int

        def walk(hmenu: int) -> int | None:
            if not hmenu:
                return None
            for index in range(user32.GetMenuItemCount(hmenu)):
                buffer = ctypes.create_unicode_buffer(256)
                user32.GetMenuStringW(hmenu, index, buffer, 256, _MF_BYPOSITION)
                submenu = user32.GetSubMenu(hmenu, index)
                if submenu:
                    result = walk(submenu)
                    if result:
                        return result
                elif "变换" in buffer.value:
                    return int(user32.GetMenuItemID(hmenu, index))
            return None

        return walk(user32.GetMenu(main_hwnd))

    def _visible_descendant_by_id(self, parent: int, control_id: int) -> int | None:
        user32 = ctypes.windll.user32
        found: list[int] = []
        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
        )

        def enum_child(hwnd: int, _lparam: int) -> bool:
            if user32.GetDlgCtrlID(hwnd) == control_id and user32.IsWindowVisible(hwnd):
                found.append(hwnd)
                return False
            return True

        callback = callback_type(enum_child)
        user32.EnumChildWindows(parent, callback, 0)
        return found[0] if found else None

    def _window_text(self, hwnd: int) -> str:
        user32 = ctypes.windll.user32
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 2)
        user32.GetWindowTextW(hwnd, buffer, length + 2)
        return buffer.value

    @staticmethod
    def _set_window_text(hwnd: int, text: str) -> None:
        buffer = ctypes.create_unicode_buffer(text)
        ctypes.windll.user32.SendMessageW(hwnd, _WM_SETTEXT, 0, ctypes.addressof(buffer))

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
