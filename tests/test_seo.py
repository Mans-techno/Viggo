"""Что сайт рассказывает поисковикам: имя, главный адрес страницы и карта сайта."""
import json
import re
import xml.etree.ElementTree as ET

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def test_home_tells_google_the_site_name():
    html = Client().get("/").content.decode()
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
    site = next(x for x in data["@graph"] if x["@type"] == "WebSite")
    assert site["name"] == "Viggo" and site["url"] == "http://testserver/"
    assert '<meta property="og:site_name" content="Viggo">' in html


def test_canonical_keeps_language_and_drops_the_rest():
    c = Client()
    assert '<link rel="canonical" href="http://testserver/help/">' in c.get("/help/?utm_source=insta").content.decode()
    assert '<link rel="canonical" href="http://testserver/help/?lang=tg">' in c.get("/help/?lang=tg&utm_source=x").content.decode()


def test_sitemap_lists_only_open_pages():
    c = Client()
    assert "Sitemap: http://testserver/sitemap.xml" in c.get("/robots.txt").content.decode()
    r = c.get("/sitemap.xml")
    assert r["Content-Type"].startswith("application/xml")
    urls = [u.find(NS + "loc").text for u in ET.fromstring(r.content)]
    assert len(urls) == len(set(urls)) and "http://testserver/" in urls
    for url in urls:
        assert c.get(url.replace("http://testserver", "")).status_code == 200


def test_verification_code(settings):
    assert "google-site-verification" not in Client().get("/").content.decode()
    settings.GOOGLE_SITE_VERIFICATION = "abc123"
    assert '<meta name="google-site-verification" content="abc123">' in Client().get("/").content.decode()


@pytest.mark.parametrize("path, kind, magic", [("/favicon.ico", "image/x-icon", b"\x00\x00\x01\x00"), ("/favicon-120.png", "image/png", b"\x89PNG")])
def test_search_engines_find_the_icon(path, kind, magic):
    c = Client()
    r = c.get(path)
    assert r.status_code == 200 and r["Content-Type"] == kind and r.content.startswith(magic)
    assert f'href="{path}"' in c.get("/").content.decode()
