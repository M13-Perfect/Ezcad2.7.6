import unittest

from ezcad_auto_layout.ezcad_automation import (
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


if __name__ == "__main__":
    unittest.main()
