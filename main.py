import os
from kivy.core.text import LabelBase
from kivy.utils import escape_markup


def _redx_find_existing(candidates):
    for path in candidates:
        if path and os.path.exists(path) and os.path.getsize(path) > 1024:
            return path
    return None


def _redx_resolve_fonts():
    base_dir = os.path.dirname(os.path.abspath(__file__))

    hindi_candidates = [
        os.path.join(base_dir, "hindi.ttf"),
        os.path.join(base_dir, "NotoSansDevanagari-Regular.ttf"),
        os.path.join(base_dir, "assets", "hindi.ttf"),
        os.path.join(base_dir, "assets", "NotoSansDevanagari-Regular.ttf"),
        "/system/fonts/NotoSansDevanagari-Regular.ttf",
        "/system/fonts/DroidSansDevanagari-Regular.ttf",
    ]

    english_candidates = [
        os.path.join(base_dir, "english.ttf"),
        os.path.join(base_dir, "NotoSans-Regular.ttf"),
        os.path.join(base_dir, "Roboto-Regular.ttf"),
        os.path.join(base_dir, "assets", "english.ttf"),
        os.path.join(base_dir, "assets", "NotoSans-Regular.ttf"),
        "/system/fonts/Roboto-Regular.ttf",
        "/system/fonts/NotoSans-Regular.ttf",
        "/system/fonts/DroidSans.ttf",
    ]

    hindi_path = _redx_find_existing(hindi_candidates)
    english_path = _redx_find_existing(english_candidates)

    hindi_font = "Roboto"
    english_font = "Roboto"

    if hindi_path:
        LabelBase.register(name="RedxHindiFont", fn_regular=hindi_path)
        hindi_font = "RedxHindiFont"

    if english_path:
        LabelBase.register(name="RedxEnglishFont", fn_regular=english_path)
        english_font = "RedxEnglishFont"
    elif hindi_path:
        english_font = "RedxHindiFont"

    if not hindi_path and english_path:
        hindi_font = "RedxEnglishFont"

    return hindi_font, english_font


REDX_HINDI_FONT, REDX_ENGLISH_FONT = _redx_resolve_fonts()


def redx_mixed_markup(text, hindi_font=REDX_HINDI_FONT, english_font=REDX_ENGLISH_FONT):
    """English, 0-9 अंक और हिंदी तीनों को एक साथ दिखाने के लिए [font=...] टैग बनाता है।"""
    if not text:
        return ""

    text = str(text)
    chunks = []
    idx = 0
    n = len(text)

    while idx < n:
        is_dev = "\u0900" <= text[idx] <= "\u097F"
        end = idx + 1
        while end < n and (("\u0900" <= text[end] <= "\u097F") == is_dev):
            end += 1

        part = escape_markup(text[idx:end])
        font_name = hindi_font if is_dev else english_font
        chunks.append(f"[font={font_name}]{part}[/font]")
        idx = end

    return "".join(chunks)


def redx_set_text(widget, text):
    """किसी भी Label या Button पर English + हिंदी + 123 तीनों को एक साथ सेट करता है।"""
    widget.markup = True
    widget.font_name = REDX_ENGLISH_FONT
    widget.text = redx_mixed_markup(text)


def redx_style_input(text_input):
    """TextInput पर उपलब्ध फ़ॉन्ट सेट करता है।"""
    text_input.font_name = (
        REDX_HINDI_FONT if REDX_HINDI_FONT != "Roboto" else REDX_ENGLISH_FONT
    )
