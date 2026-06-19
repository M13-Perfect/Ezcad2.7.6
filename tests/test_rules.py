import unittest

from ezcad_auto_layout.models import FileType, LayoutRule, MaterialFile
from ezcad_auto_layout.rules import apply_layout_rules, has_blocked_matches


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

    def test_missing_matching_rule_is_importable_but_marked_missing(self):
        material = MaterialFile(path="C:/materials/A123_side.png", file_type=FileType.VECTOR)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([material], [rule])

        self.assertIsNone(matches[0].rule)
        self.assertFalse(matches[0].is_blocked)  # missing rule no longer blocks import
        self.assertTrue(matches[0].is_importable)
        self.assertEqual(matches[0].status, "missing rule")

    def test_blank_keywords_do_not_match_but_material_still_importable(self):
        material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        empty_rule = LayoutRule(keyword="", x=1, y=2, width=3, height=4)
        blank_rule = LayoutRule(keyword="   ", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([material], [empty_rule, blank_rule])

        self.assertIsNone(matches[0].rule)
        self.assertFalse(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "missing rule")

    def test_bare_order_number_file_is_importable_without_a_matching_rule(self):
        # The reported case: files named only by the order number (no front/back
        # keyword, no -1/-2 suffix) match no rule, but must still be importable.
        material = MaterialFile(path="C:/materials/6939729901388.dxf", file_type=FileType.VECTOR)
        front_rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        back_rule = LayoutRule(keyword="back", x=5, y=6, width=7, height=8)

        matches = apply_layout_rules([material], [front_rule, back_rule])

        self.assertIsNone(matches[0].rule)
        self.assertFalse(matches[0].is_blocked)
        self.assertTrue(matches[0].is_importable)
        self.assertEqual(matches[0].status, "missing rule")
        self.assertFalse(has_blocked_matches(matches))

    def test_unsupported_material_blocks_import_even_with_matching_rule(self):
        material = MaterialFile(path="C:/materials/A123_front.txt", file_type=FileType.UNSUPPORTED)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)

        matches = apply_layout_rules([material], [rule])

        self.assertIsNone(matches[0].rule)
        self.assertTrue(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "unsupported")

    def test_has_blocked_matches_reports_any_blocked_match(self):
        # Only an unsupported file type is "blocked" now; a missing rule is not.
        ready_material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        blocked_material = MaterialFile(path="C:/materials/A123_side.txt", file_type=FileType.UNSUPPORTED)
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


if __name__ == "__main__":
    unittest.main()
