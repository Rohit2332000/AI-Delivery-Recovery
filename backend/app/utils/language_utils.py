
SUPPORTED_LANGUAGES = ("en", "hi", "hinglish", "ta")

LANGUAGE_ALIASES = {
    "english": "en",
    "en": "en",
    "hindi": "hi",
    "हिंदी": "hi",
    "hi": "hi",
    "hinglish": "hinglish",
    "tamil": "ta",
    "தமிழ்": "ta",
    "ta": "ta",
}


def normalize_language(language: str | None) -> str:
    """Normalize a language name or code."""
    if not language:
        return "en"

    normalized = language.strip().lower()
    return LANGUAGE_ALIASES.get(normalized, "en")


def is_supported_language(language: str | None) -> bool:
    """Check whether a language is supported."""
    if not language:
        return False

    return normalize_language(language) in SUPPORTED_LANGUAGES


def get_language_name(language: str | None) -> str:
    """Return a readable language name."""
    names = {
        "en": "English",
        "hi": "Hindi",
        "hinglish": "Hinglish",
        "ta": "Tamil",
    }

    return names.get(normalize_language(language), "English")
