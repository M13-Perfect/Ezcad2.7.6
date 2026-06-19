import tkinter as tk
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import customtkinter as ctk

try:
    from PIL import Image
except ImportError:
    Image = None

from ezcad_auto_layout.app import AutoLayoutApp
from ezcad_auto_layout.config import EngravingProfile, Settings
from ezcad_auto_layout.ezcad_automation import EngravingWindowNotFound, ImportAction
from ezcad_auto_layout.models import FileType, LayoutMatch, LayoutRule, MaterialFile


STALE_TITLE = "搜索结果已过期"


def _profiles():
    return [
        EngravingProfile(
            name="EZCAD",
            exe_path="C:/EZCAD/EzCad2.exe",
            vector_hotkey="ctrl+b",
            bitmap_hotkey="ctrl+w",
        )
    ]


class AutoLayoutAppSmokeTests(unittest.TestCase):
    def _settings(self) -> Settings:
        return Settings(
            material_root="C:/materials",
            rules=[LayoutRule(keyword="front", x=0, y=0, width=0, height=0, note="test rule")],
            profiles=_profiles(),
            active_profile="EZCAD",
        )

    def _build_app(self) -> tuple[ctk.CTk, AutoLayoutApp]:
        root = ctk.CTk()
        root.withdraw()
        with patch("ezcad_auto_layout.app.load_settings", return_value=self._settings()):
            app = AutoLayoutApp(root)
        return root, app

    def _build_app_with_rules(self, *rules: LayoutRule) -> tuple[ctk.CTk, AutoLayoutApp]:
        settings = Settings(
            material_root="C:/materials",
            rules=list(rules),
            profiles=_profiles(),
            active_profile="EZCAD",
        )
        root = ctk.CTk()
        root.withdraw()
        with patch("ezcad_auto_layout.app.load_settings", return_value=settings):
            app = AutoLayoutApp(root)
        return root, app

    def _run_successful_search(self, app: AutoLayoutApp) -> LayoutMatch:
        material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        match = LayoutMatch(material=material, rule=self._settings().rules[0])
        app.order_var.set("A123")
        app.material_root_var.set("C:/materials")
        with (
            patch("ezcad_auto_layout.app.find_materials", return_value=[material]),
            patch("ezcad_auto_layout.app.apply_layout_rules", return_value=[match]),
        ):
            app.search_materials()
        return match

    # ----- construction -------------------------------------------------
    def test_app_constructs_with_compact_state(self):
        root, app = self._build_app()
        try:
            self.assertEqual(root.title(), "EZCAD 自动导入")
            self.assertTrue(hasattr(app, "order_var"))
            self.assertTrue(hasattr(app, "results_list"))
            self.assertEqual(app.material_root_var.get(), "C:/materials")
            self.assertEqual(app.active_profile_var.get(), "EZCAD")
            self.assertEqual(app.profile_path_var.get(), "C:/EZCAD/EzCad2.exe")
            self.assertEqual(len(app.rules), 1)
            self.assertTrue(app.always_on_top_var.get())
        finally:
            root.destroy()

    def test_search_populates_rows_and_default_checks_first_importable(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=0, height=0),
            LayoutRule(keyword="back", x=0, y=0, width=0, height=0),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for name in ("4042176032-1.dxf", "4042176032-1.png", "4042176032-2.dxf"):
                    (Path(tmp) / name).write_bytes(b"fake")
                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

            self.assertEqual(len(app.matches), 3)
            self.assertEqual(len(app.rows), 3)
            # Only the first importable file is ticked by default.
            self.assertEqual(app.checked, {0})
        finally:
            root.destroy()

    def test_unsupported_rows_are_disabled_and_not_checked(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "A123_front.png").write_bytes(b"fake")
                (Path(tmp) / "A123_side.txt").write_text("x", encoding="utf-8")
                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

            importable = [m.is_importable for m in app.matches]
            self.assertIn(True, importable)
            self.assertIn(False, importable)
            # The unsupported file is never auto-checked.
            for index, match in enumerate(app.matches):
                if not match.is_importable:
                    self.assertNotIn(index, app.checked)
        finally:
            root.destroy()

    def test_select_all_checks_every_importable_row(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "A123_front.png").write_bytes(b"fake")
                (Path(tmp) / "A123_side.txt").write_text("x", encoding="utf-8")
                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

                app.select_all_results()

            importable_indices = {i for i, m in enumerate(app.matches) if m.is_importable}
            self.assertEqual(app.checked, importable_indices)
        finally:
            root.destroy()

    def test_duplicate_filenames_are_flagged(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "sub1").mkdir()
                (Path(tmp) / "sub2").mkdir()
                (Path(tmp) / "sub1" / "A123-1.png").write_bytes(b"fake")
                (Path(tmp) / "sub2" / "A123-1.png").write_bytes(b"fake")
                (Path(tmp) / "A123-2.png").write_bytes(b"fake")
                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

            dup_names = [
                Path(app.matches[r["index"]].material.path).name for r in app.rows if r["duplicate"]
            ]
            self.assertEqual(dup_names, ["A123-1.png", "A123-1.png"])
        finally:
            root.destroy()

    # ----- scanner / search --------------------------------------------
    def test_scanner_enter_runs_search_and_stops_default_handling(self):
        root, app = self._build_app()
        try:
            calls = []
            app.search_materials = lambda: calls.append(app.order_var.get())
            app.order_var.set("4042176032")
            self.assertEqual(app._search_from_order_entry(None), "break")
            self.assertEqual(calls, ["4042176032"])
        finally:
            root.destroy()

    # ----- confirmation + import ---------------------------------------
    def test_confirmation_summary_has_path_type_and_rule_but_no_coords(self):
        root, app = self._build_app()
        try:
            match = self._run_successful_search(app)
            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=False) as askokcancel,
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation,
            ):
                app.confirm_and_import()

            message = askokcancel.call_args.args[1]
            self.assertIn(match.material.path, message)
            self.assertIn(match.material.file_type.value, message)
            self.assertIn(match.rule.keyword, message)
            self.assertNotIn("x=", message)
            save_settings.assert_not_called()
            build_import_actions.assert_not_called()
            automation.assert_not_called()
        finally:
            root.destroy()

    def test_stale_order_number_blocks_import(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            app.order_var.set("B456")
            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
            ):
                app.confirm_and_import()
            showwarning.assert_called_once()
            self.assertEqual(showwarning.call_args.args[0], STALE_TITLE)
            askokcancel.assert_not_called()
        finally:
            root.destroy()

    def test_stale_material_root_blocks_import(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            app.material_root_var.set("C:/other")
            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
            ):
                app.confirm_and_import()
            showwarning.assert_called_once()
            self.assertEqual(showwarning.call_args.args[0], STALE_TITLE)
            askokcancel.assert_not_called()
        finally:
            root.destroy()

    def test_stale_rules_block_import(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            app.rules = [LayoutRule(keyword="back", x=0, y=0, width=0, height=0, note="changed")]
            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
            ):
                app.confirm_and_import()
            showwarning.assert_called_once()
            self.assertEqual(showwarning.call_args.args[0], STALE_TITLE)
            askokcancel.assert_not_called()
        finally:
            root.destroy()

    def test_confirm_and_import_invokes_automation_for_checked(self):
        root, app = self._build_app()
        try:
            match = self._run_successful_search(app)
            action = ImportAction(file_path=match.material.path, file_type=match.material.file_type, hotkey="ctrl+w")
            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showinfo") as showinfo,
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
                patch("ezcad_auto_layout.app.build_import_actions", return_value=[action]) as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                automation = automation_class.return_value
                app.confirm_and_import()

            save_settings.assert_called_once()
            self.assertEqual(build_import_actions.call_args.args[0], [match])
            self.assertEqual(build_import_actions.call_args.args[1:], ("ctrl+b", "ctrl+w"))
            automation_class.assert_called_once_with("C:/EZCAD/EzCad2.exe")
            automation.ensure_started.assert_called_once()
            automation.import_files.assert_called_once_with([action], auto_center=False)
            showinfo.assert_not_called()
            self.assertIn("已导入", app.status_label.cget("text"))
        finally:
            root.destroy()

    def test_active_profile_drives_exe_and_hotkeys(self):
        root, app = self._build_app()
        try:
            app.profiles.append(
                EngravingProfile(name="LightBurn", exe_path="C:/lb/LightBurn.exe", vector_hotkey="ctrl+i", bitmap_hotkey="ctrl+u")
            )
            app.active_profile_var.set("LightBurn")
            self._run_successful_search(app)
            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                app.confirm_and_import()
            self.assertEqual(build_import_actions.call_args.args[1:], ("ctrl+i", "ctrl+u"))
            automation_class.assert_called_once_with("C:/lb/LightBurn.exe")
        finally:
            root.destroy()

    def test_import_prompts_to_open_software_when_window_missing(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.build_import_actions", return_value=[]),
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                automation = automation_class.return_value
                automation.ensure_started.side_effect = EngravingWindowNotFound("C:/EZCAD/EzCad2.exe")
                app.confirm_and_import()
            showwarning.assert_called_once()
            self.assertIn("EzCad2.exe", showwarning.call_args.args[1])
            automation.import_files.assert_not_called()
        finally:
            root.destroy()

    def test_import_requires_checked_materials(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            app.checked = set()
            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
            ):
                app.confirm_and_import()
            showwarning.assert_called_once()
            askokcancel.assert_not_called()
            build_import_actions.assert_not_called()
        finally:
            root.destroy()

    def test_only_checked_materials_are_imported(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=0, height=0),
            LayoutRule(keyword="back", x=0, y=0, width=0, height=0),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for name in ("4042176032-1.dxf", "4042176032-1.png", "4042176032-2.svg"):
                    (Path(tmp) / name).write_bytes(b"fake")
                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

                app.checked.add(2)  # default first + the third

                with (
                    patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                    patch("ezcad_auto_layout.app.save_settings"),
                    patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                    patch("ezcad_auto_layout.app.EzcadAutomation"),
                ):
                    app.confirm_and_import()

                selected = build_import_actions.call_args.args[0]
                self.assertEqual({m.material.path for m in selected}, {app.matches[0].material.path, app.matches[2].material.path})
        finally:
            root.destroy()

    def test_unselected_unsupported_does_not_block_checked_import(self):
        root, app = self._build_app()
        try:
            ready = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
            unsupported = MaterialFile(path="C:/materials/A123_notes.txt", file_type=FileType.UNSUPPORTED)
            app.matches = [LayoutMatch(ready, app.rules[0]), LayoutMatch(unsupported, None)]
            app.order_var.set("A123")
            app.material_root_var.set("C:/materials")
            app.last_search_order = "A123"
            app.last_material_root = "C:/materials"
            app.last_rule_signature = app._rule_signature(app.rules)
            app._refresh_results()  # default-checks the importable one only

            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                automation = automation_class.return_value
                app.confirm_and_import()

            selected = build_import_actions.call_args.args[0]
            self.assertEqual([m.material.path for m in selected], [ready.path])
            showwarning.assert_not_called()
            automation.import_files.assert_called_once_with(build_import_actions.return_value, auto_center=False)
        finally:
            root.destroy()

    def test_numbered_order_files_match_table_order_rules(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=0, height=0),
            LayoutRule(keyword="back", x=0, y=0, width=0, height=0),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "4042176032-1.dxf").write_bytes(b"fake")
                (Path(tmp) / "4042176032-2.png").write_bytes(b"fake")
                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

            self.assertEqual([m.rule.keyword for m in app.matches], ["front", "back"])
            self.assertTrue(all(m.is_importable for m in app.matches))
        finally:
            root.destroy()

    def test_bare_order_number_files_are_importable_without_rules(self):
        root, app = self._build_app_with_rules()  # no rules
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "6939729901388.dxf").write_bytes(b"fake")
                (Path(tmp) / "6939729901388.png").write_bytes(b"fake")
                app.order_var.set("6939729901388")
                app.material_root_var.set(tmp)
                app.search_materials()

            self.assertEqual(len(app.matches), 2)
            self.assertTrue(all(m.is_importable for m in app.matches))
            self.assertEqual(app.checked, {0})  # first importable auto-checked
        finally:
            root.destroy()

    # ----- profiles -----------------------------------------------------
    def test_profile_form_validates_then_builds_profile(self):
        root, app = self._build_app()
        try:
            profile = app._profile_from_form("LightBurn", "C:/lb/LightBurn.exe", "ctrl+i", "ctrl+shift+i", None, app.profiles)
            self.assertEqual(profile.name, "LightBurn")
            self.assertEqual(profile.vector_hotkey, "ctrl+i")
            with self.assertRaisesRegex(ValueError, "名称"):
                app._profile_from_form("", "C:/x.exe", "ctrl+b", "ctrl+w", None, app.profiles)
            with self.assertRaisesRegex(ValueError, "路径"):
                app._profile_from_form("X", "  ", "ctrl+b", "ctrl+w", None, app.profiles)
            with self.assertRaisesRegex(ValueError, "快捷键"):
                app._profile_from_form("X", "C:/x.exe", "ctrl+nope", "ctrl+w", None, app.profiles)
            with self.assertRaisesRegex(ValueError, "同名"):
                app._profile_from_form("EZCAD", "C:/x.exe", "ctrl+b", "ctrl+w", None, app.profiles)
        finally:
            root.destroy()

    # ----- preview ------------------------------------------------------
    def test_vector_preview_falls_back_to_sibling_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            vector = Path(tmp) / "4042176032-1.dxf"
            bitmap = Path(tmp) / "4042176032-1.png"
            vector.write_bytes(b"fake")
            bitmap.write_bytes(b"fake")
            self.assertEqual(AutoLayoutApp._resolve_preview_source(vector, FileType.VECTOR), bitmap)
            lonely = Path(tmp) / "4042176032-2.dxf"
            lonely.write_bytes(b"fake")
            self.assertIsNone(AutoLayoutApp._resolve_preview_source(lonely, FileType.VECTOR))

    @unittest.skipIf(Image is None, "Pillow is not installed")
    def test_preview_shows_image_and_file_info_for_selected_row(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                bitmap = Path(tmp) / "A123_front.png"
                Image.new("RGB", (20, 20), "red").save(bitmap)
                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

                app.selected_index = 0
                app._update_preview()

                self.assertIsNotNone(app._preview_photo)
                info = app.preview_info_label.cget("text")
                self.assertIn("A123_front.png", info)
                self.assertIn("大小", info)
                self.assertIn("修改", info)
        finally:
            root.destroy()

    # ----- status line --------------------------------------------------
    def test_status_warns_when_a_rule_matches_no_material(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=0, height=0),
            LayoutRule(keyword="back", x=0, y=0, width=0, height=0),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "4042176032-1.dxf").write_bytes(b"fake")
                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()
            text = app.status_label.cget("text")
            self.assertIn("back", text)
            self.assertIn("漏件", text)
        finally:
            root.destroy()

    def test_status_reports_success_when_every_rule_matches(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=0, height=0),
            LayoutRule(keyword="back", x=0, y=0, width=0, height=0),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "4042176032-1.dxf").write_bytes(b"fake")
                (Path(tmp) / "4042176032-2.png").write_bytes(b"fake")
                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()
            text = app.status_label.cget("text")
            self.assertIn("已找到", text)
            self.assertNotIn("漏件", text)
        finally:
            root.destroy()

    def test_polluted_order_scan_still_finds_both_sides(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=0, height=0),
            LayoutRule(keyword="back", x=0, y=0, width=0, height=0),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "1~4042176032-1.dxf").write_bytes(b"fake")
                (Path(tmp) / "1~4042176032-2.dxf").write_bytes(b"fake")
                app.order_var.set("1~4042176032-1")
                app.material_root_var.set(tmp)
                app.search_materials()
            self.assertEqual(len(app.matches), 2)
            self.assertNotIn("漏件", app.status_label.cget("text"))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
