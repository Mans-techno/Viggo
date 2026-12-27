"""Язык сайта: переключатель, запоминание и полнота переводов."""
import re

import pytest
from django.test import Client

from pages.i18n import normalize
from pages.translations import TEXTS

pytestmark = pytest.mark.django_db
PAGES = ("/", "/download/", "/help/", "/privacy/", "/terms/")


@pytest.fixture(autouse=True)
def release(monkeypatch):
    from pages import views
    monkeypatch.setattr(views, "latest_release", lambda: {
        "android": {"url": "https://example.com/Viggo.apk", "size_mb": 1.2}, "version": "app-v9", "number": "0.3.9",
        "published": "2026-12-25"})


def visible(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return normalize(re.sub(r"<[^>]+>", " ", html))


def test_switch_and_remember():
    c = Client()
    assert '<html lang="ru">' in c.get("/").content.decode()
    r = c.get("/?lang=tg")
    assert '<html lang="tg">' in r.content.decode() and "Боргирии барнома" in r.content.decode()
    assert "25 декабри 2026" in c.get("/download/").content.decode()  # выбор запомнился
    assert "Get the app" in c.get("/help/?lang=en").content.decode()
    assert '<html lang="en">' in c.get("/?lang=xx").content.decode()  # неизвестный язык ничего не меняет


def test_browser_language():
    assert '<html lang="tg">' in Client().get("/", HTTP_ACCEPT_LANGUAGE="tg-TJ,ru;q=0.8").content.decode()
    assert '<html lang="ru">' in Client().get("/", HTTP_ACCEPT_LANGUAGE="de,fr").content.decode()


@pytest.mark.parametrize("path", PAGES)
def test_site_translations(path):
    """Английская страница без кириллицы (кроме подписей из приложения в скобках) и без пропусков в таджикской."""
    en = visible(Client().get(path + "?lang=en").content.decode())
    assert not re.findall(r"[А-Яа-яЁё]+", re.sub(r"\([А-Яа-яЁё →]+\)", "", en))
    ru, tg = (visible(Client().get(f"{path}?lang={lang}").content.decode()) for lang in ("ru", "tg"))
    for text, (_, tajik) in TEXTS.items():
        if len(text) > 25 and text in ru and text != tajik:
            assert text not in tg, text


def test_not_found_is_translated():
    r = Client().get("/nope/?lang=en")
    assert r.status_code == 404 and "doesn&#x27;t exist" in r.content.decode()
