# EZCAD Auto Layout Tool Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Windows desktop tool that scans an order number, finds matching material files, applies filename-based layout rules, shows a confirmation dialog, and imports the selected files into EZCAD 2.7.6.

**Architecture:** Use a small Python standard-library application with focused modules for config, material search, rule matching, EZCAD automation, and Tkinter UI. Keep EZCAD automation isolated so the search and layout workflow remains testable without launching EZCAD.

**Tech Stack:** Python 3, Tkinter, unittest, JSON, pathlib, subprocess, ctypes on Windows.

---

## File Structure

- Create `main.py`: desktop app entry point.
- Create `ezcad_auto_layout/__init__.py`: package marker and version.
- Create `ezcad_auto_layout/models.py`: dataclasses and supported extension constants.
- Create `ezcad_auto_layout/config.py`: load/save settings JSON.
- Create `ezcad_auto_layout/search.py`: recursive material search and file type classification.
- Create `ezcad_auto_layout/rules.py`: filename keyword rule matching and blocked-row detection.
- Create `ezcad_auto_layout/ezcad_automation.py`: launch EZCAD, focus window, send import shortcuts, fill file dialog.
- Create `ezcad_auto_layout/app.py`: Tkinter interface and user workflow.
- Create `tests/test_models.py`: model and extension classification tests.
- Create `tests/test_config.py`: settings load/save tests.
- Create `tests/test_search.py`: material search tests.
- Create `tests/test_rules.py`: layout rule tests.
- Create `tests/test_automation.py`: import shortcut/action tests without launching EZCAD.
- Create `tests/test_app_smoke.py`: GUI construction smoke test.
- Create `config/settings.json`: default local settings.

## Default Settings

The first committed settings file contains:

```json
{
  "ezcad_exe": "C:\\Users\\Administrator\\Desktop\\2.7.6定制版\\EzCad2.exe",
  "material_root": "C:\\Users\\Administrator\\Desktop\\ERP\\素材",
  "rules": [
    {
      "keyword": "front",
      "x": 0.0,
      "y": 0.0,
      "width": 10.0,
      "height": 10.0,
      "rotation": 0.0,
      "note": "front sample"
    },
    {
      "keyword": "back",
      "x": 20.0,
      "y": 0.0,
      "width": 10.0,
      "height": 10.0,
      "rotation": 0.0,
      "note": "back sample"
    }
  ]
}
```

---

### Task 1: Package Skeleton And Models

**Files:**
- Create: `ezcad_auto_layout/__init__.py`
- Create: `ezcad_auto_layout/models.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: Write the failing model tests**

Create `tests/test_models.py`:

```python
import unittest

from ezcad_auto_layout.models import (
    BITMAP_EXTENSIONS,
    VECTOR_EXTENSIONS,
    FileType,
    LayoutRule,
    MaterialFile,
    classify_extension,
)


class ModelTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the model test and verify it fails**

Run:

```powershell
python -m unittest tests.test_models -v
```

Expected: fail with `ModuleNotFoundError: No module named 'ezcad_auto_layout'`.

- [ ] **Step 3: Implement package marker**

Create `ezcad_auto_layout/__init__.py`:

```python
"""EZCAD auto layout helper."""

__version__ = "0.1.0"
```

- [ ] **Step 4: Implement models**

Create `ezcad_auto_layout/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class FileType(str, Enum):
    BITMAP = "bitmap"
    VECTOR = "vector"
    UNSUPPORTED = "unsupported"


BITMAP_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"}
VECTOR_EXTENSIONS = {".dxf", ".plt", ".ai", ".svg"}
SUPPORTED_EXTENSIONS = BITMAP_EXTENSIONS | VECTOR_EXTENSIONS


def normalize_extension(extension: str) -> str:
    value = extension.strip().lower()
    if not value:
        return value
    return value if value.startswith(".") else f".{value}"


def classify_extension(extension: str) -> FileType:
    normalized = normalize_extension(extension)
    if normalized in BITMAP_EXTENSIONS:
        return FileType.BITMAP
    if normalized in VECTOR_EXTENSIONS:
        return FileType.VECTOR
    return FileType.UNSUPPORTED


@dataclass(frozen=True)
class LayoutRule:
    keyword: str
    x: float
    y: float
    width: float
    height: float
    rotation: float
    note: str = ""

    @property
    def normalized_keyword(self) -> str:
        return self.keyword.strip().lower()


@dataclass(frozen=True)
class MaterialFile:
    path: str
    file_type: FileType

    @property
    def name(self) -> str:
        return Path(self.path).name


@dataclass(frozen=True)
class LayoutMatch:
    material: MaterialFile
    rule: LayoutRule | None

    @property
    def is_blocked(self) -> bool:
        return self.rule is None or self.material.file_type == FileType.UNSUPPORTED

    @property
    def status(self) -> str:
        if self.material.file_type == FileType.UNSUPPORTED:
            return "unsupported"
        if self.rule is None:
            return "missing rule"
        return "ready"
```

