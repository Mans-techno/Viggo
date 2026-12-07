(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };

  // ---------- Вкладки (стрелки влево/вправо тоже работают) ----------
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role=tab]'));
  function select(tab) {
    tabs.forEach(function (t) {
      var on = t === tab; t.setAttribute('aria-selected', String(on)); t.tabIndex = on ? 0 : -1;
      $(t.getAttribute('aria-controls')).hidden = !on;
    });
    history.replaceState(null, '', '#' + tab.id.replace('tab-', ''));
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { select(t); });
    t.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (!d) return;
      var n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus();
    });
  });
  var start = $('tab-' + location.hash.slice(1)); if (start) select(start);

  // ---------- Профиль ----------
  var pf = $('profile-form');
  Viggo.get('/api/auth/me/').then(function (r) {
    if (!r.ok) return; var u = r.data.user;
    $('s-name').value = u.name; $('s-email').value = u.email; $('s-level').value = u.level;
    $('s-style').value = u.answer_style; $('s-lang').value = u.language; $('s-goals').value = u.goals; $('s-auto').checked = u.auto_memory;
  });
  pf.addEventListener('submit', function (e) {
    e.preventDefault();
    var body = { name: $('s-name').value.trim(), level: $('s-level').value, answer_style: $('s-style').value,
      language: $('s-lang').value, goals: $('s-goals').value.trim(), auto_memory: $('s-auto').checked };
    Viggo.patch('/api/auth/me/', body).then(function (r) {
      if (r.ok) Viggo.toast('Сохранено', 'ok');
      else if (!Viggo.showFieldErrors(pf, r.data, { name: 's-name' })) Viggo.toast(r.data.error || 'Не получилось', 'error');
    });
  });

  // ---------- Пароль ----------
  var pw = $('password-form');
  pw.addEventListener('submit', function (e) {
    e.preventDefault();
    Viggo.post('/api/auth/password/', { current_password: $('p-current').value, new_password: $('p-new').value }).then(function (r) {
      if (r.ok) { pw.reset(); Viggo.showFieldErrors(pw, {}); Viggo.toast('Пароль изменён. Другие устройства вышли из аккаунта.', 'ok'); }
      else if (!Viggo.showFieldErrors(pw, r.data, { current_password: 'p-current', new_password: 'p-new' })) Viggo.toast(r.data.error || 'Не получилось', 'error');
    });
  });
  $('logout-btn').addEventListener('click', Viggo.logout);

  // ---------- Данные ----------
  var dlg = $('confirm-dlg'), action = null; Viggo.closeOnBackdrop(dlg);
  function confirmThen(title, text, fn) { $('confirm-title').textContent = title; $('confirm-text').textContent = text; action = fn; dlg.showModal(); }
  $('confirm-ok').addEventListener('click', function () { dlg.close(); if (action) action(); });
  $('clear-memory').addEventListener('click', function () {
    confirmThen('Очистить память?', 'Viggo забудет всё, что знает о тебе.', function () {
      Viggo.del('/api/memory/').then(function (r) { Viggo.toast(r.ok ? 'Память очищена' : 'Не получилось', r.ok ? 'ok' : 'error'); });
    });
  });
  $('clear-history').addEventListener('click', function () {
    confirmThen('Удалить все диалоги?', 'Все диалоги удалятся навсегда.', function () {
      Viggo.del('/api/history/').then(function (r) { Viggo.toast(r.ok ? 'Диалоги удалены' : 'Не получилось', r.ok ? 'ok' : 'error'); });
    });
  });
  var df = $('delete-form');
  df.addEventListener('submit', function (e) {
    e.preventDefault();
    var pass = $('d-pass').value; if (!pass) { Viggo.showFieldErrors(df, { fields: { 'd-pass': 'Введи пароль' } }); return; }
    confirmThen('Удалить аккаунт навсегда?', 'Аккаунт, диалоги и память исчезнут. Вернуть их будет нельзя.', function () {
      Viggo.post('/api/auth/delete/', { password: pass }).then(function (r) {
        if (r.ok) location.href = '/';
        else Viggo.showFieldErrors(df, { fields: { 'd-pass': r.data.error || 'Не получилось' } });
      });
    });
  });
})();
