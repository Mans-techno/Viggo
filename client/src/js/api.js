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
    // Вход и регистрация: токены приходят в теле ответа
    signIn: function (mode, data) {
      return raw('POST', '/api/auth/' + mode + '/', data).then(function (r) {
        if (r.ok && r.data.access) setTokens(r.data.access, r.data.refresh);
        return r;
      });
    },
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
