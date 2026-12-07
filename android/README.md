# Viggo для Android

Trusted Web Activity: приложение открывает сайт Viggo во весь экран, без адресной строки.
Собирается в GitHub Actions (`.github/workflows/apps.yml`) и публикуется в Releases.

- Ключ подписи — секреты `ANDROID_KEYSTORE_BASE64` и `ANDROID_KEYSTORE_PASSWORD`.
- Отпечаток ключа указан в `ANDROID_CERT_SHA256` (config/settings.py) и отдаётся сайтом
  в `/.well-known/assetlinks.json` — без этого Android покажет адресную строку.
- Сменить адрес сайта: переменная `VIGGO_HOST` в workflow.
