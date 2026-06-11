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
    for path in material_root.rglob("*"):
        if not path.is_file():
            continue
        if normalized_order not in path.name.lower():
            continue
        matches.append(MaterialFile(path=str(path), file_type=classify_extension(path.suffix)))

    return sorted(matches, key=lambda item: item.path.lower())
