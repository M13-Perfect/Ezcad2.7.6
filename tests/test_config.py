import json
import tempfile
import unittest
from pathlib import Path

from ezcad_auto_layout.config import DEFAULT_SETTINGS, Settings, load_settings, save_settings
from ezcad_auto_layout.models import LayoutRule


class ConfigTests(unittest.TestCase):
    def test_load_missing_file_returns_default_values_and_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"

            settings = load_settings(path)

            self.assertEqual(settings.ezcad_exe, DEFAULT_SETTINGS.ezcad_exe)
            self.assertEqual(settings.material_root, DEFAULT_SETTINGS.material_root)
            self.assertGreaterEqual(len(settings.rules), 1)

    def test_save_settings_then_load_settings_round_trips_empty_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            settings = Settings(
                ezcad_exe="C:/EZCAD/EzCad2.exe",
                material_root="C:/materials",
                rules=[],
            )

            save_settings(path, settings)
            loaded = load_settings(path)

            self.assertEqual(loaded.ezcad_exe, "C:/EZCAD/EzCad2.exe")
            self.assertEqual(loaded.material_root, "C:/materials")
            self.assertEqual(loaded.rules, [])

    def test_load_settings_parses_json_rule_as_layout_rule_with_float_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text(
                json.dumps(
                    {
                        "ezcad_exe": "C:/EZCAD/EzCad2.exe",
                        "material_root": "C:/materials",
                        "rules": [
                            {
                                "keyword": "logo",
                                "x": 1,
                                "y": 2,
                                "width": 3,
                                "height": 4,
                                "rotation": 5,
                                "note": "Logo",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            settings = load_settings(path)

            self.assertIsInstance(settings.rules[0], LayoutRule)
            self.assertEqual(settings.rules[0].keyword, "logo")
            self.assertEqual(settings.rules[0].x, 1.0)
            self.assertEqual(settings.rules[0].y, 2.0)
            self.assertEqual(settings.rules[0].width, 3.0)
            self.assertEqual(settings.rules[0].height, 4.0)
            self.assertEqual(settings.rules[0].rotation, 5.0)
            self.assertEqual(settings.rules[0].note, "Logo")


if __name__ == "__main__":
    unittest.main()
