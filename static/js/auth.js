(function () {
  'use strict';
  var form = document.getElementById('auth-form'); if (!form) return;
  var mode = form.dataset.mode;
  var btn = document.getElementById('submit');
  var errBox = document.getElementById('form-error');
  var pass = document.getElementById('password');

  document.getElementById('pass-toggle').addEventListener('click', function () {
    var show = pass.type === 'password';
    pass.type = show ? 'text' : 'password';
    if (!this.hasAttribute('data-icon')) this.textContent = show ? 'Скрыть' : 'Показать';
    this.setAttribute('aria-pressed', String(show));
    this.setAttribute('aria-label', show ? 'Скрыть пароль' : 'Показать пароль');
  });

  // Индикатор надёжности пароля (подсказка, настоящая проверка на сервере)
  var bar = document.getElementById('strength-bar'), txt = document.getElementById('strength-text');
  if (bar) pass.addEventListener('input', function () {
    var v = pass.value, score = 0;
    if (v.length >= 8) score++; if (v.length >= 12) score++;
    if (/[a-zа-я]/.test(v) && /[A-ZА-Я]/.test(v)) score++;
    if (/\d/.test(v)) score++; if (/[^\w\s]/.test(v)) score++;
    var levels = [['0%', 'var(--danger)', 'Минимум 8 символов. Не только цифры и не слишком простой.'],
      ['25%', 'var(--danger)', 'Слабый пароль'], ['50%', '#FBBF24', 'Средний пароль'],
      ['75%', '#FBBF24', 'Хороший пароль'], ['100%', 'var(--accent)', 'Надёжный пароль']];
    var l = levels[v ? Math.min(4, Math.max(1, score)) : 0];
    bar.style.width = l[0]; bar.style.background = l[1]; txt.textContent = l[2];
  });

  function next() {
    var n = new URLSearchParams(location.search).get('next') || '/app/';
    // Только внутренние ссылки: защита от открытого редиректа
    return (n.charAt(0) === '/' && n.charAt(1) !== '/' && n.charAt(1) !== '\\') ? n : '/app/';
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    errBox.hidden = true;
    var data = { email: form.email.value.trim(), password: pass.value };
    if (mode === 'register') data.name = form.name.value.trim();

    // Быстрая проверка до отправки
    var local = {};
    if (mode === 'register' && data.name.length < 2) local.name = 'Напиши имя';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) local.email = 'Проверь email';
    if (data.password.length < (mode === 'register' ? 8 : 1)) local.password = mode === 'register' ? 'Минимум 8 символов' : 'Введи пароль';
    if (Object.keys(local).length) { Viggo.showFieldErrors(form, { fields: local }); return; }

    btn.disabled = true; btn.setAttribute('aria-busy', 'true');
    Viggo.post('/api/auth/' + mode + '/', data).then(function (r) {
      if (r.ok) { location.href = next(); return; }
      btn.disabled = false; btn.removeAttribute('aria-busy');
      if (!Viggo.showFieldErrors(form, r.data)) { errBox.textContent = r.data.error || 'Не получилось. Попробуй ещё раз.'; errBox.hidden = false; }
    });
  });
})();
