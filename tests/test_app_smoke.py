import tkinter as tk
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from PIL import Image
except ImportError:
    Image = None

from ezcad_auto_layout.app import AutoLayoutApp
from ezcad_auto_layout.config import EngravingProfile, Settings
from ezcad_auto_layout.ezcad_automation import EngravingWindowNotFound, ImportAction
from ezcad_auto_layout.models import FileType, LayoutMatch, LayoutRule, MaterialFile


def _profiles():
    return [
        EngravingProfile(
            name="EZCAD",
            exe_path="C:/EZCAD/EzCad2.exe",
            vector_hotkey="ctrl+b",
            bitmap_hotkey="ctrl+w",
        )
    ]


STALE_TITLE = "\u641c\u7d22\u7ed3\u679c\u5df2\u8fc7\u671f"
RULE_COLUMN = 2
X_COLUMN = 3
STATUS_COLUMN = 8


class AutoLayoutAppSmokeTests(unittest.TestCase):
    def _settings(self) -> Settings:
        return Settings(
            material_root="C:/materials",
            rules=[
                LayoutRule(
                    keyword="front",
                    x=1.0,
                    y=2.0,
                    width=3.0,
                    height=4.0,
                    rotation=5.0,
                    note="test rule",
                )
            ],
            profiles=_profiles(),
            active_profile="EZCAD",
        )

    def _build_app(self) -> tuple[tk.Tk, AutoLayoutApp]:
        root = tk.Tk()
        root.withdraw()
        with patch("ezcad_auto_layout.app.load_settings", return_value=self._settings()):
            app = AutoLayoutApp(root)
        return root, app

    def _run_successful_search(self, app: AutoLayoutApp) -> LayoutMatch:
        material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
        rule = self._settings().rules[0]
        match = LayoutMatch(material=material, rule=rule)
        app.order_var.set("A123")
        app.material_root_var.set("C:/materials")
        with (
            patch("ezcad_auto_layout.app.find_materials", return_value=[material]),
            patch("ezcad_auto_layout.app.apply_layout_rules", return_value=[match]),
        ):
            app.search_materials()
        return match

    def _uncheck_all_results(self, app: AutoLayoutApp) -> None:
        for item in list(app.checked_items):
            app._toggle_import_check(item)

    def test_tk_root_constructs_app_with_isolated_settings_and_tables(self):
        root, app = self._build_app()
        try:
            self.assertEqual(root.title(), "EZCAD Auto Layout")
            self.assertTrue(hasattr(app, "order_var"))
            self.assertTrue(hasattr(app, "material_root_var"))
            self.assertTrue(hasattr(app, "results_tree"))
            self.assertTrue(hasattr(app, "rules_tree"))
            self.assertEqual(app.material_root_var.get(), "C:/materials")
            self.assertEqual(app.active_profile_var.get(), "EZCAD")
            self.assertEqual(app.profile_path_var.get(), "C:/EZCAD/EzCad2.exe")
            self.assertEqual(len(app.rules_tree.get_children()), 1)
        finally:
            root.destroy()

    def test_results_table_has_import_checkbox_column_and_preview_selection(self):
        root, app = self._build_app()
        try:
            self.assertEqual(str(app.results_tree.cget("selectmode")), "browse")
            self.assertIn("import", app.results_tree.cget("columns"))
            self.assertTrue(str(app.results_tree.bind("<<TreeviewSelect>>")))
            self.assertFalse(str(app.results_tree.bind("<B1-Motion>")))
        finally:
            root.destroy()

    def test_search_button_sits_in_form_row_zero_next_to_order_entry(self):
        root, app = self._build_app()
        try:
            self.assertEqual(app.search_button.cget("text"), "搜索")
            info = app.search_button.grid_info()
            self.assertEqual(int(info["row"]), 0)
            self.assertEqual(int(info["column"]), 2)
        finally:
            root.destroy()

    def test_search_selects_order_text_so_next_scan_overwrites(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            self.assertTrue(app.order_entry.selection_present())
            self.assertEqual(app.order_entry.selection_get(), "A123")
        finally:
            root.destroy()

    def test_order_entry_binds_main_and_keypad_enter_for_scanner_suffix(self):
        root, app = self._build_app()
        try:
            self.assertTrue(str(app.order_entry.bind("<Return>")))
            self.assertTrue(str(app.order_entry.bind("<KP_Enter>")))
        finally:
            root.destroy()

    def test_scanner_enter_event_runs_search_and_stops_default_entry_handling(self):
        root, app = self._build_app()
        try:
            calls = []

            def record_search() -> None:
                calls.append(app.order_var.get())

            app.search_materials = record_search
            app.order_var.set("4042176032")

            self.assertEqual(app._search_from_order_entry(None), "break")
            self.assertEqual(calls, ["4042176032"])
        finally:
            root.destroy()

    def test_confirmation_summary_contains_full_path_import_type_rule_and_position(self):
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
            self.assertIn("x=1", message)
            self.assertIn("y=2", message)
            self.assertIn("width=3", message)
            self.assertIn("height=4", message)
            self.assertIn("rotation=5", message)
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
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation,
            ):
                app.confirm_and_import()

            showwarning.assert_called_once()
            self.assertEqual(showwarning.call_args.args[0], STALE_TITLE)
            askokcancel.assert_not_called()
            save_settings.assert_not_called()
            build_import_actions.assert_not_called()
            automation.assert_not_called()
        finally:
            root.destroy()

    def test_stale_material_root_blocks_import(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            app.material_root_var.set("C:/other-materials")

            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation,
            ):
                app.confirm_and_import()

            showwarning.assert_called_once()
            self.assertEqual(showwarning.call_args.args[0], STALE_TITLE)
            askokcancel.assert_not_called()
            save_settings.assert_not_called()
            build_import_actions.assert_not_called()
            automation.assert_not_called()
        finally:
            root.destroy()

    def test_stale_rules_block_import_after_successful_search(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            rule_item = app.rules_tree.get_children()[0]
            app.rules_tree.item(rule_item, values=("back", "1", "2", "3", "4", "5", "test rule"))

            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation,
            ):
                app.confirm_and_import()

            showwarning.assert_called_once()
            self.assertEqual(showwarning.call_args.args[0], STALE_TITLE)
            askokcancel.assert_not_called()
            save_settings.assert_not_called()
            build_import_actions.assert_not_called()
            automation.assert_not_called()
        finally:
            root.destroy()

    def test_search_materials_populates_ready_and_blocked_rows(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                front = f"{tmp}/A123_front.png"
                side = f"{tmp}/A123_side.txt"
                with open(front, "wb") as handle:
                    handle.write(b"fake")
                with open(side, "w", encoding="utf-8") as handle:
                    handle.write("fake")

                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

            rows = [app.results_tree.item(item, "values") for item in app.results_tree.get_children()]
            self.assertEqual(len(rows), 2)
            statuses = {row[STATUS_COLUMN] for row in rows}
            self.assertEqual(statuses, {"ready", "unsupported"})
            self.assertEqual(app.last_search_order, "A123")

            items = app.results_tree.get_children()
            checks = {app.results_tree.set(item, "import") for item in items}
            self.assertEqual(checks, {"☑", "☐"})
            ready_items = [
                item
                for item in items
                if app.results_tree.set(item, "status") == "ready"
            ]
            # Only the first ready row is checked by default.
            self.assertEqual(app.checked_items, {ready_items[0]})
        finally:
            root.destroy()

    def test_default_checks_only_the_first_ready_row(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=10, height=10),
            LayoutRule(keyword="back", x=20, y=0, width=10, height=10),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for name in ("4042176032-1.dxf", "4042176032-1.png", "4042176032-2.dxf"):
                    (Path(tmp) / name).write_bytes(b"fake")

                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

            items = app.results_tree.get_children()
            self.assertEqual(len(items), 3)
            self.assertEqual(app.checked_items, {items[0]})
            self.assertEqual(app.results_tree.set(items[0], "import"), "☑")
            self.assertEqual(
                {app.results_tree.set(item, "import") for item in items[1:]},
                {"☐"},
            )
        finally:
            root.destroy()

    def test_type_column_shows_file_extension(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=10, height=10),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for name in ("4042176032-1.dxf", "4042176032-1.png", "4042176032-1.svg"):
                    (Path(tmp) / name).write_bytes(b"fake")

                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

            types = [app.results_tree.set(item, "type") for item in app.results_tree.get_children()]
            self.assertEqual(types, ["dxf", "png", "svg"])
        finally:
            root.destroy()

    def test_confirm_and_import_invokes_automation_after_confirmation(self):
        root, app = self._build_app()
        try:
            match = self._run_successful_search(app)
            action = ImportAction(
                file_path=match.material.path,
                file_type=match.material.file_type,
                hotkey=("ctrl", "w"),
            )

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
            build_import_actions.assert_called_once_with(app.matches, "ctrl+b", "ctrl+w")
            automation_class.assert_called_once_with("C:/EZCAD/EzCad2.exe")
            automation.ensure_started.assert_called_once()
            automation.import_files.assert_called_once_with([action])
            # Success stays in the engraving software: no modal popup, just a
            # quiet status note in this window.
            showinfo.assert_not_called()
            self.assertIn("已导入", app.status_label.cget("text"))
        finally:
            root.destroy()

    def test_profile_form_validates_then_builds_profile(self):
        root, app = self._build_app()
        try:
            profile = app._profile_from_form(
                "LightBurn", "C:/lb/LightBurn.exe", "ctrl+i", "ctrl+shift+i", None
            )
            self.assertEqual(profile.name, "LightBurn")
            self.assertEqual(profile.exe_path, "C:/lb/LightBurn.exe")
            self.assertEqual(profile.vector_hotkey, "ctrl+i")
            self.assertEqual(profile.bitmap_hotkey, "ctrl+shift+i")

            with self.assertRaisesRegex(ValueError, "名称"):
                app._profile_from_form("", "C:/x.exe", "ctrl+b", "ctrl+w", None)
            with self.assertRaisesRegex(ValueError, "路径"):
                app._profile_from_form("X", "  ", "ctrl+b", "ctrl+w", None)
            with self.assertRaisesRegex(ValueError, "快捷键"):
                app._profile_from_form("X", "C:/x.exe", "ctrl+nope", "ctrl+w", None)
            with self.assertRaisesRegex(ValueError, "同名"):
                app._profile_from_form("EZCAD", "C:/x.exe", "ctrl+b", "ctrl+w", None)
        finally:
            root.destroy()

    def test_active_profile_drives_import_exe_and_hotkeys(self):
        root, app = self._build_app()
        try:
            app.profiles.append(
                EngravingProfile(
                    name="LightBurn",
                    exe_path="C:/lb/LightBurn.exe",
                    vector_hotkey="ctrl+i",
                    bitmap_hotkey="ctrl+u",
                )
            )
            app.active_profile_var.set("LightBurn")
            self._run_successful_search(app)

            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                app.confirm_and_import()

            build_import_actions.assert_called_once_with(app.matches, "ctrl+i", "ctrl+u")
            automation_class.assert_called_once_with("C:/lb/LightBurn.exe")
        finally:
            root.destroy()

    def test_import_prompts_to_open_software_when_window_missing(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)

            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showinfo") as showinfo,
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
            showinfo.assert_not_called()
        finally:
            root.destroy()

    def test_confirm_and_import_requires_checked_materials(self):
        root, app = self._build_app()
        try:
            self._run_successful_search(app)
            self._uncheck_all_results(app)

            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True) as askokcancel,
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                app.confirm_and_import()

            showwarning.assert_called_once()
            askokcancel.assert_not_called()
            save_settings.assert_not_called()
            build_import_actions.assert_not_called()
            automation_class.assert_not_called()
        finally:
            root.destroy()

    def test_confirm_and_import_only_imports_checked_materials(self):
        settings = Settings(
            material_root="C:/materials",
            rules=[
                LayoutRule(keyword="front", x=0, y=0, width=10, height=10),
                LayoutRule(keyword="back", x=20, y=0, width=10, height=10),
            ],
            profiles=_profiles(),
            active_profile="EZCAD",
        )
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("ezcad_auto_layout.app.load_settings", return_value=settings):
                app = AutoLayoutApp(root)
            with tempfile.TemporaryDirectory() as tmp:
                first = f"{tmp}/4042176032-1.dxf"
                second = f"{tmp}/4042176032-1.png"
                third = f"{tmp}/4042176032-2.svg"
                for path in (first, second, third):
                    with open(path, "wb") as handle:
                        handle.write(b"fake")

                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

            result_items = app.results_tree.get_children()
            # Default checks only the first row (first); also tick the third.
            app._toggle_import_check(result_items[2])

            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                automation = automation_class.return_value
                app.confirm_and_import()

            selected_matches = build_import_actions.call_args.args[0]
            self.assertEqual(
                [Path(match.material.path).name for match in selected_matches],
                [Path(first).name, Path(third).name],
            )
            automation.import_files.assert_called_once_with(build_import_actions.return_value)
        finally:
            root.destroy()

    def test_unselected_blocked_materials_do_not_block_selected_ready_imports(self):
        root, app = self._build_app()
        try:
            ready_material = MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)
            unsupported_material = MaterialFile(path="C:/materials/A123_notes.txt", file_type=FileType.UNSUPPORTED)
            rule = self._settings().rules[0]
            app.matches = [
                LayoutMatch(material=ready_material, rule=rule),
                LayoutMatch(material=unsupported_material, rule=None),
            ]
            app.order_var.set("A123")
            app.material_root_var.set("C:/materials")
            app.last_search_order = "A123"
            app.last_material_root = "C:/materials"
            app.last_rule_signature = app._rule_signature(app._rules_from_table())
            app._refresh_results()

            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.build_import_actions") as build_import_actions,
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                automation = automation_class.return_value
                app.confirm_and_import()

            selected_matches = build_import_actions.call_args.args[0]
            self.assertEqual([match.material.path for match in selected_matches], [ready_material.path])
            showwarning.assert_not_called()
            automation.import_files.assert_called_once_with(build_import_actions.return_value)
        finally:
            root.destroy()

    def test_numbered_order_files_are_ready_and_importable_with_table_order_rules(self):
        settings = Settings(
            material_root="C:/materials",
            rules=[
                LayoutRule(keyword="front", x=0, y=0, width=10, height=10, note="front sample"),
                LayoutRule(keyword="back", x=20, y=0, width=10, height=10, note="back sample"),
            ],
            profiles=_profiles(),
            active_profile="EZCAD",
        )
        root = tk.Tk()
        root.withdraw()
        try:
            with patch("ezcad_auto_layout.app.load_settings", return_value=settings):
                app = AutoLayoutApp(root)
            with tempfile.TemporaryDirectory() as tmp:
                first = f"{tmp}/4042176032-1.dxf"
                second = f"{tmp}/4042176032-2.png"
                with open(first, "wb") as handle:
                    handle.write(b"fake")
                with open(second, "wb") as handle:
                    handle.write(b"fake")

                app.order_var.set("4042176032")
                app.material_root_var.set(tmp)
                app.search_materials()

            rows = [app.results_tree.item(item, "values") for item in app.results_tree.get_children()]
            self.assertEqual([row[RULE_COLUMN] for row in rows], ["front", "back"])
            self.assertEqual({row[STATUS_COLUMN] for row in rows}, {"ready"})

            # Default checks only the first row; tick the second to import both.
            app._toggle_import_check(app.results_tree.get_children()[1])

            with (
                patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=True),
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.save_settings"),
                patch("ezcad_auto_layout.app.EzcadAutomation") as automation_class,
            ):
                automation = automation_class.return_value
                app.confirm_and_import()

            actions = automation.import_files.call_args.args[0]
            self.assertEqual(len(actions), 2)
            self.assertEqual(actions[0].file_type, FileType.VECTOR)
            self.assertEqual(actions[1].file_type, FileType.BITMAP)
        finally:
            root.destroy()

    def test_blank_rule_keyword_is_rejected_before_save(self):
        root, app = self._build_app()
        try:
            rule_item = app.rules_tree.get_children()[0]
            app.rules_tree.item(rule_item, values=("", "1", "2", "3", "4", "5", "test rule"))

            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
            ):
                app.save_rules()

            showwarning.assert_called_once()
            self.assertIn("关键词", showwarning.call_args.args[1])
            save_settings.assert_not_called()
        finally:
            root.destroy()

    def test_non_positive_rule_dimensions_are_rejected_before_save(self):
        root, app = self._build_app()
        try:
            rule_item = app.rules_tree.get_children()[0]
            app.rules_tree.item(rule_item, values=("front", "1", "2", "0", "4", "5", "test rule"))

            with (
                patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                patch("ezcad_auto_layout.app.messagebox.showinfo"),
                patch("ezcad_auto_layout.app.save_settings") as save_settings,
            ):
                app.save_rules()

            showwarning.assert_called_once()
            self.assertIn("宽高", showwarning.call_args.args[1])
            save_settings.assert_not_called()
        finally:
            root.destroy()

    def test_rule_changes_reapply_to_results_without_research(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                front = f"{tmp}/A123_front.png"
                with open(front, "wb") as handle:
                    handle.write(b"fake")

                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

                rule_item = app.rules_tree.get_children()[0]
                app.rules_tree.item(rule_item, values=("front", "7", "2", "3", "4", "5", "test rule"))
                app._on_rules_changed()

                row = app.results_tree.item(app.results_tree.get_children()[0], "values")
                self.assertEqual(row[X_COLUMN], "7")

                with (
                    patch("ezcad_auto_layout.app.messagebox.askokcancel", return_value=False) as askokcancel,
                    patch("ezcad_auto_layout.app.messagebox.showwarning") as showwarning,
                    patch("ezcad_auto_layout.app.save_settings"),
                ):
                    app.confirm_and_import()

                showwarning.assert_not_called()
                askokcancel.assert_called_once()
        finally:
            root.destroy()

    def test_rules_tree_supports_double_click_editing(self):
        root, app = self._build_app()
        try:
            self.assertTrue(str(app.rules_tree.bind("<Double-1>")))
            self.assertTrue(hasattr(app, "edit_selected_rule"))
        finally:
            root.destroy()

    def test_vector_preview_falls_back_to_sibling_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            vector = Path(tmp) / "4042176032-1.dxf"
            bitmap = Path(tmp) / "4042176032-1.png"
            vector.write_bytes(b"fake")
            bitmap.write_bytes(b"fake")

            source = AutoLayoutApp._resolve_preview_source(vector, FileType.VECTOR)
            self.assertEqual(source, bitmap)

            lonely = Path(tmp) / "4042176032-2.dxf"
            lonely.write_bytes(b"fake")
            self.assertIsNone(AutoLayoutApp._resolve_preview_source(lonely, FileType.VECTOR))

    def test_duplicate_filenames_are_highlighted(self):
        root, app = self._build_app()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                sub1 = Path(tmp) / "sub1"
                sub2 = Path(tmp) / "sub2"
                sub1.mkdir()
                sub2.mkdir()
                (sub1 / "A123-1.png").write_bytes(b"fake")
                (sub2 / "A123-1.png").write_bytes(b"fake")
                (Path(tmp) / "A123-2.png").write_bytes(b"fake")

                app.order_var.set("A123")
                app.material_root_var.set(tmp)
                app.search_materials()

            rows = [
                (app.results_tree.set(item, "name"), app.results_tree.item(item, "tags"))
                for item in app.results_tree.get_children()
            ]
            duplicate_rows = [name for name, tags in rows if "duplicate" in tags]
            self.assertEqual(duplicate_rows, ["A123-1.png", "A123-1.png"])
            unique_tags = next(tags for name, tags in rows if name == "A123-2.png")
            self.assertNotIn("duplicate", unique_tags)
        finally:
            root.destroy()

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

                first = app.results_tree.get_children()[0]
                app.results_tree.selection_set(first)
                app._update_preview()

                self.assertIsNotNone(app._preview_photo)
                info = app.preview_info_label.cget("text")
                self.assertIn("A123_front.png", info)
                self.assertIn("大小", info)
                self.assertIn("修改", info)
        finally:
            root.destroy()

    def _build_app_with_rules(self, *rules: LayoutRule) -> tuple[tk.Tk, AutoLayoutApp]:
        settings = Settings(
            material_root="C:/materials",
            rules=list(rules),
            profiles=_profiles(),
            active_profile="EZCAD",
        )
        root = tk.Tk()
        root.withdraw()
        with patch("ezcad_auto_layout.app.load_settings", return_value=settings):
            app = AutoLayoutApp(root)
        return root, app

    def test_status_warns_when_a_rule_matches_no_material(self):
        root, app = self._build_app_with_rules(
            LayoutRule(keyword="front", x=0, y=0, width=10, height=10),
            LayoutRule(keyword="back", x=20, y=0, width=10, height=10),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                # Only the front (-1) side exists; the back (-2) side is missing.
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
            LayoutRule(keyword="front", x=0, y=0, width=10, height=10),
            LayoutRule(keyword="back", x=20, y=0, width=10, height=10),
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
            LayoutRule(keyword="front", x=0, y=0, width=10, height=10),
            LayoutRule(keyword="back", x=20, y=0, width=10, height=10),
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "1~4042176032-1.dxf").write_bytes(b"fake")
                (Path(tmp) / "1~4042176032-2.dxf").write_bytes(b"fake")
                # Scanner fed the whole label including quantity prefix and -1 suffix.
                app.order_var.set("1~4042176032-1")
                app.material_root_var.set(tmp)
                app.search_materials()

            # Both sides found despite the polluted scan, so no missing-side warning.
            self.assertEqual(len(app.results_tree.get_children()), 2)
            self.assertNotIn("漏件", app.status_label.cget("text"))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
