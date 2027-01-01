/* Связь приложения с сервером Viggo.
   Только API: интерфейс лежит внутри приложения, сайт не открывается.
   Вход по токенам: короткий access (15 минут) и длинный refresh, оба хранятся на устройстве.
   Когда access истекает, один раз обмениваем refresh на новую пару и повторяем запрос. */
(function () {
  'use strict';

  var BASE = window.VIGGO_CONFIG.api;
  var KEY = 'viggo:tokens';
  var NO_REFRESH = ['/api/auth/login/', '/api/auth/register/', '/api/auth/refresh/', '/api/auth/logout/'];

  function read() { try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch (e) { return null; } }
  function write(t) { try { if (t) localStorage.setItem(KEY, JSON.stringify(t)); else localStorage.removeItem(KEY); } catch (e) { /* хранилище недоступно */ } }
  var tokens = read();
  var listeners = [];

  function setTokens(access, refresh) { tokens = access && refresh ? { access: access, refresh: refresh } : null; write(tokens); }
  function sessionEnded() {
    setTokens(null);
    listeners.forEach(function (fn) { try { fn(); } catch (e) { /* слушатель упал — остальные работают */ } });
  }

  function raw(method, url, body, token) {
    var headers = { 'Accept': 'application/json', 'X-Viggo-Client': 'app' };
    var opts = { method: method, headers: headers, credentials: 'omit', cache: 'no-store' };
    if (token) headers['Authorization'] = 'Bearer ' + token;
    if (method !== 'GET') { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body || {}); }
    return fetch(BASE + url, opts).then(function (r) {
      if (r.status === 204) return { ok: true, status: 204, data: {} };
      return r.json().catch(function () { return {}; }).then(function (data) { return { ok: r.ok, status: r.status, data: data || {} }; });
    }).catch(function () {
      return { ok: false, status: 0, data: { error: navigator.onLine ? 'Сервер Viggo не отвечает. Попробуй чуть позже.' : 'Нет интернета. Проверь подключение.' } };
    });
  }

  var refreshing = null;
  function refresh() {
    if (!tokens) return Promise.resolve(false);
    if (!refreshing) {
      var sent = tokens.refresh;
      refreshing = raw('POST', '/api/auth/refresh/', { refresh: sent }).then(function (r) {
        if (r.ok && r.data.access) { setTokens(r.data.access, r.data.refresh); return true; }
        if (r.status === 401 && tokens && tokens.refresh === sent) sessionEnded();
        return false;  // нет сети: токены оставляем, попробуем позже
      }).then(function (v) { refreshing = null; return v; });
    }
    return refreshing;
  }

  function request(method, url, body, retried) {
    return raw(method, url, body, tokens && tokens.access).then(function (r) {
      if (r.status === 401 && !retried && tokens && NO_REFRESH.indexOf(url) === -1) {
        return refresh().then(function (ok) { return ok ? request(method, url, body, true) : r; });
      }
      if (r.status === 401 && NO_REFRESH.indexOf(url) === -1 && !tokens) sessionEnded();
      return r;
    });
  }

  /* Потоковый ответ модели: сервер шлёт строки JSON (start, delta…, done) по мере генерации.
     onEvent вызывается на каждую строку. Если сервер ответил обычным JSON (повтор, ошибка) —
     возвращаем его как обычный ответ. */
  function streamOnce(url, body, onEvent) {
    var headers = { 'Accept': 'application/x-ndjson, application/json', 'X-Viggo-Client': 'app', 'Content-Type': 'application/json' };
    if (tokens) headers['Authorization'] = 'Bearer ' + tokens.access;
    return fetch(BASE + url, { method: 'POST', headers: headers, body: JSON.stringify(body || {}), credentials: 'omit', cache: 'no-store' })
      .then(function (r) {
        var type = r.headers.get('Content-Type') || '';
        if (type.indexOf('ndjson') === -1 || !r.body) {
          return r.json().catch(function () { return {}; }).then(function (data) { return { ok: r.ok, status: r.status, data: data || {} }; });
        }
        var reader = r.body.getReader(), dec = new TextDecoder(), buf = '', last = null;
        // Отвечаем сразу, как пришёл «done»: после него сервер ещё может прислать служебные строки
        // (например, отмеченную тему), их обрабатываем в фоне, не задерживая чат.
        return new Promise(function (resolve) {
          var settled = false;
          function finish(v) { if (!settled) { settled = true; resolve(v); } }
          function handle(lineText) {
            if (!lineText.trim()) return;
            var ev; try { ev = JSON.parse(lineText); } catch (e) { return; }
            try { onEvent(ev); } catch (e) { /* ошибка в обработчике не рвёт поток */ }
            if (ev.type === 'error') { finish({ ok: false, status: 503, data: ev }); return; }
            if (ev.type === 'done') { last = ev; finish({ ok: true, status: r.status, data: ev }); }
          }
          function pump() {
            reader.read().then(function (res) {
              if (res.done) {
                handle(buf);
                finish(last ? { ok: true, status: r.status, data: last } : { ok: false, status: 0, data: { error: 'Связь оборвалась. Нажми «Повторить».' } });
                return;
              }
              buf += dec.decode(res.value, { stream: true });
              var lines = buf.split('\n'); buf = lines.pop();
              lines.forEach(handle);
              pump();
            }, function () {
              finish(last ? { ok: true, status: r.status, data: last } : { ok: false, status: 0, data: { error: 'Связь оборвалась. Нажми «Повторить».' } });
            });
          }
          pump();
        });
      })
      .catch(function () {
        return { ok: false, status: 0, data: { error: navigator.onLine ? 'Сервер Viggo не отвечает. Попробуй чуть позже.' : 'Нет интернета. Проверь подключение.' } };
      });
  }
  function stream(url, body, onEvent) {
    return streamOnce(url, body, onEvent).then(function (r) {
      if (r.status === 401 && tokens) {
        return refresh().then(function (ok) { return ok ? streamOnce(url, body, onEvent) : r; });
      }
      return r;
    });
  }

  // Загрузка вложения (multipart). Для голосовых сервер сразу возвращает расшифровку.
  function uploadOnce(file, name, extra) {
    var fd = new FormData(); fd.append('file', file, name || file.name || 'file');
    if (extra) Object.keys(extra).forEach(function (k) { fd.append(k, extra[k]); });
    var headers = { 'Accept': 'application/json', 'X-Viggo-Client': 'app' };
    if (tokens) headers['Authorization'] = 'Bearer ' + tokens.access;
    return fetch(BASE + '/api/upload/', { method: 'POST', headers: headers, body: fd, credentials: 'omit', cache: 'no-store' })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (data) {
          if (r.status === 413 && !data.error) data.error = 'Файл больше 4 МБ. Сожми его или пришли часть.';
          return { ok: r.ok, status: r.status, data: data || {} };
        });
      })
      .catch(function () { return { ok: false, status: 0, data: { error: navigator.onLine ? 'Не получилось загрузить файл. Попробуй ещё раз.' : 'Нет интернета. Проверь подключение.' } }; });
  }
  function upload(file, name, extra) {
    return uploadOnce(file, name, extra).then(function (r) {
      if (r.status === 401 && tokens) return refresh().then(function (ok) { return ok ? uploadOnce(file, name, extra) : r; });
      return r;
    });
  }
  // Фото из чата: доступны только владельцу, поэтому грузим с токеном и показываем как blob
  var blobCache = {};
  function imageUrl(id) {
    if (blobCache[id]) return blobCache[id];
    var get = function () {
      return fetch(BASE + '/api/attachments/' + id + '/', { headers: tokens ? { 'Authorization': 'Bearer ' + tokens.access, 'X-Viggo-Client': 'app' } : {}, credentials: 'omit' });
    };
    blobCache[id] = get().then(function (r) {
      if (r.status === 401 && tokens) return refresh().then(function (ok) { return ok ? get() : r; });
      return r;
    }).then(function (r) {
      if (!r.ok) throw new Error('image ' + r.status);
      return r.blob();
    }).then(function (b) { return URL.createObjectURL(b); })
      .catch(function (e) { delete blobCache[id]; throw e; });
    return blobCache[id];
  }

  function toast(text, kind) { if (window.ViggoUI) window.ViggoUI.toast(text, kind === 'error' ? 'error' : (kind || 'info')); }

  function showFieldErrors(form, data, map) {
    form.querySelectorAll('.field-error').forEach(function (e) { e.textContent = ''; });
    form.querySelectorAll('[aria-invalid]').forEach(function (e) { e.removeAttribute('aria-invalid'); });
    var fields = (data && data.fields) || {}; var shown = false;
    Object.keys(fields).forEach(function (k) {
      var id = (map && map[k]) || k; var err = document.getElementById('err-' + id); var input = document.getElementById(id);
      var msg = fields[k]; if (Array.isArray(msg)) msg = msg.join(' ');
      if (err) { err.textContent = msg; shown = true; }
      if (input) input.setAttribute('aria-invalid', 'true');
    });
    return shown;
  }

  window.Viggo = {
    get: function (u) { return request('GET', u); },
    post: function (u, b) { return request('POST', u, b); },
    patch: function (u, b) { return request('PATCH', u, b); },
    del: function (u) { return request('DELETE', u); },
    stream: stream,
    upload: upload,
    imageUrl: imageUrl,
    // Восстановление пароля без входа
    resetRequest: function (email) { return raw('POST', '/api/auth/reset/request/', { email: email }); },
    resetConfirm: function (data) {
      return raw('POST', '/api/auth/reset/confirm/', data).then(function (r) {
        if (r.ok && r.data.access) setTokens(r.data.access, r.data.refresh);
        return r;
      });
    },
    // Вход и регистрация: токены приходят в теле ответа
    signIn: function (mode, data) {
      return raw('POST', '/api/auth/' + mode + '/', data).then(function (r) {
        if (r.ok && r.data.access) setTokens(r.data.access, r.data.refresh);
        return r;
      });
    },
    // Вход через Google: начать (без входа) и спросить, вошёл ли человек в браузере
    googleStart: function (hash) { return raw('POST', '/api/auth/google/start/', { verifier_hash: hash }); },
    googlePoll: function (state, verifier) {
      return raw('POST', '/api/auth/google/poll/', { state: state, verifier: verifier }).then(function (r) {
        if (r.ok && r.data.access) setTokens(r.data.access, r.data.refresh);
        return r;
      });
    },
    googleToken: function (state, verifier, idToken) {
      return raw('POST', '/api/auth/google/token/', { state: state, verifier: verifier, id_token: idToken }).then(function (r) {
        if (r.ok && r.data.access) setTokens(r.data.access, r.data.refresh);
        return r;
      });
    },
    publicGet: function (u) { return raw('GET', u); },
    setTokens: setTokens,
    hasSession: function () { return !!tokens; },
    onSessionEnd: function (fn) { listeners.push(fn); },
    logout: function () {
      var t = tokens;
      var done = function () { sessionEnded(); };
      if (!t) { done(); return Promise.resolve(); }
      return raw('POST', '/api/auth/logout/', { refresh: t.refresh }, t.access).then(done, done);
    },
    toast: toast, showFieldErrors: showFieldErrors,
    closeOnBackdrop: function () { /* окна настраивает ui.js */ }
  };
})();
