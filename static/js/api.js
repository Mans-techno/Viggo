/* Общий помощник для запросов к API.
   - добавляет CSRF-токен из cookie в заголовок X-CSRFToken
   - если access-токен истёк (401), один раз обновляет его и повторяет запрос
   - показывает уведомления */
(function () {
  'use strict';

  function cookie(name) {
    var m = document.cookie.match('(?:^|; )' + name.replace(/[.$?*|{}()[\]\\/+^]/g, '\\$&') + '=([^;]*)');
    return m ? decodeURIComponent(m[1]) : '';
  }

  var refreshing = null;
  function refresh() {
    if (!refreshing) {
      refreshing = fetch('/api/auth/refresh/', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'X-CSRFToken': cookie('csrftoken'), 'Content-Type': 'application/json' }, body: '{}'
      }).then(function (r) { return r.ok; }).catch(function () { return false; })
        .finally(function () { setTimeout(function () { refreshing = null; }, 0); });
    }
    return refreshing;
  }

  function ensureCsrf() {
    if (cookie('csrftoken')) return Promise.resolve();
    return fetch('/api/auth/csrf/', { credentials: 'same-origin' }).then(function () {});
  }

  function request(method, url, body, retried) {
    return ensureCsrf().then(function () {
      var opts = { method: method, credentials: 'same-origin', headers: { 'Accept': 'application/json' } };
      if (method !== 'GET') {
        opts.headers['X-CSRFToken'] = cookie('csrftoken');
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body || {});
      }
      return fetch(url, opts);
    }).then(function (r) {
      if (r.status === 401 && !retried && url.indexOf('/api/auth/') !== 0) {
        return refresh().then(function (ok) {
          if (ok) return request(method, url, body, true);
          var next = encodeURIComponent(location.pathname + location.search);
          location.href = '/login/?next=' + next;
          return new Promise(function () {});
        });
      }
      if (r.status === 204) return { ok: true, status: 204, data: {} };
      return r.json().catch(function () { return {}; }).then(function (data) {
        return { ok: r.ok, status: r.status, data: data };
      });
    }).catch(function () {
      return { ok: false, status: 0, data: { error: 'Нет связи с сервером. Проверь интернет.' } };
    });
  }

  function toast(text, kind) {
    var box = document.getElementById('toasts'); if (!box) return;
    var t = document.createElement('div'); t.className = 'toast' + (kind ? ' ' + kind : ''); t.textContent = text;
    box.appendChild(t); setTimeout(function () { t.remove(); }, 3800);
  }

  function showFieldErrors(form, data, map) {
    form.querySelectorAll('.field-error').forEach(function (e) { e.textContent = ''; });
    form.querySelectorAll('[aria-invalid]').forEach(function (e) { e.removeAttribute('aria-invalid'); });
    var fields = (data && data.fields) || {}; var shown = false;
    Object.keys(fields).forEach(function (k) {
      var id = (map && map[k]) || k; var err = document.getElementById('err-' + id); var input = document.getElementById(id);
      if (err) { err.textContent = fields[k]; shown = true; }
      if (input) input.setAttribute('aria-invalid', 'true');
    });
    return shown;
  }

  function closeOnBackdrop(dlg) {
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
    dlg.querySelectorAll('[data-close]').forEach(function (b) { b.addEventListener('click', function () { dlg.close(); }); });
  }

  window.Viggo = {
    get: function (u) { return request('GET', u); },
    post: function (u, b) { return request('POST', u, b); },
    patch: function (u, b) { return request('PATCH', u, b); },
    del: function (u) { return request('DELETE', u); },
    toast: toast, showFieldErrors: showFieldErrors, closeOnBackdrop: closeOnBackdrop,
    logout: function () { return request('POST', '/api/auth/logout/').then(function () { location.href = '/login/'; }); }
  };
})();
