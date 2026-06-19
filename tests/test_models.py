import unittest

from ezcad_auto_layout.models import (
    BITMAP_EXTENSIONS,
    VECTOR_EXTENSIONS,
    FileType,
    LayoutMatch,
    LayoutRule,
    MaterialFile,
    classify_extension,
)


class ModelTests(unittest.TestCase):
    def test_file_type_values_are_stable(self):
        self.assertEqual(FileType.BITMAP.value, "bitmap")
        self.assertEqual(FileType.VECTOR.value, "vector")
        self.assertEqual(FileType.UNSUPPORTED.value, "unsupported")

    def test_supported_extension_sets_include_required_formats(self):
        self.assertIn(".png", BITMAP_EXTENSIONS)
        self.assertIn(".jpg", BITMAP_EXTENSIONS)
        self.assertIn(".bmp", BITMAP_EXTENSIONS)
        self.assertIn(".dxf", VECTOR_EXTENSIONS)
        self.assertIn(".plt", VECTOR_EXTENSIONS)
        self.assertIn(".ai", VECTOR_EXTENSIONS)
        self.assertIn(".svg", VECTOR_EXTENSIONS)

    def test_classify_extension_is_case_insensitive(self):
        self.assertEqual(classify_extension("PNG"), FileType.BITMAP)
        self.assertEqual(classify_extension(".Dxf"), FileType.VECTOR)
        self.assertEqual(classify_extension(".txt"), FileType.UNSUPPORTED)

    def test_layout_rule_normalizes_keyword(self):
        rule = LayoutRule(keyword=" Front ", x=1, y=2, width=3, height=4, rotation=5, note="A")
        self.assertEqual(rule.normalized_keyword, "front")

    def test_material_file_exposes_display_name(self):
        item = MaterialFile(path="C:/materials/ORDER_front.PNG", file_type=FileType.BITMAP)
        self.assertEqual(item.name, "ORDER_front.PNG")

    def test_layout_match_exposes_material(self):
        item = MaterialFile(path="C:/materials/ORDER_front.PNG", file_type=FileType.BITMAP)
        match = LayoutMatch(material=item, rule=None)
        self.assertIs(match.material, item)

    def test_layout_match_reports_ready_when_material_has_rule(self):
        item = MaterialFile(path="C:/materials/ORDER_front.PNG", file_type=FileType.BITMAP)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        match = LayoutMatch(material=item, rule=rule)
        self.assertFalse(match.is_blocked)
        self.assertTrue(match.is_importable)
        self.assertEqual(match.status, "ready")

    def test_layout_match_missing_rule_is_importable_but_marked_missing(self):
        # A supported file with no matching rule still imports (rule is optional).
        item = MaterialFile(path="C:/materials/ORDER_front.PNG", file_type=FileType.BITMAP)
        match = LayoutMatch(material=item, rule=None)
        self.assertFalse(match.is_blocked)
        self.assertTrue(match.is_importable)
        self.assertEqual(match.status, "missing rule")

    def test_layout_match_reports_unsupported_before_rule_status(self):
        item = MaterialFile(path="C:/materials/notes.txt", file_type=FileType.UNSUPPORTED)
        rule = LayoutRule(keyword="front", x=1, y=2, width=3, height=4)
        match = LayoutMatch(material=item, rule=rule)
        self.assertTrue(match.is_blocked)
        self.assertFalse(match.is_importable)
        self.assertEqual(match.status, "unsupported")


if __name__ == "__main__":
    unittest.main()
