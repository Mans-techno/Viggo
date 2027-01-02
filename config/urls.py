from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from pages import views as pages

urlpatterns = [
    path(settings.ADMIN_PATH, admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("learning.urls")),
    path("", pages.landing, name="landing"),
    path("login/", pages.login, name="login"),
    path("register/", pages.register, name="register"),
    path("app/", pages.app, name="app"),
    path("settings/", pages.settings_page, name="settings"),
    path("about/", pages.about, name="about"),
    path("help/", pages.help_page, name="help"),
    path("download/", pages.download, name="download"),
    path("privacy/", pages.privacy, name="privacy"),
    path("terms/", pages.terms, name="terms"),
    path("robots.txt", pages.robots_txt),
    path("favicon.ico", pages.favicon, {"name": "favicon.ico", "kind": "image/x-icon"}),
    path("favicon-120.png", pages.favicon, {"name": "favicon-120.png", "kind": "image/png"}),
    path("sitemap.xml", pages.sitemap_xml),
    path("ui/", pages.ui_kit),
    path("offline/", pages.offline),
    path("healthz", pages.healthz),
    path("manifest.webmanifest", pages.manifest),
    path("sw.js", pages.service_worker),
    path(".well-known/assetlinks.json", pages.assetlinks),
]

handler404 = "pages.views.not_found"
handler500 = "pages.views.server_error"
