"""Romanize non-Latin lyric text for display.

Indic scripts (Devanagari/Hindi, Bengali, Tamil, Telugu, ...) go through
indic-transliteration's IAST scheme. Other non-Latin scripts try the
`transliterate` package's language packs (Cyrillic, Greek, Armenian,
Mongolian). Unsupported scripts are left unchanged.
"""

# Unicode blocks for Indic (Brahmic) scripts
_INDIC_RANGES = [
    (0x0900, 0x097F),  # Devanagari (Hindi, Marathi, Sanskrit, Nepali)
    (0x0980, 0x09FF),  # Bengali
    (0x0A00, 0x0A7F),  # Gurmukhi (Punjabi)
    (0x0A80, 0x0AFF),  # Gujarati
    (0x0B00, 0x0B7F),  # Oriya
    (0x0B80, 0x0BFF),  # Tamil
    (0x0C00, 0x0C7F),  # Telugu
    (0x0C80, 0x0CFF),  # Kannada
    (0x0D00, 0x0D7F),  # Malayalam
    (0x0D80, 0x0DFF),  # Sinhala
]

_sanscript = None
_transliterate = None


def _has_non_latin(text):
    for ch in text:
        o = ord(ch)
        if (
            ch.isalpha()
            and o > 0x024F
            and not 0x1E00 <= o <= 0x1EFF  # Latin Extended Additional
        ):
            return True
    return False


def _is_indic(text):
    return any(
        lo <= ord(ch) <= hi
        for ch in text
        for lo, hi in _INDIC_RANGES
    )


def _romanize_indic(text):
    global _sanscript
    try:
        if _sanscript is None:
            from indic_transliteration import sanscript

            _sanscript = sanscript
        return _sanscript.transliterate(text, _to=_sanscript.IAST)
    except Exception:
        return None


def _romanize_generic(text):
    global _transliterate
    try:
        if _transliterate is None:
            import transliterate

            _transliterate = transliterate
        lang = _transliterate.detect_language(text)
        if not lang or lang == "l1":
            return None
        return _transliterate.translit(text, lang, reversed=True)
    except Exception:
        return None


def romanize(text):
    """Return (display_text, native_text_or_None).

    `display_text` is the romanized version when the text contains
    non-Latin letters we can transliterate; `native_text` is the
    original script (None when nothing changed).
    """
    if not _has_non_latin(text):
        return text, None

    result = (
        _romanize_indic(text) if _is_indic(text) else None
    ) or _romanize_generic(text)

    if not result or result == text:
        return text, None
    return result, text
