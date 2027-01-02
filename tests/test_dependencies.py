"""Vercel ставит библиотеки из pyproject.toml, тесты и обычный сервер — из requirements.txt."""
import re
import tomllib
from pathlib import Path

SERVER_ONLY = {"gunicorn", "uvicorn"}  # веб-сервер; на Vercel его роль выполняет сама платформа
ROOT = Path(__file__).resolve().parent.parent


def _names(lines):
    lines = (line.split("#")[0].strip().lower() for line in lines)
    return {re.split(r"[<>=~! ;]", line)[0] for line in lines if line and not line.startswith("-")}


def test_vercel_gets_every_library():
    vercel = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    assert _names((ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()) - _names(vercel) == SERVER_ONLY
