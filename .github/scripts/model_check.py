"""Временный замер скорости ответов (ветка check-language, в main не попадает)."""
import json, secrets, sys, time, requests
from concurrent.futures import ThreadPoolExecutor
B = sys.argv[1].rstrip("/"); s = requests.Session(); s.headers.update({"Referer": B + "/", "Origin": B})
def call(m, p, d=None): return s.request(m, B + p, json=d or {}, headers={"X-CSRFToken": s.cookies.get("csrftoken", "")}, timeout=90)
s.get(B + "/api/auth/csrf/", timeout=30).raise_for_status()
pw = secrets.token_urlsafe(18) + "Aa1!"
call("POST", "/api/auth/register/", {"name": "Замер скорости", "email": f"viggo-speed-check-{secrets.token_hex(4)}@example.com", "password": pw}).raise_for_status()
def new(): return call("POST", "/api/conversations/").json()["conversation"]["id"]
def ask(tag, c, q):
    t0 = time.time(); first = None; kinds = {}; n = 0; last = t0; gap = 0; end = {}
    r = requests.post(f"{B}/api/conversations/{c}/messages/?stream=1", json={"content": q}, cookies=s.cookies, stream=True, timeout=120,
                      headers={"Referer": B + "/", "Origin": B, "X-CSRFToken": s.cookies.get("csrftoken", "")})
    for line in r.iter_lines():
        if not line: continue
        ev = json.loads(line); k = ev.get("type", "?"); kinds[k] = kinds.get(k, 0) + 1; now = time.time()
        if k not in ("done", "error", "start", "status", "ping"):
            if first is None: first = now - t0
            else: gap = max(gap, now - last)
            last = now
        if k in ("done", "error"): end = ev; done = now - t0
    text = (end.get("assistant_message") or {}).get("content", "")
    print(f"ЗАМЕР {tag}: http={r.status_code} первые слова={first and round(first,1)}с весь ответ={round(done,1) if end else None}с макс.пауза={round(gap,1)}с знаков={len(text)} модель={(end.get('assistant_message') or {}).get('model')} демо={end.get('demo')} события={kinds} {end.get('error','')}", flush=True)
try:
    c = new()
    for i, q in enumerate(["Что такое JOIN в SQL?", "А чем LEFT JOIN отличается?", "Дай простой пример на Python: цикл for", "Объясни коротко, что такое индекс"], 1):
        ask(f"подряд {i}", c, q)
    time.sleep(65)
    cs = [new() for _ in range(3)]
    with ThreadPoolExecutor(3) as ex: list(ex.map(lambda x: ask(*x), [(f"сразу трое {i+1}", cs[i], q) for i, q in enumerate(["Что такое GROUP BY?", "Что такое функция в Python?", "Как решить x^2-5x+6=0?"])]))
finally:
    print("УДАЛЁН", call("POST", "/api/auth/delete/", {"password": pw}).status_code)
