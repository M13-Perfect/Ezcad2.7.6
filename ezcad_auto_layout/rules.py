from pathlib import Path
import re

from ezcad_auto_layout.models import (
    FileType,
    LayoutMatch,
    LayoutRule,
    MaterialFile,
    MaterialGroup,
)


# Preferred order when a design ships in several formats: vector first (best for
# engraving), bitmap last. The first importable variant in this order is the
# default selection so the operator no longer unchecks png/svg by hand.
_FORMAT_PREFERENCE = (
    ".dxf",
    ".plt",
    ".ai",
    ".svg",
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
)


_SEQUENCE_SUFFIX_PATTERN = re.compile(r"(?:^|[-_~])(\d+)$")


def sequence_number_from_filename(filename: str) -> int | None:
    stem = Path(filename).stem.lower()
    match = _SEQUENCE_SUFFIX_PATTERN.search(stem)
    if match is None:
        return None
    sequence_number = int(match.group(1))
    if sequence_number <= 0:
        return None
    return sequence_number


def _match_numeric_keyword(sequence_number: int, rules: list[LayoutRule]) -> LayoutRule | None:
    for rule in rules:
        keyword = rule.normalized_keyword
        if keyword.isdigit() and int(keyword) == sequence_number:
            return rule
    return None


def match_rule_for_material(material: MaterialFile, rules: list[LayoutRule]) -> LayoutRule | None:
    filename = material.name.lower()
    sequence_number = sequence_number_from_filename(filename)
    for rule in rules:
        keyword = rule.normalized_keyword
        if keyword and not keyword.isdigit() and keyword in filename:
            return rule
    if sequence_number is None:
        return None
    numeric_rule = _match_numeric_keyword(sequence_number, rules)
    if numeric_rule is not None:
        return numeric_rule
    rule_index = sequence_number - 1
    if 0 <= rule_index < len(rules):
        return rules[rule_index]
    return None


def apply_layout_rules(materials: list[MaterialFile], rules: list[LayoutRule]) -> list[LayoutMatch]:
    matches = []
    for material in materials:
        rule = None
        if material.file_type != FileType.UNSUPPORTED:
            rule = match_rule_for_material(material, rules)
        matches.append(LayoutMatch(material=material, rule=rule))
    return matches


def has_blocked_matches(matches: list[LayoutMatch]) -> bool:
    return any(match.is_blocked for match in matches)


def _format_rank(path: str) -> int:
    suffix = Path(path).suffix.lower()
    try:
        return _FORMAT_PREFERENCE.index(suffix)
    except ValueError:
        return len(_FORMAT_PREFERENCE)


def _preferred_variant_index(variants: list[LayoutMatch]) -> int:
    importable = [index for index, match in enumerate(variants) if not match.is_blocked]
    candidates = importable or list(range(len(variants)))
    return min(candidates, key=lambda index: _format_rank(variants[index].material.path))


def group_matches(matches: list[LayoutMatch]) -> list[MaterialGroup]:
    """Fold matches that share a design (same path minus extension) into one group.

    Files differing only by extension (``X-1.dxf`` / ``X-1.png`` / ``X-1.svg``)
    are the same artwork in different formats, so they collapse to a single row
    whose default selection prefers a vector format. Files in different folders
    keep separate groups even if their names collide.
    """
    grouped: dict[str, list[LayoutMatch]] = {}
    order: list[str] = []
    for match in matches:
        key = str(Path(match.material.path).with_suffix("")).lower()
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(match)

    groups: list[MaterialGroup] = []
    for key in order:
        variants = grouped[key]
        groups.append(
            MaterialGroup(
                key=key,
                name=Path(variants[0].material.path).stem,
                variants=variants,
                selected_index=_preferred_variant_index(variants),
            )
        )
    return groups
