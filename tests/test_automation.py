import unittest
from unittest.mock import Mock, patch

from ezcad_auto_layout import ezcad_automation
from ezcad_auto_layout.ezcad_automation import (
    EngravingWindowNotFound,
    EzcadAutomation,
    ImportAction,
    build_import_actions,
    hotkey_for_file_type,
    parse_hotkey,
)
from ezcad_auto_layout.models import FileType, LayoutRule, MaterialFile
from ezcad_auto_layout.rules import apply_layout_rules


class AutomationTests(unittest.TestCase):
    def test_hotkey_for_bitmap_uses_configured_bitmap_shortcut(self):
        self.assertEqual(hotkey_for_file_type(FileType.BITMAP, "ctrl+b", "ctrl+w"), "ctrl+w")

    def test_hotkey_for_vector_uses_configured_vector_shortcut(self):
        self.assertEqual(hotkey_for_file_type(FileType.VECTOR, "ctrl+b", "ctrl+w"), "ctrl+b")

    def test_hotkey_for_unsupported_file_type_raises_value_error(self):
        with self.assertRaisesRegex(ValueError, "unsupported file type"):
            hotkey_for_file_type(FileType.UNSUPPORTED, "ctrl+b", "ctrl+w")

    def test_parse_hotkey_maps_chord_to_virtual_keys(self):
        # ctrl=0x11, b=ord('B')=0x42
        self.assertEqual(parse_hotkey("ctrl+b"), [0x11, 0x42])
        self.assertEqual(parse_hotkey("f3"), [0x72])

    def test_parse_hotkey_rejects_unknown_key(self):
        with self.assertRaisesRegex(ValueError, "unsupported key"):
            parse_hotkey("ctrl+nope")

    def test_build_import_actions_skips_only_unsupported_and_uses_configured_hotkeys(self):
        # A rule-less but supported file (order_side.png) is still imported; only
        # the unsupported .txt is skipped.
        bitmap = MaterialFile(path="C:/materials/order_front.png", file_type=FileType.BITMAP)
        vector = MaterialFile(path="C:/materials/order_back.dxf", file_type=FileType.VECTOR)
        missing_rule = MaterialFile(path="C:/materials/order_side.png", file_type=FileType.BITMAP)
        unsupported = MaterialFile(path="C:/materials/order_front.txt", file_type=FileType.UNSUPPORTED)
        front_rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        back_rule = LayoutRule(keyword="back", x=5, y=6, width=7, height=8)
        matches = apply_layout_rules(
            [bitmap, vector, missing_rule, unsupported],
            [front_rule, back_rule],
        )

        actions = build_import_actions(matches, "ctrl+shift+i", "ctrl+u")

        self.assertEqual(
            actions,
            [
                ImportAction(file_path=bitmap.path, file_type=FileType.BITMAP, hotkey="ctrl+u"),
                ImportAction(file_path=vector.path, file_type=FileType.VECTOR, hotkey="ctrl+shift+i"),
                ImportAction(file_path=missing_rule.path, file_type=FileType.BITMAP, hotkey="ctrl+u"),
            ],
        )

    def test_import_action_equality_uses_dataclass_fields(self):
        first = ImportAction(
            file_path="C:/materials/order_front.png",
            file_type=FileType.BITMAP,
            hotkey="ctrl+w",
        )
        second = ImportAction(
            file_path="C:/materials/order_front.png",
            file_type=FileType.BITMAP,
            hotkey="ctrl+w",
        )

        self.assertEqual(first, second)

    def test_find_ezcad_window_returns_visible_window_owned_by_configured_exe(self):
        class FakeUser32:
            def __init__(self):
                # (hwnd, visible)
                self.windows = [(101, True), (202, False), (303, True)]

            def EnumWindows(self, callback, lparam):
                for hwnd, _visible in self.windows:
                    if not callback(hwnd, lparam):
                        break
                return 1

            def IsWindowVisible(self, hwnd):
                return next(visible for candidate, visible in self.windows if candidate == hwnd)

        class ProcessAwareAutomation(EzcadAutomation):
            def _window_process_image(self, hwnd):
                # 202 is the EZCAD process but hidden; 303 is the visible one.
                return {
                    101: r"C:\Windows\notepad.exe",
                    202: r"C:\ezcad\EzCad2.exe",
                    303: r"C:\ezcad\EzCad2.exe",
                }.get(hwnd, "")

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = FakeUser32()

            automation = ProcessAwareAutomation("C:/ezcad/EZCAD2.exe")

            self.assertEqual(automation.find_ezcad_window(), 303)

    def test_find_ezcad_window_ignores_windows_owned_by_other_processes(self):
        # A window whose TITLE contains "EzCad2" but is owned by another process
        # (e.g. a file manager on the project folder) must not be matched.
        class FakeUser32:
            def __init__(self):
                self.windows = [(303, True), (404, True)]

            def EnumWindows(self, callback, lparam):
                for hwnd, _visible in self.windows:
                    if not callback(hwnd, lparam):
                        break
                return 1

            def IsWindowVisible(self, hwnd):
                return next(visible for candidate, visible in self.windows if candidate == hwnd)

        class ProcessAwareAutomation(EzcadAutomation):
            def _window_process_image(self, hwnd):
                return {
                    303: r"C:\Windows\explorer.exe",
                    404: r"C:\Windows\notepad.exe",
                }.get(hwnd, "")

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = FakeUser32()

            automation = ProcessAwareAutomation("C:/ezcad/EzCad2.exe")

            self.assertIsNone(automation.find_ezcad_window())

    def test_find_ezcad_window_matches_running_process_despite_custom_title(self):
        class FakeUser32:
            def __init__(self):
                self.windows = [
                    (101, True, "Untitled - Notepad"),
                    (404, True, "激光打标系统 - 定制版"),
                ]

            def EnumWindows(self, callback, lparam):
                for hwnd, _visible, _title in self.windows:
                    if not callback(hwnd, lparam):
                        break
                return 1

            def IsWindowVisible(self, hwnd):
                return next(visible for candidate, visible, _title in self.windows if candidate == hwnd)

            def GetWindowTextW(self, hwnd, buffer, max_count):
                title = next(title for candidate, _visible, title in self.windows if candidate == hwnd)
                buffer.value = title[: max_count - 1]
                return len(buffer.value)

        class ProcessAwareAutomation(EzcadAutomation):
            def _window_process_image(self, hwnd):
                return {
                    101: r"C:\Windows\notepad.exe",
                    404: r"C:\ezcad\EzCad2.exe",
                }.get(hwnd, "")

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = FakeUser32()

            automation = ProcessAwareAutomation("C:/other/EZCAD2.EXE")

            self.assertEqual(automation.find_ezcad_window(), 404)

    def test_focus_ezcad_window_raises_when_window_not_found(self):
        class MissingWindowAutomation(EzcadAutomation):
            def find_ezcad_window(self):
                return None

        automation = MissingWindowAutomation("C:/ezcad/EZCAD2.exe")

        with self.assertRaisesRegex(RuntimeError, "EZCAD window not found"):
            automation.focus_ezcad_window()

    def test_focus_ezcad_window_raises_when_activation_fails(self):
        class ExistingWindowAutomation(EzcadAutomation):
            def find_ezcad_window(self):
                return 303

        user32 = Mock()
        user32.IsIconic.return_value = False
        user32.SetForegroundWindow.return_value = 0

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = user32
            automation = ExistingWindowAutomation("C:/ezcad/EZCAD2.exe")

            with self.assertRaisesRegex(RuntimeError, "Failed to activate EZCAD window"):
                automation.focus_ezcad_window()

        user32.SetForegroundWindow.assert_called_once_with(303)

    def test_focus_ezcad_window_unminimizes_minimized_window(self):
        # A minimized EZCAD must be restored so it can receive the import keys.
        class ExistingWindowAutomation(EzcadAutomation):
            def find_ezcad_window(self):
                return 303

        user32 = Mock()
        user32.IsIconic.return_value = True
        user32.SetForegroundWindow.return_value = 1

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = user32
            automation = ExistingWindowAutomation("C:/ezcad/EZCAD2.exe")

            automation.focus_ezcad_window()

        user32.ShowWindow.assert_called_once_with(303, 9)  # SW_RESTORE
        user32.SetForegroundWindow.assert_called_once_with(303)

    def test_focus_ezcad_window_leaves_maximized_window_unchanged(self):
        # Regression: a maximized/normal EZCAD must NOT be SW_RESTORE'd, or it
        # shrinks to its restored size and breaks the seamless ("无感") import.
        class ExistingWindowAutomation(EzcadAutomation):
            def find_ezcad_window(self):
                return 303

        user32 = Mock()
        user32.IsIconic.return_value = False
        user32.SetForegroundWindow.return_value = 1

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = user32
            automation = ExistingWindowAutomation("C:/ezcad/EZCAD2.exe")

            automation.focus_ezcad_window()

        user32.ShowWindow.assert_not_called()
        user32.SetForegroundWindow.assert_called_once_with(303)

    def test_ensure_started_focuses_existing_window(self):
        class ExistingWindowAutomation(EzcadAutomation):
            def __init__(self, ezcad_exe):
                super().__init__(ezcad_exe)
                self.focus_calls = 0

            def find_ezcad_window(self):
                return 303

            def focus_ezcad_window(self):
                self.focus_calls += 1

        automation = ExistingWindowAutomation(__file__)

        automation.ensure_started()

        self.assertEqual(automation.focus_calls, 1)

    def test_ensure_started_raises_without_launching_when_window_missing(self):
        class NoWindowAutomation(EzcadAutomation):
            def __init__(self, ezcad_exe):
                super().__init__(ezcad_exe)
                self.focus_calls = 0

            def find_ezcad_window(self):
                return None

            def focus_ezcad_window(self):
                self.focus_calls += 1

        automation = NoWindowAutomation("C:/ezcad/EzCad2.exe")

        with self.assertRaises(EngravingWindowNotFound) as ctx:
            automation.ensure_started()

        # The error carries the exe path so the GUI can name the program, and no
        # window was focused/launched.
        self.assertEqual(ctx.exception.exe_path, "C:/ezcad/EzCad2.exe")
        self.assertEqual(automation.focus_calls, 0)

    def test_import_files_hides_dialog_between_hotkey_and_paste(self):
        # Each file: focus EZCAD -> snapshot windows -> send hotkey -> hide the
        # Open dialog that pops up -> paste path + confirm. The dialog-suppress
        # step must sit between the hotkey and the paste so the picker is gone
        # before the operator could ever see it.
        class RecordingAutomation(EzcadAutomation):
            def __init__(self):
                super().__init__("C:/ezcad/EZCAD2.exe")
                self.calls = []

            def focus_ezcad_window(self):
                self.calls.append(("focus",))

            def _snapshot_windows(self):
                self.calls.append(("snapshot",))
                return set()

            def _send_hotkey(self, hotkey):
                self.calls.append(("hotkey", hotkey))

            def _suppress_open_dialog(self, before):
                self.calls.append(("suppress",))

            def _paste_file_path_and_confirm(self, file_path):
                self.calls.append(("paste", file_path))

        actions = [
            ImportAction(
                file_path="C:/materials/order_front.png",
                file_type=FileType.BITMAP,
                hotkey="ctrl+w",
            ),
            ImportAction(
                file_path="C:/materials/order_back.dxf",
                file_type=FileType.VECTOR,
                hotkey="ctrl+b",
            ),
        ]
        automation = RecordingAutomation()

        with patch("ezcad_auto_layout.ezcad_automation.time.sleep"):
            automation.import_files(actions)

        self.assertEqual(
            automation.calls,
            [
                ("focus",),
                ("snapshot",),
                ("hotkey", "ctrl+w"),
                ("suppress",),
                ("paste", "C:/materials/order_front.png"),
                ("focus",),
                ("snapshot",),
                ("hotkey", "ctrl+b"),
                ("suppress",),
                ("paste", "C:/materials/order_back.dxf"),
            ],
        )

    def test_import_files_centers_after_each_when_auto_center_on(self):
        class RecordingAutomation(EzcadAutomation):
            def __init__(self):
                super().__init__("C:/ezcad/EZCAD2.exe")
                self.calls = []

            def focus_ezcad_window(self):
                self.calls.append(("focus",))

            def _snapshot_windows(self):
                return set()

            def _send_hotkey(self, hotkey):
                self.calls.append(("hotkey", hotkey))

            def _suppress_open_dialog(self, before):
                pass

            def _paste_file_path_and_confirm(self, file_path):
                self.calls.append(("paste", file_path))

            def center_selected_at_origin(self):
                self.calls.append(("center",))
                return True

        actions = [
            ImportAction(file_path="a.png", file_type=FileType.BITMAP, hotkey="ctrl+w"),
            ImportAction(file_path="b.dxf", file_type=FileType.VECTOR, hotkey="ctrl+b"),
        ]
        automation = RecordingAutomation()

        with patch("ezcad_auto_layout.ezcad_automation.time.sleep"):
            automation.import_files(actions, auto_center=True)

        self.assertEqual(
            automation.calls,
            [
                ("focus",), ("hotkey", "ctrl+w"), ("paste", "a.png"), ("center",),
                ("focus",), ("hotkey", "ctrl+b"), ("paste", "b.dxf"), ("center",),
            ],
        )

    def test_suppress_open_dialog_moves_ezcad_dialog_off_screen(self):
        # The new top-level window owned by the EZCAD process (its Open dialog)
        # is moved far off-screen; unrelated new windows are left alone.
        class DialogAutomation(EzcadAutomation):
            def __init__(self):
                super().__init__(r"C:/ezcad/EzCad2.exe")
                self.moved = []

            def _snapshot_windows(self):
                # 303 existed before; 707 (EZCAD dialog) and 808 (other) are new.
                return {303, 707, 808}

            def _window_process_image(self, hwnd):
                return {
                    707: r"C:\ezcad\EzCad2.exe",
                    808: r"C:\Windows\explorer.exe",
                }.get(hwnd, "")

            def _move_window_offscreen(self, hwnd):
                self.moved.append(hwnd)

        automation = DialogAutomation()

        with patch("ezcad_auto_layout.ezcad_automation.time.sleep"):
            automation._suppress_open_dialog(before={303})

        self.assertEqual(automation.moved, [707])


if __name__ == "__main__":
    unittest.main()
