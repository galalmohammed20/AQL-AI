"""Conservative literal extraction for explicitly required offline CIDR analysis."""
import ipaddress
import re

PROFILES = ("model", "literal-cidr")
# Only complete unambiguous requests in known forms. No substring scanning.
_PATTERN = re.compile(
    r"(?:analyze (?:the )?network|analyze (?:the )?cidr|حلل الشبكة|حلل شبكة|حلل نطاق)"
    r" +([0-9A-Fa-f:.]+/[0-9]{1,3})[.!؟]?",
    re.IGNORECASE | re.ASCII,
)


def extract_cidr(goal: str) -> str | None:
    if not isinstance(goal, str) or len(goal) > 2000:
        return None
    match = _PATTERN.fullmatch(goal.strip())
    if match is None:
        return None
    literal = match.group(1)
    try:
        ipaddress.ip_network(literal, strict=False)
    except ValueError:
        return None
    return literal
