"""Offline fallbacks for the AI features.

Used when GEMINI_API_KEY is not set or Gemini fails, so the app keeps working.
They are also the cheap pre-filter that picks which candidates go to Gemini.
"""
import re
from datetime import date, timedelta

CATEGORY_WORDS = {
    "electronics": ["phone", "iphone", "samsung", "laptop", "macbook", "charger", "cable", "headphones", "headphone",
                    "earbuds", "airpods", "airpod", "earphones", "tablet", "ipad", "mouse", "keyboard", "calculator",
                    "usb", "flash", "powerbank", "power", "watch", "smartwatch", "speaker", "camera", "kindle"],
    "documents": ["id", "card", "passport", "license", "licence", "student", "certificate", "document", "documents",
                  "papers", "transcript", "visa"],
    "keys": ["key", "keys", "keychain", "keyring", "fob"],
    "bags": ["bag", "backpack", "rucksack", "purse", "handbag", "tote", "suitcase", "pouch", "pencil"],
    "clothing": ["jacket", "coat", "hoodie", "sweater", "scarf", "hat", "cap", "gloves", "glove", "shirt",
                 "jumper", "shoes", "sneakers", "beanie"],
    "accessories": ["wallet", "umbrella", "glasses", "sunglasses", "ring", "bracelet", "necklace", "earring",
                    "earrings", "bottle", "thermos", "mug", "lanyard", "belt", "jewelry", "jewellery"],
    "books": ["book", "books", "notebook", "textbook", "novel", "notes", "binder", "folder", "planner"],
}

STOPWORDS = set("""a an the i my me we our you your it its this that these those is was were be been am are
and or but of in on at to from for with without near by around about lost found left forgot dropped
someone somebody please help today yesterday morning afternoon evening night has have had there here
some any one very really just also maybe probably think looks look like color colour small big large
item thing stuff""".split())

TYPE_LOST = re.compile(r"\b(lost|lose|missing|forgot|left (?:my|it|them)|can'?t find|dropped my)\b", re.I)
TYPE_FOUND = re.compile(r"\b(found|picked up|someone left|was left|lying|handed in|spotted)\b", re.I)


def tokens(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if w not in STOPWORDS and len(w) > 1}


def guess_category(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    scores = {c: sum(1 for w in words if w in vocab) for c, vocab in CATEGORY_WORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "other"


def guess_type(text):
    lost, found = bool(TYPE_LOST.search(text)), bool(TYPE_FOUND.search(text))
    if lost and not found:
        return "lost"
    if found and not lost:
        return "found"
    return None


def guess_location(text, location_names):
    low = text.lower()
    for name in sorted(location_names, key=len, reverse=True):
        if name.lower() != "other" and name.lower() in low:
            return name
    return None


WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def guess_date(text, today=None):
    """Read 'today', 'yesterday', '3 days ago' or a weekday from the note. Returns YYYY-MM-DD or None."""
    today = today or date.today()
    low = text.lower()
    if re.search(r"\b(yesterday|last night)\b", low):
        return (today - timedelta(days=1)).isoformat()
    if m := re.search(r"\b(\d{1,2}|two|three|four|five|six) days ago\b", low):
        words = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
        n = int(m.group(1)) if m.group(1).isdigit() else words[m.group(1)]
        return (today - timedelta(days=min(n, 60))).isoformat()
    for i, name in enumerate(WEEKDAYS):
        if re.search(rf"\b(on|last|this)?\s*{name}\b", low):
            back = (today.weekday() - i) % 7 or 7
            return (today - timedelta(days=back)).isoformat()
    if re.search(r"\b(today|this morning|this afternoon|tonight|just now)\b", low):
        return today.isoformat()
    return None


_LEAD = re.compile(r"^(?:(?:hi|hello|hey|guys|all|everyone|pls|please|so|um|urgent)[,!. ]+)+", re.I)
_FILLER = re.compile(r"^(?:i\s+|someone\s+|somebody\s+)?(?:have\s+|has\s+|just\s+)?"
                     r"(?:lost|found|forgot|dropped|left|picked up)\b[:\s-]*(?:(?:my|an|a|the|this|some)\b)?\s*", re.I)


def cleanup(text, location_names, type_hint=None):
    """Turn a rough description into {title, description, category, type, locationName}."""
    raw = _LEAD.sub("", " ".join(text.split())).strip() or " ".join(text.split())
    first = re.split(r"(?<=[.!?])\s+|,\s+(?:at|in|near|on|by)\s+|\s+(?:at|in|near|by|on)\s+the\s+", raw)[0]
    first = _LEAD.sub("", first).strip()
    title = _FILLER.sub("", first).strip(" .,!?")
    if len(title) < 3:
        title = raw[:60]
    words = title.split()
    if len(words) > 8:
        title = " ".join(words[:8])
    title = title[:1].upper() + title[1:]
    title = title[:100]

    description = raw[:1].upper() + raw[1:]
    if description and description[-1] not in ".!?":
        description += "."
    return {
        "title": title,
        "description": description[:1000],
        "category": guess_category(raw),
        "type": type_hint or guess_type(raw),
        "locationName": guess_location(raw, location_names),
        "date": guess_date(raw),
    }


def _item_text(item):
    return f"{item.title} {item.description} {item.location_detail or ''}"


def pair_score(a, b):
    """Score how likely two items (one lost, one found) are the same object. Returns (score, reason)."""
    reasons = []
    score = 0.0
    if a.category == b.category:
        score += 30
        reasons.append(f"same category ({a.category})")
    shared = tokens(_item_text(a)) & tokens(_item_text(b))
    union = tokens(_item_text(a)) | tokens(_item_text(b))
    if shared:
        score += min(45, 45 * len(shared) / max(4, len(union) * 0.5))
        reasons.append("shared details: " + ", ".join(sorted(shared)[:4]))
    if a.location_id == b.location_id:
        score += 15
        reasons.append(f"both at {a.location.name}")
    lost, found = (a, b) if a.type == "lost" else (b, a)
    days = (found.date - lost.date).days
    if 0 <= days <= 3:
        score += 10
        reasons.append("found within 3 days of the loss" if days else "same day")
    elif -1 <= days < 0:
        score += 4
    elif days < -1:
        score -= 20  # found before it was lost: unlikely
        reasons.append("found before it was reported lost")
    score = max(0, min(100, round(score)))
    reason = "; ".join(reasons) if reasons else "little in common"
    return score, reason[:1].upper() + reason[1:]
