from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .models import LayoutRule


def _is_writable(directory: Path) -> bool:
    try:
        probe = directory / ".ezcad_write_test"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _default_config_path() -> Path:
    # Packaged app: keep the config next to the executable when that folder is
    # writable (portable / per-user install), otherwise fall back to %APPDATA%
    # (e.g. installed under Program Files). From source, use the relative path.
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent
        if _is_writable(exe_dir):
            return exe_dir / "config" / "settings.json"
        appdata = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        base = Path(appdata) if appdata else exe_dir
        return base / "EzcadAutoLayout" / "settings.json"
    return Path("config/settings.json")


DEFAULT_CONFIG_PATH = _default_config_path()


@dataclass(frozen=True)
class EngravingProfile:
    """One named engraving program: where it is and which keys import a file.

    ``vector_hotkey`` / ``bitmap_hotkey`` are the program's import shortcuts
    (e.g. EZCAD uses ``ctrl+b`` for curves and ``ctrl+w`` for bitmaps). Storing
    them per profile lets one app drive any program that follows the
    "shortcut opens a file dialog, paste the path, Enter" pattern.
    """

    name: str
    exe_path: str
    vector_hotkey: str = "ctrl+b"
    bitmap_hotkey: str = "ctrl+w"


@dataclass(frozen=True)
class Settings:
    material_root: str
    rules: list[LayoutRule] = field(default_factory=list)
    profiles: list[EngravingProfile] = field(default_factory=list)
    active_profile: str = ""
    # Keep the compact scan window pinned above the engraving software so the
    # operator can click it and scan without hunting for it. Persisted so the
    # choice survives restarts.
    always_on_top: bool = True
    # After importing, auto-place each object at the field origin (居中) by
    # driving EZCAD's 变换 dialog. Off by default — opt in per shop.
    auto_center: bool = False

    @property
    def active(self) -> EngravingProfile | None:
        for profile in self.profiles:
            if profile.name == self.active_profile:
                return profile
        return self.profiles[0] if self.profiles else None


DEFAULT_SETTINGS = Settings(
    material_root=r"C:\Users\Administrator\Desktop\ERP\素材",
    rules=[
        LayoutRule(
            keyword="front",
            x=0.0,
            y=0.0,
            width=10.0,
            height=10.0,
            rotation=0.0,
            note="front sample",
        ),
        LayoutRule(
            keyword="back",
            x=20.0,
            y=0.0,
            width=10.0,
            height=10.0,
            rotation=0.0,
            note="back sample",
        ),
    ],
    profiles=[
        EngravingProfile(
            name="EZCAD",
            exe_path=r"C:\Users\Administrator\Desktop\2.7.6定制版\EzCad2.exe",
            vector_hotkey="ctrl+b",
            bitmap_hotkey="ctrl+w",
        ),
    ],
    active_profile="EZCAD",
)


def _rule_from_dict(data: dict[str, Any]) -> LayoutRule:
    return LayoutRule(
        keyword=str(data.get("keyword", "")),
        x=float(data.get("x", 0.0)),
        y=float(data.get("y", 0.0)),
        width=float(data.get("width", 0.0)),
        height=float(data.get("height", 0.0)),
        rotation=float(data.get("rotation", 0.0)),
        note=str(data.get("note", "")),
    )


def _profile_from_dict(data: dict[str, Any]) -> EngravingProfile:
    return EngravingProfile(
        name=str(data.get("name", "")),
        exe_path=str(data.get("exe_path", "")),
        vector_hotkey=str(data.get("vector_hotkey", "ctrl+b")),
        bitmap_hotkey=str(data.get("bitmap_hotkey", "ctrl+w")),
    )


def _clone_profile(profile: EngravingProfile) -> EngravingProfile:
    return EngravingProfile(
        name=profile.name,
        exe_path=profile.exe_path,
        vector_hotkey=profile.vector_hotkey,
        bitmap_hotkey=profile.bitmap_hotkey,
    )


def _settings_to_dict(settings: Settings) -> dict[str, Any]:
    return {
        "material_root": settings.material_root,
        "active_profile": settings.active_profile,
        "always_on_top": settings.always_on_top,
        "auto_center": settings.auto_center,
        "profiles": [asdict(profile) for profile in settings.profiles],
        "rules": [asdict(rule) for rule in settings.rules],
    }


def _clone_settings(settings: Settings) -> Settings:
    return Settings(
        material_root=settings.material_root,
        rules=[
            LayoutRule(
                keyword=rule.keyword,
                x=rule.x,
                y=rule.y,
                width=rule.width,
                height=rule.height,
                rotation=rule.rotation,
                note=rule.note,
            )
            for rule in settings.rules
        ],
        profiles=[_clone_profile(profile) for profile in settings.profiles],
        active_profile=settings.active_profile,
        always_on_top=settings.always_on_top,
        auto_center=settings.auto_center,
    )


def load_settings(path: str | Path = DEFAULT_CONFIG_PATH) -> Settings:
    config_path = Path(path)
    if not config_path.exists():
        return _clone_settings(DEFAULT_SETTINGS)

    data = json.loads(config_path.read_text(encoding="utf-8"))
    material_root = str(data.get("material_root", DEFAULT_SETTINGS.material_root))
    rules = [_rule_from_dict(item) for item in data.get("rules", [])]

    profiles = [_profile_from_dict(item) for item in data.get("profiles", [])]
    if not profiles:
        # Legacy config: a single ``ezcad_exe`` becomes one EZCAD profile.
        legacy_exe = data.get("ezcad_exe")
        if legacy_exe:
            profiles = [EngravingProfile(name="EZCAD", exe_path=str(legacy_exe))]
        else:
            profiles = [_clone_profile(profile) for profile in DEFAULT_SETTINGS.profiles]

    active_profile = str(data.get("active_profile", "")) or profiles[0].name
    return Settings(
        material_root=material_root,
        rules=rules,
        profiles=profiles,
        active_profile=active_profile,
        always_on_top=bool(data.get("always_on_top", True)),
        auto_center=bool(data.get("auto_center", False)),
    )


def save_settings(path: str | Path, settings: Settings) -> None:
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(_settings_to_dict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
