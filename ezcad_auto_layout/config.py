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


def _settings_to_dict(settings: Settings) -> dict[str, Any]:
    return {
        "ezcad_exe": settings.ezcad_exe,
        "material_root": settings.material_root,
        "rules": [asdict(rule) for rule in settings.rules],
    }


def _clone_settings(settings: Settings) -> Settings:
    return Settings(
        ezcad_exe=settings.ezcad_exe,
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
    )


def load_settings(path: str | Path = DEFAULT_CONFIG_PATH) -> Settings:
    config_path = Path(path)
    if not config_path.exists():
        return _clone_settings(DEFAULT_SETTINGS)

    data = json.loads(config_path.read_text(encoding="utf-8"))
    return Settings(
        ezcad_exe=str(data.get("ezcad_exe", DEFAULT_SETTINGS.ezcad_exe)),
        material_root=str(data.get("material_root", DEFAULT_SETTINGS.material_root)),
        rules=[_rule_from_dict(item) for item in data.get("rules", [])],
    )


def save_settings(path: str | Path, settings: Settings) -> None:
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(_settings_to_dict(settings), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
