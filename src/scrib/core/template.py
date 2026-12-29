import re
import unicodedata

NEW_NOTE = "#Topic: "
SLUG_MAX = 50


def topic(text: str) -> str:
    """The topic from the first #Topic line, or an empty string."""
    match = re.search(r"^#Topic:(.*)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def slug(title: str) -> str:
    """Lower-case words joined by hyphens, cut at a word boundary. Keeps ä and ö."""
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", title).lower())
    result = ""
    for word in words:
        longer = f"{result}-{word}" if result else word
        if len(longer) > SLUG_MAX:
            return result or word[:SLUG_MAX]
        result = longer
    return result
