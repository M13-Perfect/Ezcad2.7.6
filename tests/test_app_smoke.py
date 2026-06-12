import tkinter as tk
import tempfile
import unittest
from unittest.mock import patch

from ezcad_auto_layout.app import AutoLayoutApp
from ezcad_auto_layout.config import Settings
from ezcad_auto_layout.ezcad_automation import ImportAction
from ezcad_auto_layout.models import FileType, LayoutMatch, LayoutRule, MaterialFile


STALE_TITLE = "\u641c\u7d22\u7ed3\u679c\u5df2\u8fc7\u671f"


class AutoLayoutAppSmokeTests(unittest.TestCase):
    def _settings(self) -> Settings:
        return Settings(
            ezcad_exe="C:/EZCAD/EzCad2.exe",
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

    def test_tk_root_constructs_app_with_isolated_settings_and_tables(self):
        root, app = self._build_app()
        try:
            self.assertEqual(root.title(), "EZCAD Auto Layout")
            self.assertTrue(hasattr(app, "order_var"))
            self.assertTrue(hasattr(app, "material_root_var"))
            self.assertTrue(hasattr(app, "results_tree"))
            self.assertTrue(hasattr(app, "rules_tree"))
            self.assertEqual(app.material_root_var.get(), "C:/materials")
            self.assertEqual(app.ezcad_exe_var.get(), "C:/EZCAD/EzCad2.exe")
            self.assertEqual(len(app.rules_tree.get_children()), 1)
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
            statuses = {row[7] for row in rows}
            self.assertEqual(statuses, {"ready", "unsupported"})
            self.assertEqual(app.last_search_order, "A123")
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
            build_import_actions.assert_called_once_with(app.matches)
            automation_class.assert_called_once_with("C:/EZCAD/EzCad2.exe")
            automation.ensure_started.assert_called_once()
            automation.import_files.assert_called_once_with([action])
            showinfo.assert_called_once()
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


if __name__ == "__main__":
    unittest.main()
