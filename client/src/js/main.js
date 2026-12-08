/* Приложение Viggo: экраны входа, чата и настроек.
   Переходы между экранами — через #адрес, поэтому кнопка «Назад» на Android работает как ожидается. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var UI = window.ViggoUI;
  var USER_KEY = 'viggo:user';
  var me = null;
  var chatStarted = false;

  function cachedUser() { try { return JSON.parse(localStorage.getItem(USER_KEY)) || null; } catch (e) { return null; } }
  function setUser(u) {
    me = u;
    try { if (u) localStorage.setItem(USER_KEY, JSON.stringify(u)); else localStorage.removeItem(USER_KEY); } catch (e) { /* без хранилища */ }
    if (!u) return;
    dispatchEvent(new CustomEvent('viggo:user', { detail: u }));
    $('me-name').textContent = u.name || '';
    $('me-email').textContent = u.email || '';
    $('me-initial').textContent = (u.name || 'V').charAt(0).toUpperCase();
    $('acc-email').textContent = 'Ты вошёл как ' + u.email;
    $('ph-name').textContent = u.name || ''; $('ph-email').textContent = u.email || '';
    $('ph-initial').textContent = (u.name || 'V').charAt(0).toUpperCase();
  }

  function show(name) {
    ['auth', 'chat', 'settings', 'progress'].forEach(function (s) { $('screen-' + s).hidden = s !== name; });
    $('boot').hidden = true;
    document.body.classList.toggle('chat-page', name !== 'auth');
  }

  /* ---------- Маршруты ---------- */
  function route() {
    if (!Viggo.hasSession()) { show('auth'); return; }
    var h = location.hash.replace(/^#\/?/, '');
    if (h.indexOf('settings') === 0) {
      show('settings');
      openSection(h.split('/')[1] || '');
      fillSettings();
      return;
    }
    if (h === 'progress') { show('progress'); window.ViggoProgress.load(); return; }
    show('chat');
    if (!chatStarted) { chatStarted = true; window.ViggoChat.start(me); }
  }

  window.ViggoApp = {
    // Разобрать тему в новом диалоге: переходим в чат и подставляем вопрос
    compose: function (text) {
      try { localStorage.removeItem('viggo:conv'); } catch (e) { /* без хранилища */ }
      location.hash = '';
      if (!chatStarted) { chatStarted = true; window.ViggoChat.start(me); }
      window.ViggoChat.compose(text);
    },
    // Открыть диалог с экрана «Прогресс»
    openConversation: function (id) {
      try { localStorage.setItem('viggo:conv', String(id)); } catch (e) { /* без хранилища */ }
      location.hash = '';
      if (chatStarted && window.ViggoChat.open) window.ViggoChat.open(id);
    }
  };
  addEventListener('hashchange', route);
  document.addEventListener('click', function (e) {
    var go = e.target.closest('[data-go]');
    if (!go) return;
    var to = go.getAttribute('data-go');
    if (to === 'chat' && history.length > 1 && location.hash) { history.back(); return; }
    location.hash = to === 'chat' ? '' : to;
  });

  Viggo.onSessionEnd(function () {
    setUser(null);
    try { localStorage.removeItem('viggo:conv'); } catch (e) { /* без хранилища */ }
    // Чистый старт: состояние чата прошлого пользователя не остаётся в памяти
    location.replace(location.pathname);
  });

  /* ---------- Вход и регистрация ---------- */
  var mode = 'login';
  var form = $('auth-form'), pass = $('password');
  function setMode(m) {
    mode = m;
    var reg = m === 'register';
    $('mode-login').setAttribute('aria-pressed', String(!reg));
    $('mode-register').setAttribute('aria-pressed', String(reg));
    $('auth-title').textContent = reg ? 'Создай аккаунт' : 'С возвращением';
    $('auth-sub').textContent = reg ? 'Viggo запомнит твой уровень и цели и будет объяснять под тебя.' : 'Продолжи учёбу с того места, где остановился.';
    $('name-field').hidden = !reg;
    $('strength').hidden = !reg; $('strength-text').hidden = !reg;
    $('submit-text').textContent = reg ? 'Создать аккаунт' : 'Войти';
    $('foot-login').hidden = reg; $('foot-register').hidden = !reg;
    pass.setAttribute('autocomplete', reg ? 'new-password' : 'current-password');
    $('forgot').hidden = reg;
    $('form-error').hidden = true;
    Viggo.showFieldErrors(form, {});
  }
  $('mode-login').addEventListener('click', function () { setMode('login'); });
  $('mode-register').addEventListener('click', function () { setMode('register'); $('name').focus(); });

  $('pass-toggle').addEventListener('click', function () {
    var showPass = pass.type === 'password';
    pass.type = showPass ? 'text' : 'password';
    this.setAttribute('aria-pressed', String(showPass));
    this.setAttribute('aria-label', showPass ? 'Скрыть пароль' : 'Показать пароль');
  });

  var bar = $('strength-bar'), txt = $('strength-text');
  pass.addEventListener('input', function () {
    if (mode !== 'register') return;
    var v = pass.value, score = 0;
    if (v.length >= 8) score++; if (v.length >= 12) score++;
    if (/[a-zа-я]/.test(v) && /[A-ZА-Я]/.test(v)) score++;
    if (/\d/.test(v)) score++; if (/[^\w\s]/.test(v)) score++;
    var levels = [['0%', 'var(--danger)', 'Минимум 8 символов. Не только цифры и не слишком простой.'],
      ['25%', 'var(--danger)', 'Слабый пароль'], ['50%', '#FBBF24', 'Средний пароль'],
      ['75%', '#FBBF24', 'Хороший пароль'], ['100%', 'var(--accent)', 'Надёжный пароль']];
    var l = levels[v ? Math.min(4, Math.max(1, score)) : 0];
    bar.style.setProperty('width', l[0]); bar.style.setProperty('background', l[1]); txt.textContent = l[2];
  });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var err = $('form-error'); err.hidden = true;
    var data = { email: $('email').value.trim(), password: pass.value };
    if (mode === 'register') data.name = $('name').value.trim();
    var local = {};
    if (mode === 'register' && data.name.length < 2) local.name = 'Напиши имя';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) local.email = 'Проверь email';
    if (data.password.length < (mode === 'register' ? 8 : 1)) local.password = mode === 'register' ? 'Минимум 8 символов' : 'Введи пароль';
    if (Object.keys(local).length) { Viggo.showFieldErrors(form, { fields: local }); return; }

    var btn = $('submit');
    UI.busy(btn, true);
    Viggo.signIn(mode, data).then(function (r) {
      if (r.ok) {
        setUser(r.data.user);
        pass.value = '';
        location.hash = '';
        UI.busy(btn, false);
        route();
        return;
      }
      UI.busy(btn, false);
      if (!Viggo.showFieldErrors(form, r.data)) { err.textContent = r.data.error || 'Не получилось. Попробуй ещё раз.'; err.hidden = false; }
    });
  });

  // «Условия» и «Конфиденциальность» — внутри приложения, без сайта
  document.querySelectorAll('[data-doc]').forEach(function (b) {
    b.addEventListener('click', function () {
      var d = b.getAttribute('data-doc');
      UI.openModal('doc-dlg', b);
      $('doc-title').textContent = d === 'terms' ? 'Условия использования' : 'Конфиденциальность';
      $('doc-text').textContent = $('doc-' + d).querySelector('p').textContent;
    });
  });

  /* ---------- Забыли пароль ---------- */
  var rForm = $('reset-form'), rStep = 1;
  function showReset(on) {
    form.hidden = on; rForm.hidden = !on;
    document.querySelector('.auth-switch').hidden = on;
    $('foot-login').hidden = on || mode === 'register'; $('foot-register').hidden = on || mode !== 'register';
    $('auth-title').textContent = on ? 'Новый пароль' : (mode === 'register' ? 'Создай аккаунт' : 'С возвращением');
    $('auth-sub').textContent = on ? 'Пришлём код на почту — введёшь его и задашь новый пароль.' : $('auth-sub').textContent;
    if (on) { setStep(1); $('r-email').value = $('email').value.trim(); $('r-email').focus(); }
    else if (mode === 'login') setMode('login');
  }
  function setStep(n) {
    rStep = n;
    $('reset-step2').hidden = n !== 2;
    $('reset-again').hidden = n !== 2;
    $('r-email').readOnly = n === 2;
    $('reset-submit-text').textContent = n === 2 ? 'Сменить пароль и войти' : 'Прислать код';
    $('reset-error').hidden = true;
    if (n === 1) $('reset-sent').hidden = true;
  }
  function sendCode() {
    var email = $('r-email').value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { Viggo.showFieldErrors(rForm, { fields: { 'r-email': 'Проверь email' } }); return Promise.resolve(); }
    Viggo.showFieldErrors(rForm, {});
    return Viggo.resetRequest(email).then(function (r) {
      if (r.ok) {
        $('reset-sent').textContent = 'Если аккаунт с адресом ' + email + ' есть, мы отправили на него код. Проверь и папку «Спам».';
        $('reset-sent').hidden = false;
        setStep(2); $('r-code').focus();
      } else if (!Viggo.showFieldErrors(rForm, r.data, { email: 'r-email' })) {
        $('reset-error').textContent = r.data.error || 'Не получилось отправить код. Попробуй позже.'; $('reset-error').hidden = false;
      }
    });
  }
  $('forgot').addEventListener('click', function () { showReset(true); });
  $('reset-back').addEventListener('click', function () { showReset(false); });
  $('reset-again').addEventListener('click', function () { sendCode(); });
  $('r-code').addEventListener('input', function () { this.value = this.value.replace(/\D/g, '').slice(0, 6); });
  rForm.addEventListener('submit', function (e) {
    e.preventDefault();
    var btn = $('reset-submit');
    if (rStep === 1) { UI.busy(btn, true); sendCode().then(function () { UI.busy(btn, false); }); return; }
    var code = $('r-code').value, pwd = $('r-pass').value, local = {};
    if (code.length !== 6) local['r-code'] = 'Введи 6 цифр из письма';
    if (pwd.length < 8) local['r-pass'] = 'Минимум 8 символов';
    if (Object.keys(local).length) { Viggo.showFieldErrors(rForm, { fields: local }); return; }
    UI.busy(btn, true);
    Viggo.resetConfirm({ email: $('r-email').value.trim(), code: code, new_password: pwd }).then(function (r) {
      UI.busy(btn, false);
      if (r.ok) { setUser(r.data.user); $('r-pass').value = ''; showReset(false); location.hash = ''; route(); Viggo.toast('Пароль изменён', 'success'); return; }
      if (!Viggo.showFieldErrors(rForm, r.data, { code: 'r-code', new_password: 'r-pass', email: 'r-email' })) {
        $('reset-error').textContent = r.data.error || 'Не получилось. Попробуй ещё раз.'; $('reset-error').hidden = false;
      }
    });
  });

  /* ---------- Настройки ---------- */
  // Настройки: главная — список разделов; раздел открывается отдельной страницей
  var SECTIONS = { profile: 'Обучение', security: 'Аккаунт', data: 'Данные', about: 'Помощь' };
  var currentSection = '';
  function openSection(name) {
    currentSection = SECTIONS[name] ? name : '';
    $('settings-menu').hidden = !!currentSection;
    document.querySelector('.profile-head').hidden = !!currentSection;
    Object.keys(SECTIONS).forEach(function (k) { $('sec-' + k).hidden = k !== currentSection; });
    $('settings-title').textContent = currentSection ? SECTIONS[currentSection] : 'Настройки';
    document.querySelector('#screen-settings .settings-body').scrollTop = 0;
  }
  $('settings-back').addEventListener('click', function () {
    // Из раздела — в список разделов, из списка — в чат
    if (currentSection) location.replace('#settings');
    else location.replace('#');
  });

  function segValue(field) {
    var on = document.querySelector('[data-field="' + field + '"] [aria-pressed="true"], [data-field="' + field + '"] [aria-checked="true"]');
    return on ? on.getAttribute('data-value') : undefined;
  }
  function segSet(group, value) {
    var attr = group.classList.contains('choice-list') ? 'aria-checked' : 'aria-pressed';
    group.querySelectorAll('button').forEach(function (b) { b.setAttribute(attr, String(b.getAttribute('data-value') === value)); });
  }
  document.querySelectorAll('[data-field]').forEach(function (g) {
    g.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      segSet(g, b.getAttribute('data-value')); saveSoon(0);
    });
  });

  function fillForm(u) {
    lastSaved = JSON.stringify({ name: u.name || '', goals: u.goals || '', auto_memory: !!u.auto_memory,
      level: u.level, answer_style: u.answer_style, language: u.language });
    $('s-name').value = u.name || '';
    $('s-goals').value = u.goals || '';
    $('s-auto').checked = !!u.auto_memory;
    document.querySelectorAll('[data-field]').forEach(function (g) { segSet(g, u[g.getAttribute('data-field')]); });
  }
  function fillSettings() {
    if (me) fillForm(me);
    Viggo.get('/api/auth/me/').then(function (r) {
      if (!r.ok) return;
      setUser(r.data.user);
      // Не затираем то, что человек уже начал менять
      var busy = saveTimer || document.activeElement === $('s-name') || document.activeElement === $('s-goals');
      if (!busy) fillForm(r.data.user);
    });
  }

  // Автосохранение: выбор — сразу, текст — после паузы в наборе
  var saveTimer = null, lastSaved = '';
  function profileBody() {
    return { name: $('s-name').value.trim(), goals: $('s-goals').value.trim(), auto_memory: $('s-auto').checked,
      level: segValue('level'), answer_style: segValue('answer_style'), language: segValue('language') };
  }
  function saveSoon(delay) { clearTimeout(saveTimer); saveTimer = setTimeout(saveProfile, delay); }
  function saveProfile() {
    saveTimer = null;
    var body = profileBody(), key = JSON.stringify(body), st = $('save-state'), f = $('profile-form');
    if (key === lastSaved) return;
    if (body.name.length < 2) { Viggo.showFieldErrors(f, { fields: { 's-name': 'Имя — хотя бы 2 буквы' } }); return; }
    st.className = 'save-state'; st.textContent = 'Сохраняю…';
    Viggo.patch('/api/auth/me/', body).then(function (r) {
      if (r.ok) {
        lastSaved = key; setUser(r.data.user); Viggo.showFieldErrors(f, {});
        st.className = 'save-state is-ok'; st.textContent = 'Сохранено';
        setTimeout(function () { if (st.textContent === 'Сохранено') st.textContent = ''; }, 2000);
      } else {
        st.textContent = '';
        if (!Viggo.showFieldErrors(f, r.data, { name: 's-name' })) Viggo.toast(r.data.error || 'Не удалось сохранить', 'error');
      }
    });
  }
  $('profile-form').addEventListener('submit', function (e) { e.preventDefault(); saveSoon(0); });
  $('s-name').addEventListener('input', function () { saveSoon(900); });
  $('s-goals').addEventListener('input', function () { saveSoon(900); });
  $('s-name').addEventListener('blur', function () { saveSoon(0); });
  $('s-goals').addEventListener('blur', function () { saveSoon(0); });
  $('s-auto').addEventListener('change', function () { saveSoon(0); });

  function markTheme() {
    var t = document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
    document.querySelectorAll('[data-theme-set]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-theme-set') === t)); });
  }
  document.querySelectorAll('[data-theme-set]').forEach(function (b) {
    b.addEventListener('click', function () { UI.setTheme(b.getAttribute('data-theme-set')); markTheme(); });
  });
  markTheme();

  $('password-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = this;
    Viggo.post('/api/auth/password/', { current_password: $('p-current').value, new_password: $('p-new').value }).then(function (r) {
      if (r.ok) {
        if (r.data.access) Viggo.setTokens(r.data.access, r.data.refresh);
        f.reset(); Viggo.showFieldErrors(f, {});
        Viggo.toast('Пароль изменён. Другие устройства вышли из аккаунта.', 'success');
      } else if (!Viggo.showFieldErrors(f, r.data, { current_password: 'p-current', new_password: 'p-new' })) Viggo.toast(r.data.error || 'Не удалось сменить пароль', 'error');
    });
  });
  $('logout-btn').addEventListener('click', function () { Viggo.logout(); });

  var pending = null;
  function confirmThen(title, text, okText, fn, from) {
    $('confirm-title').textContent = title; $('confirm-text').textContent = text; $('confirm-ok').textContent = okText;
    pending = fn; UI.openModal('confirm-dlg', from);
  }
  $('confirm-ok').addEventListener('click', function () { $('confirm-dlg').close(); if (pending) pending(); pending = null; });
  $('clear-memory').addEventListener('click', function () {
    confirmThen('Очистить память?', 'Viggo забудет всё, что знает о тебе. Диалоги останутся.', 'Очистить', function () {
      Viggo.del('/api/memory/').then(function (r) { Viggo.toast(r.ok ? 'Память очищена' : (r.data.error || 'Не удалось очистить'), r.ok ? 'success' : 'error'); });
    }, this);
  });
  $('clear-history').addEventListener('click', function () {
    confirmThen('Удалить все диалоги?', 'Все диалоги удалятся навсегда.', 'Удалить диалоги', function () {
      Viggo.del('/api/history/').then(function (r) {
        if (!r.ok) { Viggo.toast(r.data.error || 'Не удалось удалить', 'error'); return; }
        try { localStorage.removeItem('viggo:conv'); } catch (e) { /* без хранилища */ }
        Viggo.toast('Диалоги удалены', 'success');
        if (chatStarted) { location.hash = '#settings/data'; location.reload(); }
      });
    }, this);
  });
  $('delete-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = this, pwd = $('d-pass').value;
    if (!pwd) { Viggo.showFieldErrors(f, { fields: { 'd-pass': 'Введи пароль' } }); return; }
    confirmThen('Удалить аккаунт навсегда?', 'Аккаунт, диалоги и память исчезнут. Вернуть их будет нельзя.', 'Удалить аккаунт', function () {
      Viggo.post('/api/auth/delete/', { password: pwd }).then(function (r) {
        if (r.ok) { Viggo.setTokens(null); location.replace(location.pathname); }
        else Viggo.showFieldErrors(f, { fields: { 'd-pass': r.data.error || 'Не удалось удалить' } });
      });
    }, f.querySelector('.btn-danger'));
  });

  $('app-version').textContent = 'Версия ' + window.VIGGO_CONFIG.version;

  /* ---------- Старт ---------- */
  setMode('login');
  if (Viggo.hasSession()) {
    setUser(cachedUser());
    // Профиль обновляем в фоне; если сессия закончилась, onSessionEnd вернёт на вход
    Viggo.get('/api/auth/me/').then(function (r) { if (r.ok) setUser(r.data.user); });
  }
  route();
})();
