"""Проверка тестового APK в Android-эмуляторе (запускает .github/workflows/phone-check.yml).

Ставит APK, открывает Viggo, подключается к WebView через DevTools (только тестовая сборка)
и проверяет плагины в настоящем WebView телефона: SQL-песочница загружает WebAssembly,
кнопка «Запустить» выводит таблицу, экран «Плагины» на месте. Скриншоты — в phone-check/.

    python .github/scripts/phone_check.py путь/к/app-debug.apk
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket  # websocket-client

OUT = Path("phone-check")
PKG = "com.viggo.app"


def adb(*args, check=True):
    return subprocess.run(["adb", *args], capture_output=True, text=True, check=check).stdout


def shot(name):
    png = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, check=True).stdout
    (OUT / f"{name}.png").write_bytes(png)


def devtools_page():
    for _ in range(30):
        unix = adb("shell", "cat", "/proc/net/unix")
        socks = re.findall(r"@(webview_devtools_remote_\d+)", unix)
        if socks:
            adb("forward", "tcp:9222", f"localabstract:{socks[-1]}")
            try:
                pages = json.load(urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5))
                pages = [p for p in pages if p.get("type") == "page" and "index.html" in p.get("url", "")]
                if pages:
                    return pages[0]
            except OSError:
                pass
        time.sleep(2)
    raise SystemExit("WebView DevTools не найден: приложение не открылось или сборка не тестовая")


class Page:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=60, suppress_origin=True)
        self.n = 0

    def call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def js(self, code):
        r = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description") or r["exceptionDetails"])
        return r["result"].get("value")


def main(apk):
    OUT.mkdir(exist_ok=True)
    adb("install", "-r", apk)
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity")
    time.sleep(8)
    shot("1-start")
    page = Page(devtools_page()["webSocketDebuggerUrl"])
    results = {}

    def check(name, ok, detail=""):
        results[name] = {"ok": bool(ok), "detail": detail}
        print(("ok   " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))

    info = page.js("({ua: navigator.userAgent, plugins: window.ViggoPlugins && ViggoPlugins.active(),"
                   " box: !!window.ViggoSqlBox, section: !!document.getElementById('sec-plugins'),"
                   " switches: document.querySelectorAll('#plugin-list .switch').length})")
    check("WebView", True, info["ua"])
    check("Плагины подключены, SQL-песочница включена по умолчанию", info["plugins"] == ["sql"] and info["box"], str(info["plugins"]))
    check("Экран «Плагины» есть в настройках", info["section"] and info["switches"] == 1, f"переключателей: {info['switches']}")

    r = page.js("ViggoSqlBox.run(\"SELECT d.name, COUNT(e.id) AS people FROM departments d "
                "LEFT JOIN employees e ON e.department_id = d.id GROUP BY d.id ORDER BY people DESC\")")
    rows = (r.get("results") or [{}])[0].get("rows", [])
    check("sql.js (WebAssembly) работает в WebView телефона", not r.get("error") and len(rows) == 4, r.get("error") or str(rows))

    # Кнопка «Запустить» в ответе: рисуем ответ поверх экрана, нажимаем, ждём таблицу
    out = page.js("""new Promise(function (done) {
      var box = document.createElement('div');
      box.id = 'phone-check';
      box.style.cssText = 'position:fixed;inset:0;z-index:99999;overflow:auto;padding:16px;background:var(--bg,#0a0a0b);color:var(--text,#fff)';
      document.body.appendChild(box);
      ViggoMarkdown.render(box, 'Проверка SQL-песочницы на телефоне:\\n```sql\\nSELECT name, position, salary FROM employees\\nWHERE salary > 8000\\nORDER BY salary DESC;\\n```');
      var btn = box.querySelector('.md-run');
      if (!btn) { done({button: false}); return; }
      btn.click();
      setTimeout(function () {
        var res = box.querySelector('.md-result');
        done({button: true, rows: res ? res.querySelectorAll('tbody tr').length : -1,
              text: res ? res.textContent.slice(0, 200) : '', ask: !!box.querySelector('.md-ask')});
      }, 2500);
    })""")
    shot("2-run")
    check("Кнопка «Запустить» показывает таблицу результата", out.get("button") and out.get("rows") == 5, out.get("text", ""))
    check("Кнопка «Спросить Viggo» под результатом", out.get("ask"))

    page.js("""(function () {
      var b = document.getElementById('phone-check'); if (b) b.remove();
      document.querySelectorAll('[id^="screen-"]').forEach(function (s) { s.hidden = s.id !== 'screen-settings'; });
      var st = document.getElementById('screen-settings'); st.hidden = false; st.style.display = '';
      document.getElementById('settings-menu').hidden = true;
      document.querySelectorAll('.set-section').forEach(function (s) { s.hidden = s.id !== 'sec-plugins'; });
      document.getElementById('settings-title').textContent = 'Плагины';
      return true;
    })()""")
    time.sleep(1)
    shot("3-plugins")

    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    if not all(v["ok"] for v in results.values()):
        raise SystemExit("Есть непройденные проверки")


if __name__ == "__main__":
    main(sys.argv[1])
