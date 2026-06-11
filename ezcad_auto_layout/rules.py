from ezcad_auto_layout.models import FileType, LayoutMatch, LayoutRule, MaterialFile


def match_rule_for_material(material: MaterialFile, rules: list[LayoutRule]) -> LayoutRule | None:
    filename = material.name.lower()
    for rule in rules:
        keyword = rule.normalized_keyword
        if keyword and keyword in filename:
            return rule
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
