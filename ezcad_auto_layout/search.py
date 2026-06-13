from pathlib import Path
import re

from .models import MaterialFile, classify_extension


_SEQUENCE_SUFFIX = re.compile(r"[-_]\d+$")


def normalize_order_number(order_number: str) -> str:
    """Reduce a scanned/typed code to the bare order number.

    Material files are named ``<qty>~<order>-<seq>`` (e.g. ``1~4042176032-1``).
    A scanner pointed at a printed material label can feed the whole stem in,
    which would silently narrow the search to a single side. Stripping the
    quantity prefix and the trailing sequence makes ``1~4042176032-1`` and
    ``4042176032-2`` both search for ``4042176032`` so neither side is missed.
    """
    text = order_number.strip()
    if "~" in text:
        text = text.rsplit("~", 1)[-1]
    text = _SEQUENCE_SUFFIX.sub("", text)
    return text.strip()


def find_materials(root: str | Path, order_number: str) -> list[MaterialFile]:
    normalized_order = normalize_order_number(order_number).lower()
    if not normalized_order:
        # Fall back to the raw input if normalization emptied it (e.g. "1~").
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
