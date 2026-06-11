import tkinter as tk
import unittest

from ezcad_auto_layout.app import AutoLayoutApp
from ezcad_auto_layout.config import DEFAULT_CONFIG_PATH, DEFAULT_SETTINGS, load_settings


class AutoLayoutAppSmokeTests(unittest.TestCase):
    def test_tk_root_constructs_app_with_settings_and_tables(self):
        root = tk.Tk()
        try:
            root.withdraw()
            app = AutoLayoutApp(root)
            settings = load_settings(DEFAULT_CONFIG_PATH)

            self.assertEqual(root.title(), "EZCAD Auto Layout")
            self.assertTrue(hasattr(app, "order_var"))
            self.assertTrue(hasattr(app, "material_root_var"))
            self.assertTrue(hasattr(app, "results_tree"))
            self.assertTrue(hasattr(app, "rules_tree"))
            self.assertEqual(app.material_root_var.get(), settings.material_root)
            self.assertEqual(app.ezcad_exe_var.get(), settings.ezcad_exe)
            self.assertGreaterEqual(
                len(app.rules_tree.get_children()),
                len(DEFAULT_SETTINGS.rules),
            )
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
