# Viggo для Android

Обычное Android-приложение с WebView. Интерфейс (вход, чат, настройки) лежит **внутри APK**:
он собирается из `client/` командой `python client/build.py` и подключается как assets.
Сайт приложение не открывает, с сервером общается только через API по токенам.

- Сборка и публикация — GitHub Actions (`.github/workflows/apps.yml`).
- Ключ подписи — секреты `ANDROID_KEYSTORE_BASE64` и `ANDROID_KEYSTORE_PASSWORD`.
- Адрес сервера API — переменная `VIGGO_API` в workflow. Сменился домен — поменяй её и
  пересобери приложение.