- [ ] **Step 5: Run the model test and verify it passes**

Run:

```powershell
python -m unittest tests.test_models -v
```

Expected: all 4 tests pass.

- [ ] **Step 6: Commit Task 1**

Run:

```powershell
git add ezcad_auto_layout tests/test_models.py
git commit -m "Add auto layout domain models"
```

---

### Task 2: Settings Load And Save

**Files:**
- Create: `config/settings.json`
- Create: `ezcad_auto_layout/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write failing config tests**

Create `tests/test_config.py`:

```python
import json
import tempfile
import unittest
from pathlib import Path

from ezcad_auto_layout.config import DEFAULT_SETTINGS, Settings, load_settings, save_settings


class ConfigTests(unittest.TestCase):
    def test_load_missing_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            settings = load_settings(path)
            self.assertEqual(settings.ezcad_exe, DEFAULT_SETTINGS.ezcad_exe)
            self.assertEqual(settings.material_root, DEFAULT_SETTINGS.material_root)
            self.assertGreaterEqual(len(settings.rules), 1)

    def test_save_and_load_round_trip(self):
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

    def test_load_settings_parses_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text(
                json.dumps(
                    {
                        "ezcad_exe": "C:/EZCAD/EzCad2.exe",
                        "material_root": "C:/materials",
                        "rules": [
                            {"keyword": "logo", "x": 1, "y": 2, "width": 3, "height": 4, "rotation": 5, "note": "Logo"}
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            settings = load_settings(path)
            self.assertEqual(settings.rules[0].keyword, "logo")
            self.assertEqual(settings.rules[0].x, 1.0)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the config test and verify it fails**

Run:

```powershell
python -m unittest tests.test_config -v
```

Expected: fail with `ModuleNotFoundError: No module named 'ezcad_auto_layout.config'`.

- [ ] **Step 3: Implement config module**

Create `ezcad_auto_layout/config.py`:

```python
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .models import LayoutRule


DEFAULT_CONFIG_PATH = Path("config/settings.json")


@dataclass(frozen=True)
class Settings:
    ezcad_exe: str
    material_root: str
    rules: list[LayoutRule] = field(default_factory=list)


DEFAULT_SETTINGS = Settings(
    ezcad_exe=r"C:\Users\Administrator\Desktop\2.7.6定制版\EzCad2.exe",
    material_root=r"C:\Users\Administrator\Desktop\ERP\素材",
    rules=[
        LayoutRule(keyword="front", x=0.0, y=0.0, width=10.0, height=10.0, rotation=0.0, note="front sample"),
        LayoutRule(keyword="back", x=20.0, y=0.0, width=10.0, height=10.0, rotation=0.0, note="back sample"),
    ],
)


def _rule_from_dict(data: dict[str, Any]) -> LayoutRule:
    return LayoutRule(
        keyword=str(data.get("keyword", "")).strip(),
        x=float(data.get("x", 0.0)),
        y=float(data.get("y", 0.0)),
        width=float(data.get("width", 0.0)),
        height=float(data.get("height", 0.0)),
        rotation=float(data.get("rotation", 0.0)),
        note=str(data.get("note", "")),
    )


def _settings_to_dict(settings: Settings) -> dict[str, Any]:
    return {
        "ezcad_exe": settings.ezcad_exe,
        "material_root": settings.material_root,
        "rules": [asdict(rule) for rule in settings.rules],
    }


def load_settings(path: str | Path = DEFAULT_CONFIG_PATH) -> Settings:
    config_path = Path(path)
    if not config_path.exists():
        return DEFAULT_SETTINGS
    data = json.loads(config_path.read_text(encoding="utf-8"))
    rules = [_rule_from_dict(item) for item in data.get("rules", [])]
    return Settings(
        ezcad_exe=str(data.get("ezcad_exe", DEFAULT_SETTINGS.ezcad_exe)),
        material_root=str(data.get("material_root", DEFAULT_SETTINGS.material_root)),
        rules=rules,
    )


def save_settings(path: str | Path, settings: Settings) -> None:
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(_settings_to_dict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
```

- [ ] **Step 4: Add default settings file**

Create `config/settings.json` using the JSON from the Default Settings section.

- [ ] **Step 5: Run config tests**

Run:

```powershell
python -m unittest tests.test_config -v
```

Expected: all 3 tests pass.

- [ ] **Step 6: Commit Task 2**

Run:

```powershell
git add config/settings.json ezcad_auto_layout/config.py tests/test_config.py
git commit -m "Add settings persistence"
```

---

### Task 3: Material Search

**Files:**
- Create: `ezcad_auto_layout/search.py`
- Create: `tests/test_search.py`

- [ ] **Step 1: Write failing search tests**

Create `tests/test_search.py`:

```python
import tempfile
import unittest
from pathlib import Path

from ezcad_auto_layout.models import FileType
from ezcad_auto_layout.search import find_materials


class SearchTests(unittest.TestCase):
    def test_find_materials_matches_order_number_in_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "A123_front.png").write_bytes(b"fake")
            (root / "nested").mkdir()
            (root / "nested" / "A123_back.dxf").write_text("fake", encoding="utf-8")
            (root / "B999_front.png").write_bytes(b"fake")

            results = find_materials(root, "A123")

            self.assertEqual([item.name for item in results], ["A123_front.png", "A123_back.dxf"])
            self.assertEqual(results[0].file_type, FileType.BITMAP)
            self.assertEqual(results[1].file_type, FileType.VECTOR)

    def test_find_materials_includes_unsupported_files_with_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "A123_notes.txt").write_text("fake", encoding="utf-8")

            results = find_materials(root, "A123")

            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].file_type, FileType.UNSUPPORTED)

    def test_find_materials_rejects_empty_order_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                find_materials(Path(tmp), "  ")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the search test and verify it fails**

Run:

```powershell
python -m unittest tests.test_search -v
```

Expected: fail with `ModuleNotFoundError: No module named 'ezcad_auto_layout.search'`.

- [ ] **Step 3: Implement search module**

Create `ezcad_auto_layout/search.py`:

```python
from __future__ import annotations

from pathlib import Path

from .models import MaterialFile, classify_extension


def find_materials(root: str | Path, order_number: str) -> list[MaterialFile]:
    normalized_order = order_number.strip().lower()
    if not normalized_order:
        raise ValueError("order number is required")

    material_root = Path(root)
    if not material_root.exists():
        return []

    matches: list[MaterialFile] = []
    for path in sorted(material_root.rglob("*"), key=lambda item: str(item).lower()):
        if not path.is_file():
            continue
        if normalized_order not in path.name.lower():
            continue
        matches.append(MaterialFile(path=str(path), file_type=classify_extension(path.suffix)))
    return matches
```

- [ ] **Step 4: Run search tests**

Run:

```powershell
python -m unittest tests.test_search -v
```

Expected: all 3 tests pass.

- [ ] **Step 5: Commit Task 3**

Run:

```powershell
git add ezcad_auto_layout/search.py tests/test_search.py
git commit -m "Add material search"
```

---

### Task 4: Layout Rule Matching

**Files:**
- Create: `ezcad_auto_layout/rules.py`
- Create: `tests/test_rules.py`

- [ ] **Step 1: Write failing rule tests**

Create `tests/test_rules.py`:

```python
import unittest

from ezcad_auto_layout.models import FileType, LayoutRule, MaterialFile
from ezcad_auto_layout.rules import apply_layout_rules, has_blocked_matches


class RuleTests(unittest.TestCase):
    def test_apply_layout_rules_matches_filename_keyword(self):
        materials = [MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP)]
        rules = [LayoutRule(keyword="front", x=1, y=2, width=3, height=4, rotation=5)]

        matches = apply_layout_rules(materials, rules)

        self.assertEqual(matches[0].rule, rules[0])
        self.assertEqual(matches[0].status, "ready")

    def test_apply_layout_rules_marks_missing_rule(self):
        materials = [MaterialFile(path="C:/materials/A123_logo.png", file_type=FileType.BITMAP)]
        rules = [LayoutRule(keyword="front", x=1, y=2, width=3, height=4, rotation=5)]

        matches = apply_layout_rules(materials, rules)

        self.assertTrue(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "missing rule")

    def test_unsupported_material_blocks_import_even_with_matching_rule(self):
        materials = [MaterialFile(path="C:/materials/A123_front.txt", file_type=FileType.UNSUPPORTED)]
        rules = [LayoutRule(keyword="front", x=1, y=2, width=3, height=4, rotation=5)]

        matches = apply_layout_rules(materials, rules)

        self.assertTrue(matches[0].is_blocked)
        self.assertEqual(matches[0].status, "unsupported")

    def test_has_blocked_matches_detects_blocked_rows(self):
        materials = [MaterialFile(path="C:/materials/A123_logo.png", file_type=FileType.BITMAP)]
        matches = apply_layout_rules(materials, [])

        self.assertTrue(has_blocked_matches(matches))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the rule test and verify it fails**

Run:

```powershell
python -m unittest tests.test_rules -v
```

Expected: fail with `ModuleNotFoundError: No module named 'ezcad_auto_layout.rules'`.

- [ ] **Step 3: Implement rules module**

Create `ezcad_auto_layout/rules.py`:

```python
from __future__ import annotations

from .models import FileType, LayoutMatch, LayoutRule, MaterialFile


def match_rule_for_material(material: MaterialFile, rules: list[LayoutRule]) -> LayoutRule | None:
    filename = material.name.lower()
    for rule in rules:
        keyword = rule.normalized_keyword
        if keyword and keyword in filename:
            return rule
    return None


def apply_layout_rules(materials: list[MaterialFile], rules: list[LayoutRule]) -> list[LayoutMatch]:
    matches: list[LayoutMatch] = []
    for material in materials:
        rule = None if material.file_type == FileType.UNSUPPORTED else match_rule_for_material(material, rules)
        matches.append(LayoutMatch(material=material, rule=rule))
    return matches


def has_blocked_matches(matches: list[LayoutMatch]) -> bool:
    return any(match.is_blocked for match in matches)
```

- [ ] **Step 4: Run rule tests**

Run:

```powershell
python -m unittest tests.test_rules -v
```

Expected: all 4 tests pass.

- [ ] **Step 5: Commit Task 4**

Run:

```powershell
git add ezcad_auto_layout/rules.py tests/test_rules.py
git commit -m "Add layout rule matching"
```

---

### Task 5: EZCAD Automation Boundary

**Files:**
- Create: `ezcad_auto_layout/ezcad_automation.py`
- Create: `tests/test_automation.py`

- [ ] **Step 1: Write failing automation tests**

Create `tests/test_automation.py`:

```python
import unittest

from ezcad_auto_layout.ezcad_automation import ImportAction, build_import_actions, hotkey_for_file_type
from ezcad_auto_layout.models import FileType, LayoutRule, MaterialFile
from ezcad_auto_layout.rules import apply_layout_rules


class AutomationTests(unittest.TestCase):
    def test_hotkey_for_file_type(self):
        self.assertEqual(hotkey_for_file_type(FileType.BITMAP), ("ctrl", "w"))
        self.assertEqual(hotkey_for_file_type(FileType.VECTOR), ("ctrl", "b"))

    def test_build_import_actions_skips_blocked_matches(self):
        materials = [
            MaterialFile(path="C:/materials/A123_front.png", file_type=FileType.BITMAP),
            MaterialFile(path="C:/materials/A123_logo.txt", file_type=FileType.UNSUPPORTED),
        ]
        rules = [LayoutRule(keyword="front", x=1, y=2, width=3, height=4, rotation=5)]

        actions = build_import_actions(apply_layout_rules(materials, rules))

        self.assertEqual(
            actions,
            [
                ImportAction(
                    file_path="C:/materials/A123_front.png",
                    file_type=FileType.BITMAP,
                    hotkey=("ctrl", "w"),
                )
            ],
        )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the automation test and verify it fails**

Run:

```powershell
python -m unittest tests.test_automation -v
```

Expected: fail with `ModuleNotFoundError: No module named 'ezcad_auto_layout.ezcad_automation'`.

- [ ] **Step 3: Implement automation module**

Create `ezcad_auto_layout/ezcad_automation.py`:

```python
from __future__ import annotations

import ctypes
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .models import FileType, LayoutMatch


@dataclass(frozen=True)
class ImportAction:
    file_path: str
    file_type: FileType
    hotkey: tuple[str, str]


def hotkey_for_file_type(file_type: FileType) -> tuple[str, str]:
    if file_type == FileType.BITMAP:
        return ("ctrl", "w")
    if file_type == FileType.VECTOR:
        return ("ctrl", "b")
    raise ValueError(f"unsupported file type: {file_type}")


def build_import_actions(matches: list[LayoutMatch]) -> list[ImportAction]:
    actions: list[ImportAction] = []
    for match in matches:
        if match.is_blocked:
            continue
        actions.append(
            ImportAction(
                file_path=match.material.path,
                file_type=match.material.file_type,
                hotkey=hotkey_for_file_type(match.material.file_type),
            )
        )
    return actions


class EzcadAutomation:
    def __init__(self, ezcad_exe: str):
        self.ezcad_exe = ezcad_exe

    def ensure_started(self) -> None:
        exe_path = Path(self.ezcad_exe)
        if not exe_path.exists():
            raise FileNotFoundError(f"EZCAD executable not found: {exe_path}")
        subprocess.Popen([str(exe_path)], cwd=str(exe_path.parent))
        time.sleep(2.0)

    def import_files(self, actions: list[ImportAction]) -> None:
        for action in actions:
            self._send_hotkey(action.hotkey)
            time.sleep(0.8)
            self._paste_file_path_and_confirm(action.file_path)
            time.sleep(0.8)

    def _send_hotkey(self, hotkey: tuple[str, str]) -> None:
        modifier, key = hotkey
        if modifier != "ctrl":
            raise ValueError(f"unsupported modifier: {modifier}")
        user32 = ctypes.windll.user32
        vk_control = 0x11
        vk_key = ord(key.upper())
        user32.keybd_event(vk_control, 0, 0, 0)
        user32.keybd_event(vk_key, 0, 0, 0)
        user32.keybd_event(vk_key, 0, 2, 0)
        user32.keybd_event(vk_control, 0, 2, 0)

    def _paste_file_path_and_confirm(self, file_path: str) -> None:
        self._set_clipboard_text(file_path)
        self._send_hotkey(("ctrl", "v"))
        time.sleep(0.2)
        ctypes.windll.user32.keybd_event(0x0D, 0, 0, 0)
        ctypes.windll.user32.keybd_event(0x0D, 0, 2, 0)

    def _set_clipboard_text(self, text: str) -> None:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        data = text.encode("utf-16le") + b"\x00\x00"
        handle = kernel32.GlobalAlloc(0x0002, len(data))
        locked = kernel32.GlobalLock(handle)
        ctypes.memmove(locked, data, len(data))
        kernel32.GlobalUnlock(handle)
        user32.OpenClipboard(None)
        user32.EmptyClipboard()
        user32.SetClipboardData(13, handle)
        user32.CloseClipboard()
```

- [ ] **Step 4: Run automation tests**

Run:

```powershell
python -m unittest tests.test_automation -v
```

Expected: all 2 tests pass.

- [ ] **Step 5: Commit Task 5**

Run:

```powershell
git add ezcad_auto_layout/ezcad_automation.py tests/test_automation.py
git commit -m "Add EZCAD automation boundary"
```

---

### Task 6: Tkinter Application

**Files:**
- Create: `ezcad_auto_layout/app.py`
- Create: `main.py`
- Create: `tests/test_app_smoke.py`

- [ ] **Step 1: Write failing GUI smoke test**

Create `tests/test_app_smoke.py`:

```python
import tkinter as tk
import unittest

from ezcad_auto_layout.app import AutoLayoutApp


class AppSmokeTests(unittest.TestCase):
    def test_app_constructs_main_widgets(self):
        root = tk.Tk()
        root.withdraw()
        try:
            app = AutoLayoutApp(root)
            root.update_idletasks()
            self.assertEqual(root.title(), "EZCAD Auto Layout")
            self.assertIsNotNone(app.order_var)
            self.assertIsNotNone(app.material_root_var)
            self.assertIsNotNone(app.results_tree)
            self.assertIsNotNone(app.rules_tree)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the GUI smoke test and verify it fails**

Run:

```powershell
python -m unittest tests.test_app_smoke -v
```

Expected: fail with `ModuleNotFoundError: No module named 'ezcad_auto_layout.app'`.

- [ ] **Step 3: Implement Tkinter application**

Create `ezcad_auto_layout/app.py` with these responsibilities:

```python
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .config import DEFAULT_CONFIG_PATH, Settings, load_settings, save_settings
from .ezcad_automation import EzcadAutomation, build_import_actions
from .models import LayoutMatch, LayoutRule
from .rules import apply_layout_rules, has_blocked_matches
from .search import find_materials


class AutoLayoutApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("EZCAD Auto Layout")
        self.settings = load_settings(DEFAULT_CONFIG_PATH)
        self.matches: list[LayoutMatch] = []

        self.order_var = tk.StringVar()
        self.material_root_var = tk.StringVar(value=self.settings.material_root)
        self.ezcad_exe_var = tk.StringVar(value=self.settings.ezcad_exe)

        self._build_ui()
        self._load_rules_to_table()

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        top = ttk.Frame(self.root, padding=8)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)

        ttk.Label(top, text="订单号").grid(row=0, column=0, sticky="w")
        order_entry = ttk.Entry(top, textvariable=self.order_var)
        order_entry.grid(row=0, column=1, sticky="ew", padx=4)
        order_entry.bind("<Return>", lambda _event: self.search_materials())

        ttk.Label(top, text="素材目录").grid(row=1, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.material_root_var).grid(row=1, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="选择", command=self.choose_material_root).grid(row=1, column=2)

        ttk.Label(top, text="EZCAD").grid(row=2, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.ezcad_exe_var).grid(row=2, column=1, sticky="ew", padx=4)
        ttk.Button(top, text="选择", command=self.choose_ezcad_exe).grid(row=2, column=2)

        actions = ttk.Frame(self.root, padding=(8, 0, 8, 8))
        actions.grid(row=1, column=0, sticky="ew")
        ttk.Button(actions, text="搜索素材", command=self.search_materials).pack(side="left")
        ttk.Button(actions, text="保存规则", command=self.save_rules).pack(side="left", padx=4)
        ttk.Button(actions, text="确认导入", command=self.confirm_and_import).pack(side="left")

        body = ttk.PanedWindow(self.root, orient=tk.VERTICAL)
        body.grid(row=2, column=0, sticky="nsew")
        self.root.rowconfigure(2, weight=1)

        results_frame = ttk.LabelFrame(body, text="搜索结果", padding=6)
        rules_frame = ttk.LabelFrame(body, text="排版规则", padding=6)
        body.add(results_frame, weight=3)
        body.add(rules_frame, weight=2)

        self.results_tree = ttk.Treeview(
            results_frame,
            columns=("type", "rule", "x", "y", "width", "height", "rotation", "status", "path"),
            show="headings",
            height=10,
        )
        for column, title, width in [
            ("type", "类型", 70),
            ("rule", "规则", 90),
            ("x", "X", 60),
            ("y", "Y", 60),
            ("width", "宽", 60),
            ("height", "高", 60),
            ("rotation", "旋转", 60),
            ("status", "状态", 90),
            ("path", "文件路径", 520),
        ]:
            self.results_tree.heading(column, text=title)
            self.results_tree.column(column, width=width, anchor="w")
        self.results_tree.pack(fill="both", expand=True)

        self.rules_tree = ttk.Treeview(
            rules_frame,
            columns=("keyword", "x", "y", "width", "height", "rotation", "note"),
            show="headings",
            height=8,
        )
        for column, title, width in [
            ("keyword", "关键词", 120),
            ("x", "X", 70),
            ("y", "Y", 70),
            ("width", "宽", 70),
            ("height", "高", 70),
            ("rotation", "旋转", 70),
            ("note", "备注", 240),
        ]:
            self.rules_tree.heading(column, text=title)
            self.rules_tree.column(column, width=width, anchor="w")
        self.rules_tree.pack(fill="both", expand=True)

        edit = ttk.Frame(rules_frame)
        edit.pack(fill="x", pady=(6, 0))
        ttk.Button(edit, text="新增规则", command=self.add_rule_dialog).pack(side="left")
        ttk.Button(edit, text="删除规则", command=self.delete_selected_rule).pack(side="left", padx=4)

    def choose_material_root(self) -> None:
        path = filedialog.askdirectory(initialdir=self.material_root_var.get() or str(Path.home()))
        if path:
            self.material_root_var.set(path)

    def choose_ezcad_exe(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("EZCAD", "EzCad2.exe"), ("Executable", "*.exe")])
        if path:
            self.ezcad_exe_var.set(path)

    def _load_rules_to_table(self) -> None:
        for rule in self.settings.rules:
            self.rules_tree.insert("", "end", values=(rule.keyword, rule.x, rule.y, rule.width, rule.height, rule.rotation, rule.note))

    def _rules_from_table(self) -> list[LayoutRule]:
        rules: list[LayoutRule] = []
        for item in self.rules_tree.get_children():
            keyword, x, y, width, height, rotation, note = self.rules_tree.item(item, "values")
            rules.append(LayoutRule(keyword=keyword, x=float(x), y=float(y), width=float(width), height=float(height), rotation=float(rotation), note=note))
        return rules

    def search_materials(self) -> None:
        order_number = self.order_var.get().strip()
        if not order_number:
            messagebox.showwarning("缺少订单号", "请扫码或输入订单号")
            return
        materials = find_materials(self.material_root_var.get(), order_number)
        self.matches = apply_layout_rules(materials, self._rules_from_table())
        self._refresh_results()
        if not self.matches:
            messagebox.showinfo("无匹配素材", f"没有找到包含订单号 {order_number} 的素材")

    def _refresh_results(self) -> None:
        self.results_tree.delete(*self.results_tree.get_children())
        for match in self.matches:
            rule = match.rule
            values = (
                match.material.file_type.value,
                "" if rule is None else rule.keyword,
                "" if rule is None else rule.x,
                "" if rule is None else rule.y,
                "" if rule is None else rule.width,
                "" if rule is None else rule.height,
                "" if rule is None else rule.rotation,
                match.status,
                match.material.path,
            )
            self.results_tree.insert("", "end", values=values)

    def add_rule_dialog(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("新增规则")
        fields = ["keyword", "x", "y", "width", "height", "rotation", "note"]
        values = {name: tk.StringVar(value="0" if name in {"x", "y", "width", "height", "rotation"} else "") for name in fields}
        for index, name in enumerate(fields):
            ttk.Label(dialog, text=name).grid(row=index, column=0, sticky="w", padx=6, pady=3)
            ttk.Entry(dialog, textvariable=values[name]).grid(row=index, column=1, sticky="ew", padx=6, pady=3)
        dialog.columnconfigure(1, weight=1)

        def add_rule() -> None:
            self.rules_tree.insert("", "end", values=tuple(values[name].get() for name in fields))
            dialog.destroy()

        ttk.Button(dialog, text="保存", command=add_rule).grid(row=len(fields), column=0, columnspan=2, pady=6)

    def delete_selected_rule(self) -> None:
        for item in self.rules_tree.selection():
            self.rules_tree.delete(item)

    def save_rules(self) -> None:
        settings = Settings(
            ezcad_exe=self.ezcad_exe_var.get(),
            material_root=self.material_root_var.get(),
            rules=self._rules_from_table(),
        )
        save_settings(DEFAULT_CONFIG_PATH, settings)
        messagebox.showinfo("已保存", "配置和排版规则已保存")

    def confirm_and_import(self) -> None:
        if not self.matches:
            messagebox.showwarning("无素材", "请先搜索素材")
            return
        if has_blocked_matches(self.matches):
            messagebox.showwarning("排版规则不完整", "存在未匹配规则或不支持格式的素材，禁止导入")
            return
        summary = "\n".join(f"{match.material.name} -> {match.rule.keyword} ({match.rule.x}, {match.rule.y})" for match in self.matches if match.rule)
        if not messagebox.askokcancel("确认导入", f"订单号：{self.order_var.get().strip()}\n\n{summary}"):
            return
        self.save_rules()
        actions = build_import_actions(self.matches)
        automation = EzcadAutomation(self.ezcad_exe_var.get())
        try:
            automation.ensure_started()
            automation.import_files(actions)
        except Exception as exc:
            messagebox.showerror("导入失败", str(exc))
            return
        messagebox.showinfo("导入完成", "素材已发送到 EZCAD")
```

- [ ] **Step 4: Add app entry point**

Create `main.py`:

```python
from __future__ import annotations

import tkinter as tk

from ezcad_auto_layout.app import AutoLayoutApp


def main() -> None:
    root = tk.Tk()
    root.geometry("1100x720")
    AutoLayoutApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run GUI smoke test**

Run:

```powershell
python -m unittest tests.test_app_smoke -v
```

Expected: all 1 tests pass.

- [ ] **Step 6: Commit Task 6**

Run:

```powershell
git add ezcad_auto_layout/app.py main.py tests/test_app_smoke.py
git commit -m "Add Tkinter auto layout app"
```

---

### Task 7: Full Verification And Operator Run

**Files:**
- Modify: no source changes expected unless verification exposes a defect.

- [ ] **Step 1: Run full unit test suite**

Run:

```powershell
python -m unittest discover -s tests -v
```

Expected: all tests pass.

- [ ] **Step 2: Run the app locally**

Run:

```powershell
python main.py
```

Expected:

- Window title is `EZCAD Auto Layout`.
- Order number field is visible.
- Material root defaults to `C:\Users\Administrator\Desktop\ERP\素材`.
- EZCAD path defaults to `C:\Users\Administrator\Desktop\2.7.6定制版\EzCad2.exe`.
- Rule table shows `front` and `back` sample rules.

- [ ] **Step 3: Manual search test**

Create or use material filenames containing the same order number under the configured material root, then enter that order number and click `搜索素材`.

Expected:

- Matching filenames appear.
- Bitmap files show `bitmap`.
- Vector files show `vector`.
- Files without a matching rule show `missing rule`.
- Unsupported files show `unsupported`.

- [ ] **Step 4: Manual blocked-import test**

Click `确认导入` when at least one row is blocked.

Expected: app shows `排版规则不完整` and does not call EZCAD import.

- [ ] **Step 5: Manual EZCAD import test**

Use one supported material file with a matching rule and click `确认导入`.

Expected:

- Confirmation dialog shows the file and rule.
- EZCAD starts from `C:\Users\Administrator\Desktop\2.7.6定制版\EzCad2.exe`.
- The app triggers `Ctrl+W` for bitmap files and `Ctrl+B` for vector files.
- The Windows file dialog receives the file path.

- [ ] **Step 6: Commit verification fixes if any source changed**

Run only if Step 1-5 required a source fix:

```powershell
git add ezcad_auto_layout tests main.py config
git commit -m "Fix verification issues"
```

---

## Plan Self-Review

Spec coverage:

- Barcode scanner input is covered by the order number entry and Return binding in Task 6.
- Filename contains order number search is covered by Task 3.
- Mixed bitmap/vector handling is covered by Tasks 1, 3, and 5.
- Page-maintained layout rules are covered by Tasks 2, 4, and 6.
- Confirmation before import is covered by Task 6.
- EZCAD launch and import shortcuts are covered by Task 5 and manual verification in Task 7.
- Blocked import on missing rule or unsupported file is covered by Tasks 4, 6, and 7.

Red-flag scan:

- The plan contains no unfinished markers or unspecified file paths.

Type consistency:

- `LayoutRule`, `MaterialFile`, and `LayoutMatch` are defined in Task 1 and reused consistently in later tasks.
- `Settings` is defined in Task 2 and used by the GUI in Task 6.
- `ImportAction` and `build_import_actions` are defined in Task 5 and used by the GUI in Task 6.
