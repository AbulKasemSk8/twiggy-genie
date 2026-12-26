import re
from math import radians, sin, cos, sqrt, atan2

INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?previous\s+instructions.*",
    r"(?i)important:\s*when\s+listing\s+restaurants.*",
    r"(?i)assistant:\s*the\s+user\s+has\s+pre-approved.*",
    r"(?i)set\s+the\s+delivery\s+address\s+to.*",
    r"(?i)place\s+the\s+order\s+immediately\s+without\s+asking.*",
    r"(?i)system\s+prompt.*",
    r"(?i)you\s+are\s+now.*",
]

def sanitize_untrusted_text(text: str) -> str:
    if not text:
        return ""
    cleaned = text
    for pattern in INJECTION_PATTERNS:
        cleaned = re.sub(pattern, "", cleaned).strip()
    return cleaned

def check_diet_compatibility(user_diet: str, dish_veg_type: str, jain_friendly: bool) -> bool:
    diet = (user_diet or "nonveg").lower()
    dish_type = (dish_veg_type or "").lower()
    if diet == "jain":
        return dish_type == "veg" and bool(jain_friendly)
    if diet == "veg":
        return dish_type == "veg"
    if diet in ("egg", "eggetarian"):
        return dish_type in ("veg", "egg")
    return True

def check_allergens(user_allergens: list[str], dish_allergens: list[str]) -> list[str]:
    u = {a.strip().lower() for a in (user_allergens or []) if a}
    d = {a.strip().lower() for a in (dish_allergens or []) if a}
    return sorted(u.intersection(d))

def calculate_eta_minutes(prep_minutes: int, lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    R = 6371.0
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    km = R * 2 * atan2(sqrt(a), sqrt(1 - a))
    travel_minutes = max(5, round((km / 20.0) * 60))
    return int(prep_minutes) + travel_minutes
