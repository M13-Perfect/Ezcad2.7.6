import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ezcad_auto_layout import config as config_module
from ezcad_auto_layout.config import (
    DEFAULT_SETTINGS,
    EngravingProfile,
    Settings,
    load_settings,
    save_settings,
)
from ezcad_auto_layout.models import LayoutRule


def _settings(**overrides) -> Settings:
    base = dict(
        material_root="C:/materials",
        rules=[],
        profiles=[EngravingProfile(name="EZCAD", exe_path="C:/EZCAD/EzCad2.exe")],
        active_profile="EZCAD",
    )
    base.update(overrides)
    return Settings(**base)


class ConfigTests(unittest.TestCase):
    def test_load_missing_file_returns_default_values_and_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"

            settings = load_settings(path)

            self.assertEqual(settings.active.exe_path, DEFAULT_SETTINGS.active.exe_path)
            self.assertEqual(settings.material_root, DEFAULT_SETTINGS.material_root)
            self.assertGreaterEqual(len(settings.rules), 1)

    def test_load_missing_file_returns_settings_with_isolated_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            default_rule_count = len(DEFAULT_SETTINGS.rules)

            first = load_settings(path)
            first.rules.append(LayoutRule(keyword="extra", x=0, y=0, width=1, height=1))
            second = load_settings(path)

            self.assertEqual(len(second.rules), default_rule_count)
            self.assertEqual(len(DEFAULT_SETTINGS.rules), default_rule_count)

    def test_save_then_load_round_trips_profiles_and_active_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            settings = _settings(
                profiles=[
                    EngravingProfile(name="EZCAD", exe_path="C:/EZCAD/EzCad2.exe"),
                    EngravingProfile(
                        name="LightBurn",
                        exe_path="C:/LightBurn/LightBurn.exe",
                        vector_hotkey="ctrl+i",
                        bitmap_hotkey="ctrl+i",
                    ),
                ],
                active_profile="LightBurn",
            )

            save_settings(path, settings)
            loaded = load_settings(path)

            self.assertEqual([p.name for p in loaded.profiles], ["EZCAD", "LightBurn"])
            self.assertEqual(loaded.active_profile, "LightBurn")
            self.assertEqual(loaded.active.exe_path, "C:/LightBurn/LightBurn.exe")
            self.assertEqual(loaded.active.vector_hotkey, "ctrl+i")
            self.assertEqual(loaded.material_root, "C:/materials")
            self.assertEqual(loaded.rules, [])

    def test_legacy_ezcad_exe_config_migrates_to_one_ezcad_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text(
                json.dumps(
                    {
                        "ezcad_exe": "C:/legacy/EzCad2.exe",
                        "material_root": "C:/materials",
                        "rules": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            settings = load_settings(path)

            self.assertEqual(len(settings.profiles), 1)
            self.assertEqual(settings.active.name, "EZCAD")
            self.assertEqual(settings.active.exe_path, "C:/legacy/EzCad2.exe")
            self.assertEqual(settings.active.vector_hotkey, "ctrl+b")

    def test_save_settings_writes_utf8_json_without_ascii_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            settings = _settings(
                material_root=r"C:\Users\Administrator\Desktop\ERP\素材",
                profiles=[
                    EngravingProfile(
                        name="定制版",
                        exe_path=r"C:\Users\Administrator\Desktop\2.7.6定制版\EzCad2.exe",
                    )
                ],
                active_profile="定制版",
            )

            save_settings(path, settings)
            raw = path.read_text(encoding="utf-8")
            data = json.loads(raw)

            # CJK survives verbatim (not \uXXXX-escaped), which assertIn proves.
            self.assertIn("定制版", raw)
            self.assertIn("素材", raw)
            self.assertEqual(data["profiles"][0]["exe_path"], settings.active.exe_path)
            self.assertEqual(data["material_root"], settings.material_root)

    def test_load_settings_parses_json_rule_as_layout_rule_with_float_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text(
                json.dumps(
                    {
                        "active_profile": "EZCAD",
                        "profiles": [{"name": "EZCAD", "exe_path": "C:/EZCAD/EzCad2.exe"}],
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
            self.assertEqual(settings.rules[0].width, 3.0)
            self.assertEqual(settings.rules[0].note, "Logo")


    def test_always_on_top_defaults_true_and_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            # Older config without the field -> pinned by default.
            path.write_text(
                json.dumps(
                    {
                        "material_root": "C:/materials",
                        "profiles": [{"name": "EZCAD", "exe_path": "C:/EZCAD/EzCad2.exe"}],
                        "rules": [],
                    }
                ),
                encoding="utf-8",
            )
            self.assertTrue(load_settings(path).always_on_top)

            save_settings(path, _settings(always_on_top=False))
            self.assertFalse(load_settings(path).always_on_top)

    def test_auto_center_defaults_false_and_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text(
                json.dumps(
                    {
                        "material_root": "C:/materials",
                        "profiles": [{"name": "EZCAD", "exe_path": "C:/EZCAD/EzCad2.exe"}],
                        "rules": [],
                    }
                ),
                encoding="utf-8",
            )
            self.assertFalse(load_settings(path).auto_center)

            save_settings(path, _settings(auto_center=True))
            self.assertTrue(load_settings(path).auto_center)

    def test_default_config_path_is_project_relative_from_source(self):
        with patch.object(sys, "frozen", False, create=True):
            self.assertEqual(config_module._default_config_path(), Path("config/settings.json"))

    def test_frozen_config_sits_next_to_exe_when_writable(self):
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "executable", r"C:\app\EzcadAutoLayout.exe"),
            patch.object(config_module, "_is_writable", return_value=True),
        ):
            self.assertEqual(
                config_module._default_config_path(),
                Path(r"C:\app") / "config" / "settings.json",
            )

    def test_frozen_config_falls_back_to_appdata_when_exe_dir_readonly(self):
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "executable", r"C:\Program Files\App\EzcadAutoLayout.exe"),
            patch.object(config_module, "_is_writable", return_value=False),
            patch.dict(os.environ, {"APPDATA": r"C:\Users\op\AppData\Roaming"}),
        ):
            self.assertEqual(
                config_module._default_config_path(),
                Path(r"C:\Users\op\AppData\Roaming") / "EzcadAutoLayout" / "settings.json",
            )


if __name__ == "__main__":
    unittest.main()
