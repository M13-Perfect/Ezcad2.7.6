import unittest

from ezcad_auto_layout.models import FileType, LayoutRule, MaterialFile
from ezcad_auto_layout.rules import apply_layout_rules, group_matches, has_blocked_matches


class RuleTests(unittest.TestCase):
    def test_apply_layout_rules_matches_filename_keyword_and_marks_ready(self):
        material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([material], [rule])

        self.assertEqual(len(matches), 1)
        self.assertIs(matches[0].material, material)
        self.assertIs(matches[0].rule, rule)
        self.assertEqual(matches[0].status, "ready")

    def test_matching_is_case_insensitive_and_uses_normalized_keyword(self):
        material = MaterialFile(path="C:/materials/A123_FRONT.png", file_type=FileType.BITMAP)
        rule = LayoutRule(keyword=" Front ", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([material], [rule])

        self.assertIs(matches[0].rule, rule)
        self.assertEqual(matches[0].status, "ready")

    def test_missing_matching_rule_marks_row_blocked(self):
        material = MaterialFile(path="C:/materials/A123_side.png", file_type=FileType.VECTOR)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([material], [rule])

        self.assertIsNone(matches[0].rule)
        self.assertTrue(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "missing rule")

    def test_blank_keywords_do_not_match_material(self):
        material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        empty_rule = LayoutRule(keyword="", x=1, y=2, width=3, height=4)
        blank_rule = LayoutRule(keyword="   ", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([material], [empty_rule, blank_rule])

        self.assertIsNone(matches[0].rule)
        self.assertTrue(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "missing rule")

    def test_unsupported_material_blocks_import_even_with_matching_rule(self):
        material = MaterialFile(path="C:/materials/A123_front.txt", file_type=FileType.UNSUPPORTED)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([material], [rule])

        self.assertIsNone(matches[0].rule)
        self.assertTrue(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "unsupported")

    def test_has_blocked_matches_reports_any_blocked_match(self):
        ready_material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        blocked_material = MaterialFile(path="C:/materials/A123_side.png", file_type=FileType.BITMAP)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([ready_material, blocked_material], [rule])

        self.assertTrue(has_blocked_matches(matches))

    def test_has_blocked_matches_reports_false_when_all_ready(self):
        front_material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        back_material = MaterialFile(path="C:/materials/A123_back.dxf", file_type=FileType.VECTOR)
        front_rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        back_rule = LayoutRule(keyword="back", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([front_material, back_material], [front_rule, back_rule])

        self.assertFalse(has_blocked_matches(matches))

    def test_first_matching_rule_wins(self):
        material = MaterialFile(path="C:/materials/A123_front_logo.png", file_type=FileType.BITMAP)
        front_rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        logo_rule = LayoutRule(keyword="logo", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([material], [front_rule, logo_rule])

        self.assertIs(matches[0].rule, front_rule)

    def test_numbered_order_files_match_rule_table_order_when_keyword_is_absent(self):
        first = MaterialFile(path="C:/materials/4042176032-1.dxf", file_type=FileType.VECTOR)
        second = MaterialFile(path="C:/materials/4042176032-2.png", file_type=FileType.BITMAP)
        front_rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        back_rule = LayoutRule(keyword="back", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([first, second], [front_rule, back_rule])

        self.assertIs(matches[0].rule, front_rule)
        self.assertEqual(matches[0].status, "ready")
        self.assertIs(matches[1].rule, back_rule)
        self.assertEqual(matches[1].status, "ready")

    def test_numeric_keywords_match_filename_suffix_not_order_number_digits(self):
        first = MaterialFile(path="C:/materials/4042176032-1.dxf", file_type=FileType.VECTOR)
        second = MaterialFile(path="C:/materials/4042176032-2.png", file_type=FileType.BITMAP)
        first_rule = LayoutRule(keyword="1", x=1, y=2, width=3, height=4)
        second_rule = LayoutRule(keyword="2", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([first, second], [first_rule, second_rule])

        self.assertIs(matches[0].rule, first_rule)
        self.assertIs(matches[1].rule, second_rule)


class GroupMatchesTests(unittest.TestCase):
    def test_same_design_formats_fold_into_one_group_preferring_vector(self):
        rule = LayoutRule(keyword="front", x=0, y=0, width=10, height=10)
        materials = [
            MaterialFile(path="C:/m/X-1.png", file_type=FileType.BITMAP),
            MaterialFile(path="C:/m/X-1.dxf", file_type=FileType.VECTOR),
            MaterialFile(path="C:/m/X-1.svg", file_type=FileType.VECTOR),
        ]
        groups = group_matches(apply_layout_rules(materials, [rule]))

        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0].variants), 3)
        self.assertTrue(groups[0].selected.material.path.endswith(".dxf"))
        self.assertEqual(groups[0].name, "X-1")

    def test_different_designs_stay_separate(self):
        front_rule = LayoutRule(keyword="front", x=0, y=0, width=10, height=10)
        back_rule = LayoutRule(keyword="back", x=20, y=0, width=10, height=10)
        materials = [
            MaterialFile(path="C:/m/X-1.dxf", file_type=FileType.VECTOR),
            MaterialFile(path="C:/m/X-2.png", file_type=FileType.BITMAP),
        ]
        groups = group_matches(apply_layout_rules(materials, [front_rule, back_rule]))

        self.assertEqual(len(groups), 2)
        self.assertEqual([group.name for group in groups], ["X-1", "X-2"])

    def test_same_name_in_different_folders_stays_separate(self):
        rule = LayoutRule(keyword="front", x=0, y=0, width=10, height=10)
        materials = [
            MaterialFile(path="C:/m/a/X-1.png", file_type=FileType.BITMAP),
            MaterialFile(path="C:/m/b/X-1.png", file_type=FileType.BITMAP),
        ]
        groups = group_matches(apply_layout_rules(materials, [rule]))

        self.assertEqual(len(groups), 2)

    def test_group_falls_back_to_best_format_when_none_importable(self):
        materials = [
            MaterialFile(path="C:/m/X-9.png", file_type=FileType.BITMAP),
            MaterialFile(path="C:/m/X-9.dxf", file_type=FileType.VECTOR),
        ]
        # No rule matches sequence 9, so both variants are blocked.
        groups = group_matches(apply_layout_rules(materials, []))

        self.assertEqual(len(groups), 1)
        self.assertTrue(groups[0].selected.material.path.endswith(".dxf"))


if __name__ == "__main__":
    unittest.main()
