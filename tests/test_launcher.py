import unittest
from pathlib import Path


class LauncherTests(unittest.TestCase):
    def test_windows_launcher_uses_available_pythonw(self):
        launcher = Path("run_app.bat")

        self.assertTrue(launcher.exists())
        content = launcher.read_text(encoding="utf-8")
        self.assertIn(r"C:\msys64\ucrt64\bin\pythonw.exe", content)
        self.assertIn("main.py", content)


if __name__ == "__main__":
    unittest.main()
