import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ezcad_auto_layout.models import FileType
from ezcad_auto_layout.search import find_materials


class SearchTests(unittest.TestCase):
    def test_find_materials_matches_order_number_recursively_and_sorts_by_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "A123_front.png").write_bytes(b"fake")
            nested = root / "nested"
            nested.mkdir()
            (nested / "A123_back.dxf").write_text("fake", encoding="utf-8")
            (root / "B999_front.png").write_bytes(b"fake")

            results = find_materials(root, "A123")

            self.assertEqual([item.name for item in results], ["A123_front.png", "A123_back.dxf"])
            self.assertEqual([item.file_type for item in results], [FileType.BITMAP, FileType.VECTOR])

    def test_find_materials_sorts_independently_of_traversal_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            z_path = root / "Z999_second.png"
            z_path.write_bytes(b"fake")
            a_path = root / "A999_first.png"
            a_path.write_bytes(b"fake")

            with patch.object(Path, "rglob", return_value=[z_path, a_path]):
                results = find_materials(root, "999")

            self.assertEqual([item.name for item in results], ["A999_first.png", "Z999_second.png"])

    def test_find_materials_includes_unsupported_matching_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "A123_notes.txt").write_text("fake", encoding="utf-8")

            results = find_materials(root, "A123")

            self.assertEqual([item.name for item in results], ["A123_notes.txt"])
            self.assertEqual(results[0].file_type, FileType.UNSUPPORTED)

    def test_find_materials_rejects_empty_order_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "order number is required"):
                find_materials(Path(tmp), "  ")

    def test_find_materials_returns_empty_list_for_missing_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_root = Path(tmp) / "missing"

            results = find_materials(missing_root, "A123")

            self.assertEqual(results, [])

    def test_find_materials_matches_case_insensitively(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a123_FRONT.PNG").write_bytes(b"fake")

            results = find_materials(root, " A123 ")

            self.assertEqual([item.name for item in results], ["a123_FRONT.PNG"])
            self.assertEqual(results[0].file_type, FileType.BITMAP)


if __name__ == "__main__":
    unittest.main()
