/* Приложение Viggo: экраны входа, чата и настроек.
   Переходы между экранами — через #адрес, поэтому кнопка «Назад» на Android работает как ожидается. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var UI = window.ViggoUI;
  var USER_KEY = 'viggo:user';
  var me = null;
  var chatStarted = false;
  // Полностью закрыл и открыл снова — новый чат, прошлый остаётся в списке диалогов. Если же приложение было свёрнуто
  // и его выгрузил сам телефон, ученик ничего не закрывал: возвращаем его в тот же чат.
  // Дальше этот ключ ставят только явные переходы: задача дня и диалог с экрана «Прогресс».
  var unloaded = false;
  try { unloaded = !!(window.ViggoAndroid && ViggoAndroid.wasUnloaded && ViggoAndroid.wasUnloaded()); } catch (e) { /* старое приложение */ }
  if (!unloaded) { try { localStorage.removeItem('viggo:conv'); } catch (e) { /* без хранилища */ } }

  function cachedUser() { try { return JSON.parse(localStorage.getItem(USER_KEY)) || null; } catch (e) { return null; } }
  function setUser(u) {
    me = u;
    try { if (u) localStorage.setItem(USER_KEY, JSON.stringify(u)); else localStorage.removeItem(USER_KEY); } catch (e) { /* без хранилища */ }
    if (!u) return;
    if (window.ViggoLimits) setTimeout(window.ViggoLimits.load, 800);
    dispatchEvent(new CustomEvent('viggo:user', { detail: u }));
    $('me-name').textContent = u.name || '';
    $('me-email').textContent = u.email || '';
    $('me-initial').textContent = (u.name || 'V').charAt(0).toUpperCase();
    $('acc-email').textContent = 'Ты вошёл как ' + u.email;
    $('ph-name').textContent = u.name || ''; $('ph-email').textContent = u.email || '';
    $('ph-initial').textContent = (u.name || 'V').charAt(0).toUpperCase();
    var nopass = u.has_password === false;
    $('p-current-field').hidden = nopass; $('pw-google').hidden = !nopass;
    $('pw-title').textContent = nopass ? 'Задать пароль' : 'Сменить пароль';
    $('pw-submit').textContent = nopass ? 'Задать пароль' : 'Сменить пароль';
    $('d-pass-label').textContent = nopass ? 'Твоя почта для подтверждения' : 'Пароль для подтверждения';
    $('d-pass').type = nopass ? 'email' : 'password';
    $('owner-group').hidden = !u.is_owner;
  }

  function show(name) {
    ['auth', 'chat', 'settings', 'progress', 'help'].forEach(function (s) { $('screen-' + s).hidden = s !== name; });
    $('boot').hidden = true;
    document.body.classList.toggle('chat-page', name !== 'auth');
  }

  /* ---------- Маршруты ---------- */
  var lastHash = '';
  function route() {
    if (!Viggo.hasSession()) { show('auth'); return; }
    var h = location.hash.replace(/^#\/?/, '');
    var prev = lastHash; lastHash = h;
    // Раздел открыт из списка настроек — «Назад» ведёт в список; открыт из меню чата (например, «Помощь») — сразу в чат
    if (h.indexOf('settings/') === 0 && prev.indexOf('settings/') !== 0) sectionFromMenu = prev === 'settings';
    if (h.indexOf('settings') === 0) {
      show('settings');
      openSection(h.split('/')[1] || '');
      fillSettings();
      return;
    }
    if (h === 'progress') { show('progress'); window.ViggoProgress.load(); return; }
    if (h === 'daily') { openDaily(); return; }
    if (h === 'help' || h === 'settings/about') { show('help'); document.querySelector('#screen-help .settings-body').scrollTop = 0; return; }
    show('chat');
    if (!chatStarted) { chatStarted = true; window.ViggoChat.start(me); }
  }

  // Задача дня (нажали уведомление телефона): создаём или берём сегодняшнюю и открываем в чате
  function openDaily() {
    history.replaceState(null, '', location.pathname); lastHash = '';
    show('chat');
    var tz = ''; try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { /* старый WebView */ }
    Viggo.post('/api/daily/', { tz: tz }).then(function (r) {
      var conv = r.ok ? r.data.conversation : null;
      // 409 — новый ученик: первый запуск покажется в чате сам
      if (!conv && r.status !== 409) Viggo.toast(r.data.error || 'Не получилось открыть задачу дня', 'error');
      if (chatStarted && conv) { window.ViggoChat.openNew(conv); return; }
      if (conv) { try { localStorage.setItem('viggo:conv', String(conv.id)); } catch (e) { /* без хранилища */ } }
      if (!chatStarted) { chatStarted = true; window.ViggoChat.start(me); }
    });
  }

  window.ViggoApp = {
    // Вышли кнопкой «Назад»: Android прячет приложение, не закрывая его, поэтому сообщает об этом сам (MainActivity)
    left: function () {
      try { localStorage.removeItem('viggo:conv'); } catch (e) { /* без хранилища */ }
      if (chatStarted && window.ViggoChat.left) window.ViggoChat.left();
    },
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
    $('auth-sub').textContent = reg ? 'Viggo будет объяснять под твой уровень.' : 'Продолжи учёбу с того места, где остановился.';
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
    var levels = [['0%', 'var(--danger)', 'Минимум 8 символов, не только цифры'],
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

  /* ---------- Вход через Google (в обычном браузере, приложение ждёт результат) ---------- */
  var google = null;  // { state, verifier, url, timer, until }
  // Без target="_blank": приложение для Windows новые окна не открывает, и ссылка терялась.
  // Обычный переход на чужой адрес и Windows, и Android перехватывают и открывают в браузере.
  function openOutside(url) {
    var a = document.createElement('a'); a.href = url; a.rel = 'noopener';
    document.body.appendChild(a); a.click(); a.remove();
  }
  function hex(buf) { return Array.prototype.map.call(new Uint8Array(buf), function (b) { return ('0' + b.toString(16)).slice(-2); }).join(''); }
  function googleWaiting(on) {
    $('google-wait').hidden = !on; form.hidden = on;
    document.querySelector('.auth-switch').hidden = on;
  }
  function googleSave() { try { if (google) localStorage.setItem('viggo:google', JSON.stringify({ state: google.state, verifier: google.verifier, url: google.url, until: google.until })); else localStorage.removeItem('viggo:google'); } catch (e) {} }
  function googleStop() { if (google && google.timer) clearTimeout(google.timer); google = null; googleSave(); googleWaiting(false); }
  function googleDone(r) {
    setUser(r.data.user); location.hash = ''; route();
    if (r.data.created) UI.toast('Аккаунт создан. Добро пожаловать в Viggo!', 'success');
  }
  function googlePoll() {
    if (!google) return;
    if (Date.now() > google.until) { googleStop(); Viggo.toast('Время входа вышло. Нажми «Продолжить с Google» ещё раз.', 'error'); return; }
    var g = google;
    Viggo.googlePoll(g.state, g.verifier).then(function (r) {
      if (google !== g) return;
      if (r.status === 202) { g.timer = setTimeout(googlePoll, 2000); return; }
      googleStop();
      if (r.ok && r.data.user) { googleDone(r); return; }
      googleError(r.data.error || 'Не получилось войти через Google');
    }, function () { if (google === g) g.timer = setTimeout(googlePoll, 3000); });
  }
  function googleError(text) { var err = $('form-error'); err.textContent = text; err.hidden = false; }
  function googleBrowser() {
    google.native = false;
    googleSave(); googleWaiting(true);
    openOutside(google.url);
    google.timer = setTimeout(googlePoll, 2500);
  }
  // Android: окно выбора аккаунта показывает сам телефон. Если оно недоступно — вход через браузер.
  var googleClient = '';
  function googleNative() {
    var bridge = window.ViggoAndroid;
    if (!googleClient || !bridge || typeof bridge.googleSignIn !== 'function') return false;
    google.native = true;  // ответ придёт от телефона, сервер не опрашиваем
    UI.busy($('google-btn'), true);
    bridge.googleSignIn(googleClient, google.state);
    return true;
  }
  window.ViggoGoogle = {
    token: function (state, idToken) {
      if (!google || google.state !== state) return;
      var g = google;
      Viggo.googleToken(g.state, g.verifier, idToken).then(function (r) {
        UI.busy($('google-btn'), false);
        if (google !== g) return;
        googleStop();
        if (r.ok && r.data.user) { googleDone(r); return; }
        googleError(r.data.error || 'Не получилось войти через Google');
      }, function () { UI.busy($('google-btn'), false); googleStop(); UI.toast('Нет связи с сервером', 'error'); });
    },
    fail: function (state, cancelled) {
      UI.busy($('google-btn'), false);
      if (!google || google.state !== state) return;
      if (cancelled) googleStop(); else googleBrowser();
    }
  };
  $('google-btn').addEventListener('click', function () {
    var btn = this, bytes = new Uint8Array(32);
    crypto.getRandomValues(bytes);
    var verifier = hex(bytes);
    UI.busy(btn, true);
    crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier)).then(function (h) {
      return Viggo.googleStart(hex(h));
    }).then(function (r) {
      UI.busy(btn, false);
      if (!r.ok) { googleError(r.data.error || 'Вход через Google сейчас недоступен'); return; }
      google = { state: r.data.state, verifier: verifier, url: r.data.url, until: Date.now() + 9 * 60 * 1000 };
      if (!googleNative()) googleBrowser();
    }, function () { UI.busy(btn, false); Viggo.toast('Нет связи с сервером', 'error'); });
  });
  // Если Android перезапустил приложение, пока шёл вход в браузере, — продолжаем ждать
  (function () {
    var g = null; try { g = JSON.parse(localStorage.getItem('viggo:google') || 'null'); } catch (e) {}
    if (g && g.until > Date.now() && !Viggo.hasSession()) { google = g; googleWaiting(true); google.timer = setTimeout(googlePoll, 500); }
    else { try { localStorage.removeItem('viggo:google'); } catch (e) {} }
  })();
  $('google-reopen').addEventListener('click', function () { if (google) openOutside(google.url); });
  $('google-cancel').addEventListener('click', googleStop);
  // Вернулись в приложение из браузера — проверяем сразу, не дожидаясь таймера
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && google && !google.native) { clearTimeout(google.timer); googlePoll(); }
  });

  /* ---------- Новая версия приложения ---------- */
  function buildOf(v) { var m = /(\d+)$/.exec(String(v || '')); return m ? parseInt(m[1], 10) : 0; }
  function serverInfo() {
    return Viggo.publicGet('/api/app/version/').then(function (r) {
      if (r.ok) {
        googleClient = r.data.google_android || '';
        $('google-btn').hidden = !r.data.google; $('google-or').hidden = !r.data.google;
      }
      return r;
    });
  }
  // О новой версии сообщает сам телефон или Windows (системное уведомление); здесь только узнаём, включён ли вход через Google
  setTimeout(serverInfo, 300);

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
  var SECTIONS = { profile: 'Обучение', chat: 'Чат и голос', look: 'Внешний вид', security: 'Аккаунт и безопасность', data: 'Память и данные', app: 'О приложении', limits: 'Лимиты', train: 'Данные для обучения', stats: 'Статистика' };
  var currentSection = '', sectionFromMenu = true;
  function openSection(name) {
    currentSection = SECTIONS[name] ? name : '';
    $('settings-menu').hidden = !!currentSection;
    document.querySelector('.profile-head').hidden = !!currentSection;
    $('mini-stats').hidden = !!currentSection || !$('mini-stats').dataset.ready;
    if (!currentSection) { loadMiniStats(); fillMenu(); }
    if (currentSection === 'data') loadMemoryCount();
    $('password-fold').open = false; $('delete-fold').open = false;
    if (currentSection === 'app') checkUpdate();
    if (currentSection === 'train') loadTraining();
    if (currentSection === 'stats') loadStats();
    if (currentSection === 'limits') window.ViggoLimits.load();
    Object.keys(SECTIONS).forEach(function (k) { $('sec-' + k).hidden = k !== currentSection; });
    $('settings-title').textContent = currentSection ? SECTIONS[currentSection] : 'Настройки';
    document.querySelector('#screen-settings .settings-body').scrollTop = 0;
  }
  $('settings-back').addEventListener('click', function () {
    // Из раздела — в список разделов, из списка — в чат
    if (currentSection && sectionFromMenu) location.replace('#settings');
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
      segSet(g, b.getAttribute('data-value')); stylePreview(); saveSoon(0);
    });
  });

  // Пример ответа: сразу видно, чем отличаются стили
  var STYLE_SAMPLES = {
    steps: [['Шаг 1.', 'WHERE проверяет каждую строку таблицы.'], ['Шаг 2.', 'Оставляет только те, где условие верно.'], ['Проверь себя:', 'как выбрать учеников старше 15 лет?']],
    short: [['', 'WHERE оставляет только строки, которые подходят под условие.']],
    detailed: [['', 'WHERE — это фильтр: он проверяет строки по одной и оставляет подходящие.'], ['Пример:', 'WHERE age > 15 покажет только учеников старше 15 лет.'], ['Важно:', 'WHERE работает до группировки, а группы отбирает HAVING.']]
  };
  function stylePreview() {
    var box = $('style-preview'), rows = STYLE_SAMPLES[segValue('answer_style')] || STYLE_SAMPLES.steps;
    box.textContent = '';
    rows.forEach(function (r) {
      var p = document.createElement('div');
      if (r[0]) { var b = document.createElement('b'); b.textContent = r[0] + ' '; p.appendChild(b); }
      p.appendChild(document.createTextNode(r[1])); box.appendChild(p);
    });
  }

  // Подписи в списке разделов показывают, что выбрано сейчас
  var NAMES = {
    level: { beginner: 'Начинающий', intermediate: 'Средний', advanced: 'Продвинутый' },
    style: { steps: 'по шагам', short: 'кратко', detailed: 'подробно' },
    voice: { auto: 'авто', ru: 'русский', en: 'English', tg: 'тоҷикӣ' },
    theme: { dark: 'Тёмная', light: 'Светлая', system: 'Системная' },
    size: { s: 'мелкий', m: 'обычный', l: 'крупный' }
  };
  function fillMenu() {
    var P = window.ViggoPrefs;
    if (me && NAMES.level[me.level]) $('menu-profile').textContent = [NAMES.level[me.level], NAMES.style[me.answer_style]].filter(Boolean).join(' · ');
    $('menu-chat').textContent = 'Язык голосовых: ' + (NAMES.voice[P.get('voiceLang')] || NAMES.voice.auto);
    $('menu-look').textContent = (NAMES.theme[P.theme()] || NAMES.theme.dark) + ' тема · ' + (NAMES.size[P.get('textSize')] || NAMES.size.m) + ' текст';
  }
  function plural(n, one, few, many) {
    var a = Math.abs(n) % 100, b = a % 10;
    if (a > 10 && a < 20) return many;
    return b === 1 ? one : (b >= 2 && b <= 4 ? few : many);
  }

  // Память: сколько фактов сохранено, список открывается тут же
  function memoryCount(n) { $('mem-sum').textContent = n ? n + ' ' + plural(n, 'факт', 'факта', 'фактов') + ' о тебе' : 'Пока ничего'; }
  function loadMemoryCount() {
    Viggo.get('/api/memory/').then(function (r) { if (r.ok) memoryCount((r.data.facts || []).length); });
  }
  addEventListener('viggo:facts', function (e) { memoryCount(e.detail); });
  $('show-memory').addEventListener('click', function () {
    // Список фактов рисует чат; если приложение открылось сразу в настройках, запускаем его
    if (!chatStarted) { chatStarted = true; window.ViggoChat.start(me); }
    UI.openModal('memory-dlg', this);
  });

  function fillForm(u) {
    lastSaved = JSON.stringify({ name: u.name || '', goals: u.goals || '', auto_memory: !!u.auto_memory,
      level: u.level, answer_style: u.answer_style, language: u.language });
    $('s-name').value = u.name || '';
    $('s-goals').value = u.goals || '';
    $('s-auto').checked = !!u.auto_memory;
    document.querySelectorAll('[data-field]').forEach(function (g) { segSet(g, u[g.getAttribute('data-field')]); });
    stylePreview();
    fillMenu();
  }
  function fillSettings() {
    if (me) fillForm(me);
    var seen = edits;
    Viggo.get('/api/auth/me/').then(function (r) {
      if (!r.ok) return;
      if (seen !== edits) return;  // пока профиль грузился, ученик уже что-то поменял — старые данные не нужны
      setUser(r.data.user);
      // Не затираем то, что человек уже начал менять
      var busy = saveTimer || document.activeElement === $('s-name') || document.activeElement === $('s-goals');
      if (!busy) fillForm(r.data.user);
    });
  }

  // Автосохранение: выбор — сразу, текст — после паузы в наборе
  var saveTimer = null, lastSaved = '', edits = 0;
  function profileBody() {
    return { name: $('s-name').value.trim(), goals: $('s-goals').value.trim(), auto_memory: $('s-auto').checked,
      level: segValue('level'), answer_style: segValue('answer_style'), language: segValue('language') };
  }
  function saveSoon(delay) { edits++; clearTimeout(saveTimer); saveTimer = setTimeout(saveProfile, delay); }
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
    var t = window.ViggoPrefs.theme();
    document.querySelectorAll('[data-theme-set]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-theme-set') === t)); });
  }
  document.querySelectorAll('[data-theme-set]').forEach(function (b) {
    b.addEventListener('click', function () { window.ViggoPrefs.setTheme(b.getAttribute('data-theme-set')); markTheme(); });
  });
  markTheme();

  // Настройки устройства: переключатели и группы выбора
  var Prefs = window.ViggoPrefs;
  // Enter работает только с настоящей клавиатурой — на телефоне эта настройка ни на что не влияет
  $('enter-card').hidden = !(window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches);
  document.querySelectorAll('[data-pref]').forEach(function (cb) {
    var k = cb.getAttribute('data-pref');
    cb.checked = !!Prefs.get(k);
    cb.addEventListener('change', function () { Prefs.set(k, cb.checked); });
  });
  document.querySelectorAll('[data-pref-group]').forEach(function (g) {
    var k = g.getAttribute('data-pref-group');
    function mark() { g.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-value') === Prefs.get(k))); }); }
    g.addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) { Prefs.set(k, b.getAttribute('data-value')); mark(); } });
    mark();
  });

  // Статистика: только числа, видит только владелец Viggo
  function loadStats() {
    $('st-note').textContent = 'Считаю…';
    Viggo.get('/api/owner/stats/').then(function (r) {
      if (!r.ok) { $('st-note').textContent = r.data.error || 'Не получилось загрузить'; return; }
      ['users', 'new_week', 'new_day', 'asked', 'active_week', 'active_day', 'questions', 'questions_week'].forEach(function (k) {
        $('st-' + k.replace('_', '-')).textContent = r.data[k];
      });
      $('st-note').textContent = 'Твой аккаунт тоже считается. Вопросы из удалённых чатов не учитываются.';
    });
  }

  // Данные для обучения своей модели: видит только владелец Viggo
  function loadTraining() {
    $('tr-note').textContent = 'Считаю…';
    Viggo.get('/api/training/stats/').then(function (r) {
      if (!r.ok) { $('tr-note').textContent = r.data.error || 'Не получилось загрузить'; return; }
      var d = r.data;
      $('tr-good').textContent = d.good; $('tr-bad').textContent = d.bad; $('tr-answers').textContent = d.answers;
      $('tr-bar').style.width = Math.min(100, Math.round(d.good / d.goal * 100)) + '%';
      $('tr-note').textContent = d.ready
        ? 'Примеров хватает для первого обучения. Скачай файл и запускай ноутбук в Colab.'
        : 'До первого обучения нужно около ' + d.goal + ' хороших ответов. Осталось ' + (d.goal - d.good) + '.';
    });
  }
  function exportTraining(btn, bad) {
    UI.busy(btn, true);
    Viggo.post('/api/training/link/', {}).then(function (r) {
      UI.busy(btn, false);
      if (!r.ok) { UI.toast(r.data.error || 'Не получилось создать ссылку', 'error'); return; }
      openOutside(r.data.url + (bad ? '&bad=1' : ''));
    });
  }
  $('tr-export').addEventListener('click', function () { exportTraining(this, false); });
  $('tr-export-all').addEventListener('click', function () { exportTraining(this, true); });

  // Короткая статистика в шапке настроек
  function loadMiniStats() {
    Viggo.get('/api/progress/').then(function (r) {
      if (!r.ok) return;
      $('ms-streak').textContent = r.data.streak.current;
      $('ms-questions').textContent = r.data.totals.questions;
      var topics = (r.data.topics || []).length;
      $('ms-topics').textContent = topics;
      $('ms-streak-t').textContent = plural(r.data.streak.current, 'день', 'дня', 'дней') + ' подряд';
      $('ms-questions-t').textContent = plural(r.data.totals.questions, 'вопрос', 'вопроса', 'вопросов');
      $('ms-topics-t').textContent = plural(topics, 'тема', 'темы', 'тем');
      $('mini-stats').dataset.ready = '1';
      $('mini-stats').hidden = !!currentSection;
    });
  }

  // Обновления: сравниваем номер сборки приложения с последним выпуском
  function buildNum(v) { var m = /(\d+)$/.exec(v || ''); return m ? parseInt(m[1], 10) : null; }
  function checkUpdate() {
    var txt = $('update-text'), link = $('update-link');
    txt.textContent = 'Проверяю обновления…'; link.hidden = true;
    Viggo.get('/api/app/version/').then(function (r) {
      var mine = buildNum(window.VIGGO_CONFIG.version);
      if (!r.ok || !r.data.build) { txt.textContent = 'Не получилось проверить обновления. Попробуй позже.'; return; }
      if (mine && r.data.build > mine) {
        var isWin = /tauri/.test(location.hostname) || location.protocol === 'tauri:';
        link.href = (isWin ? r.data.windows : r.data.android) || r.data.page;
        link.hidden = false;
        txt.textContent = 'Доступна новая версия. Установи её поверх этой — вход и данные сохранятся.';
        $('app-row-sub').textContent = 'Доступно обновление';
      } else {
        txt.textContent = 'У тебя последняя версия.';
      }
    });
  }
  $('update-check').addEventListener('click', checkUpdate);
  $('share-app').addEventListener('click', function () {
    var url = window.VIGGO_CONFIG.api + '/download/';
    var done = function () { Viggo.toast('Ссылка скопирована: ' + url, 'success'); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, function () { Viggo.toast(url, 'info'); });
    else Viggo.toast(url, 'info');
  });
  $('logout-all').addEventListener('click', function () {
    var btn = this; UI.busy(btn, true);
    Viggo.post('/api/auth/logout-others/', {}).then(function (r) {
      UI.busy(btn, false);
      if (r.ok && r.data.access) { Viggo.setTokens(r.data.access, r.data.refresh); Viggo.toast('Готово: на других устройствах вход закрыт', 'success'); }
      else Viggo.toast(r.data.error || 'Не получилось. Попробуй ещё раз.', 'error');
    });
  });
  // Проверка обновлений при запуске — тихо, только подпись в настройках
  setTimeout(function () {
    if (!Viggo.hasSession()) return;
    Viggo.get('/api/app/version/').then(function (r) {
      var mine = buildNum(window.VIGGO_CONFIG.version);
      if (r.ok && r.data.build && mine && r.data.build > mine) $('app-row-sub').textContent = 'Доступно обновление';
    });
  }, 4000);

  // Приложение, а не сайт: без меню браузера, перезагрузки и масштабирования
  document.addEventListener('contextmenu', function (e) {
    if (!e.target.closest('input, textarea, .md, .bubble')) e.preventDefault();
  });
  document.addEventListener('keydown', function (e) {
    var k = (e.key || '').toLowerCase();
    if (k === 'f5' || ((e.ctrlKey || e.metaKey) && (k === 'r' || k === 'p' || k === 'u' || k === '+' || k === '=' || k === '-' || k === '0'))) e.preventDefault();
  });
  document.addEventListener('wheel', function (e) { if (e.ctrlKey) e.preventDefault(); }, { passive: false });

  $('password-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = this;
    Viggo.post('/api/auth/password/', { current_password: $('p-current').value, new_password: $('p-new').value }).then(function (r) {
      if (r.ok) {
        if (r.data.access) Viggo.setTokens(r.data.access, r.data.refresh);
        f.reset(); Viggo.showFieldErrors(f, {});
        Viggo.toast('Пароль сохранён. Другие устройства вышли из аккаунта.', 'success');
        Viggo.get('/api/auth/me/').then(function (m) { if (m.ok && m.data.user) setUser(m.data.user); });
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
    confirmThen('Очистить память?', 'Viggo забудет всё, что знает о тебе, и не будет вспоминать прошлые чаты. Сами диалоги останутся в списке.', 'Очистить', function () {
      Viggo.del('/api/memory/').then(function (r) { if (r.ok) { memoryCount(0); if (window.ViggoChat.loadFacts) window.ViggoChat.loadFacts(); } Viggo.toast(r.ok ? 'Память очищена' : (r.data.error || 'Не удалось очистить'), r.ok ? 'success' : 'error'); });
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
    if (!pwd) { Viggo.showFieldErrors(f, { fields: { 'd-pass': $('d-pass').type === 'email' ? 'Введи свою почту' : 'Введи пароль' } }); return; }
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
