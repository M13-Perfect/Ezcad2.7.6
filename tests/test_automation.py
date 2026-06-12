import unittest
from unittest.mock import Mock, patch

from ezcad_auto_layout import ezcad_automation
from ezcad_auto_layout.ezcad_automation import (
    EzcadAutomation,
    ImportAction,
    build_import_actions,
    hotkey_for_file_type,
)
from ezcad_auto_layout.models import FileType, LayoutRule, MaterialFile
from ezcad_auto_layout.rules import apply_layout_rules


class AutomationTests(unittest.TestCase):
    def test_hotkey_for_bitmap_file_type_uses_bitmap_import_shortcut(self):
        self.assertEqual(hotkey_for_file_type(FileType.BITMAP), ("ctrl", "w"))

    def test_hotkey_for_vector_file_type_uses_vector_import_shortcut(self):
        self.assertEqual(hotkey_for_file_type(FileType.VECTOR), ("ctrl", "b"))

    def test_hotkey_for_unsupported_file_type_raises_value_error(self):
        with self.assertRaisesRegex(ValueError, "unsupported file type"):
            hotkey_for_file_type(FileType.UNSUPPORTED)

    def test_build_import_actions_skips_blocked_matches(self):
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

        actions = build_import_actions(matches)

        self.assertEqual(
            actions,
            [
                ImportAction(
                    file_path=bitmap.path,
                    file_type=FileType.BITMAP,
                    hotkey=("ctrl", "w"),
                ),
                ImportAction(
                    file_path=vector.path,
                    file_type=FileType.VECTOR,
                    hotkey=("ctrl", "b"),
                ),
            ],
        )

    def test_import_action_equality_uses_dataclass_fields(self):
        first = ImportAction(
            file_path="C:/materials/order_front.png",
            file_type=FileType.BITMAP,
            hotkey=("ctrl", "w"),
        )
        second = ImportAction(
            file_path="C:/materials/order_front.png",
            file_type=FileType.BITMAP,
            hotkey=("ctrl", "w"),
        )

        self.assertEqual(first, second)

    def test_find_ezcad_window_returns_visible_matching_window(self):
        class FakeUser32:
            def __init__(self):
                self.windows = [
                    (101, True, "Untitled - Notepad"),
                    (202, False, "EZCAD hidden"),
                    (303, True, "Order 123 - EzCad2"),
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

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = FakeUser32()

            automation = EzcadAutomation("C:/ezcad/EZCAD2.exe")

            self.assertEqual(automation.find_ezcad_window(), 303)

    def test_find_ezcad_window_skips_auto_layout_helper_window(self):
        class FakeUser32:
            def __init__(self):
                self.windows = [
                    (111, True, "EZCAD Auto Layout"),
                    (222, True, "Order - EzCad2"),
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

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = FakeUser32()

            automation = EzcadAutomation("C:/ezcad/EZCAD2.exe")

            self.assertEqual(automation.find_ezcad_window(), 222)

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

    def test_find_ezcad_window_prefers_process_match_over_title_match(self):
        class FakeUser32:
            def __init__(self):
                self.windows = [
                    (303, True, "Order 123 - EzCad2"),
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
                return {404: r"C:\ezcad\EzCad2.exe"}.get(hwnd, "")

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = FakeUser32()

            automation = ProcessAwareAutomation("C:/ezcad/EzCad2.exe")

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
        user32.SetForegroundWindow.return_value = 0

        with patch.object(ezcad_automation.ctypes, "windll", create=True) as windll:
            windll.user32 = user32
            automation = ExistingWindowAutomation("C:/ezcad/EZCAD2.exe")

            with self.assertRaisesRegex(RuntimeError, "Failed to activate EZCAD window"):
                automation.focus_ezcad_window()

        user32.ShowWindow.assert_called_once_with(303, 9)
        user32.SetForegroundWindow.assert_called_once_with(303)

    def test_ensure_started_focuses_existing_window_without_starting_process(self):
        class ExistingWindowAutomation(EzcadAutomation):
            def __init__(self, ezcad_exe):
                super().__init__(ezcad_exe)
                self.focus_calls = 0

            def find_ezcad_window(self):
                return 303

            def focus_ezcad_window(self):
                self.focus_calls += 1

        automation = ExistingWindowAutomation(__file__)

        with patch.object(automation, "_start_ezcad_process") as start_ezcad_process:
            automation.ensure_started()

        start_ezcad_process.assert_not_called()
        self.assertEqual(automation.focus_calls, 1)

    def test_ensure_started_starts_with_shell_execute_and_waits_for_window(self):
        class StartingWindowAutomation(EzcadAutomation):
            def __init__(self, ezcad_exe):
                super().__init__(ezcad_exe, startup_timeout=3, poll_interval=0.1)
                self.started = False
                self.focus_calls = 0

            def find_ezcad_window(self):
                return 303 if self.started else None

            def _start_ezcad_process(self, exe_path):
                self.started = True

            def focus_ezcad_window(self):
                self.focus_calls += 1

        automation = StartingWindowAutomation(__file__)

        with patch("ezcad_auto_layout.ezcad_automation.time.sleep") as sleep:
            automation.ensure_started()

        sleep.assert_not_called()
        self.assertEqual(automation.focus_calls, 1)

    def test_ensure_started_reports_timeout_when_started_process_has_no_window(self):
        class NoWindowAutomation(EzcadAutomation):
            def __init__(self, ezcad_exe):
                super().__init__(ezcad_exe, startup_timeout=0, poll_interval=0)
                self.start_calls = 0

            def find_ezcad_window(self):
                return None

            def _start_ezcad_process(self, exe_path):
                self.start_calls += 1

        automation = NoWindowAutomation(__file__)

        with self.assertRaisesRegex(RuntimeError, "EZCAD window not found after startup"):
            automation.ensure_started()

        self.assertEqual(automation.start_calls, 1)

    def test_ensure_started_checks_window_before_missing_exe_error(self):
        class MissingWindowAutomation(EzcadAutomation):
            def __init__(self, ezcad_exe):
                super().__init__(ezcad_exe)
                self.find_calls = 0

            def find_ezcad_window(self):
                self.find_calls += 1
                return None

        automation = MissingWindowAutomation("C:/ezcad/missing/EZCAD2.exe")

        with self.assertRaises(FileNotFoundError):
            automation.ensure_started()

        self.assertEqual(automation.find_calls, 1)

    def test_import_files_focuses_before_each_action(self):
        class RecordingAutomation(EzcadAutomation):
            def __init__(self):
                super().__init__("C:/ezcad/EZCAD2.exe")
                self.calls = []

            def focus_ezcad_window(self):
                self.calls.append(("focus",))

            def _send_hotkey(self, hotkey):
                self.calls.append(("hotkey", hotkey))

            def _paste_file_path_and_confirm(self, file_path):
                self.calls.append(("paste", file_path))

        actions = [
            ImportAction(
                file_path="C:/materials/order_front.png",
                file_type=FileType.BITMAP,
                hotkey=("ctrl", "w"),
            ),
            ImportAction(
                file_path="C:/materials/order_back.dxf",
                file_type=FileType.VECTOR,
                hotkey=("ctrl", "b"),
            ),
        ]
        automation = RecordingAutomation()

        with patch("ezcad_auto_layout.ezcad_automation.time.sleep"):
            automation.import_files(actions)

        self.assertEqual(
            automation.calls,
            [
                ("focus",),
                ("hotkey", ("ctrl", "w")),
                ("paste", "C:/materials/order_front.png"),
                ("focus",),
                ("hotkey", ("ctrl", "b")),
                ("paste", "C:/materials/order_back.dxf"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
