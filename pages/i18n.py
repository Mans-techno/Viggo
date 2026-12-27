"""Язык сайта: русский, английский, таджикский.

Выбор: ?lang=tg в адресе → cookie viggo_lang → язык браузера → русский.
"""
from .translations import TEXTS

LANGS = ("tg", "en", "ru")
COOKIE = "viggo_lang"
MONTHS = {
    "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
           "сентября", "октября", "ноября", "декабря"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"],
    "tg": ["январи", "феврали", "марти", "апрели", "майи", "июни", "июли", "августи",
           "сентябри", "октябри", "ноябри", "декабри"],
}


def normalize(text):
    return " ".join(text.replace("&nbsp;", " ").split())


def translate(text, lang):
    """Перевод; если его нет, остаётся русский текст."""
    pair = TEXTS.get(normalize(text)) if lang in ("en", "tg") else None
    return pair[0 if lang == "en" else 1] if pair else text


def detect(request):
    for value in (request.GET.get("lang"), request.COOKIES.get(COOKIE)):
        if value in LANGS:
            return value
    for part in request.META.get("HTTP_ACCEPT_LANGUAGE", "").split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in LANGS:
            return code
    return "ru"


def format_date(iso, lang):
    year, month, day = iso.split("-")
    return f"{int(day)} {MONTHS[lang][int(month) - 1]} {year}"
