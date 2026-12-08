"""Собирает интерфейс приложений Viggo в client/dist.

Интерфейс целиком лежит внутри APK и установщика Windows и общается с сервером
только через API. Общие файлы (стили, разметка ответов, чат) берутся из static/,
чтобы не держать две копии.

    python client/build.py                       # сервер по умолчанию
    VIGGO_API=https://api.viggo.tj python client/build.py
"""
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "client" / "src"
DIST = ROOT / "client" / "dist"
STATIC = ROOT / "static"

SHARED = [
    "css/tokens.css", "css/components.css", "css/auth.css", "css/chat.css",
    "js/theme.js", "js/ui.js", "js/markdown.js", "js/chat.js",
    "icons/icon-192.png", "icons/icon-512.png",
    "vendor",
]


def main():
    api = os.environ.get("VIGGO_API", "https://viggo-blue.vercel.app").rstrip("/")
    if not api.startswith("https://") and not os.environ.get("VIGGO_ALLOW_HTTP"):
        raise SystemExit("VIGGO_API должен начинаться с https://")
    version = os.environ.get("VIGGO_VERSION", "dev")

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(SRC, DIST)
    for rel in SHARED:
        src, dst = STATIC / rel, DIST / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)

    index = DIST / "index.html"
    index.write_text(index.read_text(encoding="utf-8").replace("__API__", api), encoding="utf-8")
    (DIST / "js" / "config.js").write_text(
        "/* Создано client/build.py */\nwindow.VIGGO_APP = true;\nwindow.VIGGO_CONFIG = "
        + json.dumps({"api": api, "version": version}, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"client/dist готов: {size / 1024:.0f} КБ, сервер {api}, версия {version}")


if __name__ == "__main__":
    main()
