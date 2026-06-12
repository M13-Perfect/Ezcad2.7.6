from pathlib import Path
import re

from ezcad_auto_layout.models import FileType, LayoutMatch, LayoutRule, MaterialFile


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
