/* Чат Viggo внутри приложения.
   Диалоги, отправка без дублей (client_id), повтор при ошибке, перегенерация,
   Markdown-ответы, память и контекст обучения. Весь текст вставляется через textContent. */
(function () {
  'use strict';

  // В приложении (window.VIGGO_APP) чат запускается после входа: ViggoChat.start(user).
  // На сайте — сразу.
  window.ViggoChat = { start: start };
  if (!window.VIGGO_APP) document.addEventListener('DOMContentLoaded', function () { start(null); });

  function start(me) {
  var $ = function (id) { return document.getElementById(id); };
  var root = $('chat');
  var LOGO = root.dataset.logo;
  var APP = !!window.VIGGO_APP;
  var userName = (me && me.name) || root.dataset.userName || '';
  // Где открыт диалог: на сайте — в адресе, в приложении — в памяти устройства
  function setUrl(id) {
    if (APP) { try { id ? localStorage.setItem('viggo:conv', String(id)) : localStorage.removeItem('viggo:conv'); } catch (e) { /* без хранилища */ } return; }
    history.replaceState(null, '', id ? '/app/?c=' + id : '/app/');
  }
  function savedConv() {
    if (!APP) return parseInt(new URLSearchParams(location.search).get('c'), 10) || null;
    try { return parseInt(localStorage.getItem('viggo:conv'), 10) || null; } catch (e) { return null; }
  }
  var UI = window.ViggoUI || {};
  var toast = function (t, k) { (UI.toast || Viggo.toast)(t, k === 'error' ? 'error' : (k || 'info')); };

  var LEVELS = { beginner: 'Начинающий', intermediate: 'Средний', advanced: 'Продвинутый' };
  var STYLES = { steps: 'По шагам', short: 'Кратко', detailed: 'Подробно с примерами' };

  var convs = [];
  var activeId = null;
  var sending = false;
  var pending = [];  // вложения, которые ещё не отправлены
  var facts = [];

  var thread = $('thread'), scroll = $('scroll'), input = $('input'), sendBtn = $('send');

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function svg(path) {
    var s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('fill', 'none'); s.setAttribute('stroke', 'currentColor');
    s.setAttribute('stroke-width', '2'); s.setAttribute('stroke-linecap', 'round'); s.setAttribute('stroke-linejoin', 'round');
    s.setAttribute('aria-hidden', 'true');
    var p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', path); s.appendChild(p);
    return s;
  }
  function iconBtn(label, path) {
    var b = el('button', 'icon-btn'); b.type = 'button'; b.setAttribute('aria-label', label); b.setAttribute('data-tooltip', label);
    b.appendChild(svg(path)); return b;
  }
  var ICON = {
    copy: 'M9 9h10v10H9zM5 15V5h10',
    check: 'M5 12l5 5 9-10',
    redo: 'M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7',
    trash: 'M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3',
    up: 'M7 11v9H4v-9zM7 11l4-8c1.7 0 3 1.3 3 3v3h5.2a2 2 0 0 1 2 2.3l-1.2 7a2 2 0 0 1-2 1.7H7',
    down: 'M17 13V4h3v9zM17 13l-4 8c-1.7 0-3-1.3-3-3v-3H4.8a2 2 0 0 1-2-2.3l1.2-7A2 2 0 0 1 6 4h11'
  };
  function uid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 12);
  }
  function nearBottom() { return scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 140; }
  function toBottom(force) { if (force || nearBottom()) scroll.scrollTop = scroll.scrollHeight; }

  /* Вопрос встаёт у верхнего края, ответ растёт под ним, а экран стоит на месте: ученик читает с начала.
     Ленте задаём высоту с запасом, чтобы вопрос мог подняться наверх ещё до того, как появится ответ. */
  var anchor = null;
  function anchorTop() {
    var threadTop = thread.getBoundingClientRect().top - scroll.getBoundingClientRect().top + scroll.scrollTop;
    var top = threadTop + (anchor.offsetParent === thread ? anchor.offsetTop : anchor.offsetTop - thread.offsetTop);
    var view = scroll.clientHeight;
    // Длинный вопрос или фото: оставляем видимым его конец, чтобы для ответа было место
    var y = anchor === thread.firstElementChild ? 0 : top - 16;
    y = Math.max(0, y, top + anchor.offsetHeight - view * 0.45);
    thread.style.setProperty('min-height', Math.max(0, y + view - threadTop - parseFloat(getComputedStyle(scroll).paddingBottom || 0)) + 'px');
    return y;
  }
  function anchorTo(node) { anchor = node; scroll.scrollTop = anchorTop(); }
  function dropAnchor() { anchor = null; thread.style.removeProperty('min-height'); }
  function lastUser() { var all = thread.querySelectorAll('.msg.user'); return all[all.length - 1] || null; }
  function reveal(node) { node.scrollIntoView({ block: 'nearest' }); }

  /* ---------- Список диалогов ---------- */
  function groupOf(iso) {
    var d = new Date(iso), now = new Date();
    var start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    var t = d.getTime();
    if (t >= start) return 'Сегодня';
    if (t >= start - 864e5) return 'Вчера';
    if (t >= start - 6 * 864e5) return 'За неделю';
    return 'Раньше';
  }

  function renderConvs() {
    var list = $('conv-list'); list.textContent = '';
    var q = $('search').value.trim().toLowerCase();
    var shown = convs.filter(function (c) { return !q || (c.title || '').toLowerCase().indexOf(q) !== -1; });
    if (!shown.length) {
      list.appendChild(el('li', 'conv-empty', q ? 'Ничего не нашлось' : 'Здесь появятся твои диалоги'));
      return;
    }
    var last = null;
    shown.forEach(function (c) {
      var g = groupOf(c.updated_at);
      if (g !== last) { list.appendChild(el('li', 'conv-group', g)); last = g; }
      var li = el('li', 'conv' + (c.id === activeId ? ' is-active' : ''));
      var open = el('button', 'open', c.title || 'Новый диалог'); open.type = 'button';
      if (c.id === activeId) open.setAttribute('aria-current', 'true');
      open.addEventListener('click', function () { openConv(c.id); closeSide(); });
      var del = iconBtn('Удалить диалог', ICON.trash); del.classList.add('del');
      del.addEventListener('click', function () { askDelete(c, del); });
      li.appendChild(open); li.appendChild(del); list.appendChild(li);
    });
  }

  function loadConvs() {
    return Viggo.get('/api/conversations/').then(function (r) {
      if (!r.ok) {
        $('conv-list').textContent = '';
        $('conv-list').appendChild(el('li', 'conv-empty', r.data.error || 'Не удалось загрузить диалоги'));
        return;
      }
      convs = r.data.conversations || [];
      renderConvs();
    });
  }

  function upsertConv(c) {
    convs = convs.filter(function (x) { return x.id !== c.id; });
    convs.unshift(c);
    renderConvs();
  }

  /* ---------- Сообщения ---------- */
  function setTitle(t) {
    $('chat-title').textContent = t || 'Новый диалог';
    document.title = (t ? t + ' — ' : '') + 'Viggo';
    $('rename').hidden = !activeId;
  }

  function welcome() {
    dropAnchor();
    thread.textContent = '';
    var w = el('div', 'welcome');
    var img = el('img'); img.src = LOGO; img.alt = ''; w.appendChild(img);
    var name = userName.split(' ')[0];
    w.appendChild(el('h1', null, name ? 'Привет, ' + name + '!' : 'Привет!'));
    w.appendChild(el('p', null, 'Спроси о любой теме — объясню по шагам, с примерами и кодом.'));
    thread.appendChild(w);
  }

  function fileSize(n) { return n < 1024 ? n + ' Б' : n < 1048576 ? Math.round(n / 1024) + ' КБ' : (n / 1048576).toFixed(1).replace('.', ',') + ' МБ'; }
  function extOf(name) { var m = /\.([a-z0-9]{1,5})$/i.exec(name || ''); return m ? m[1] : 'файл'; }

  function photoButton(a) {
    var b = el('button', 'msg-photo'); b.type = 'button'; b.setAttribute('aria-label', 'Открыть фото ' + a.name);
    var img = el('img'); img.alt = ''; img.loading = 'lazy'; b.appendChild(img);
    var src = a.localUrl ? Promise.resolve(a.localUrl) : (Viggo.imageUrl ? Viggo.imageUrl(a.id) : Promise.reject());
    src.then(function (url) { img.src = url; b.onclick = function () { openImage(url); }; }, function () { b.classList.add('is-broken'); });
    return b;
  }
  function openImage(url) {
    var dlg = $('image-dlg'); if (!dlg) return;
    $('image-full').src = url; UI.openModal('image-dlg');
  }

  function userNode(text, animate, atts) {
    var m = el('div', 'msg user' + (animate ? ' is-new' : ''));
    if (atts && atts.length) {
      var box = el('div', 'msg-files');
      atts.forEach(function (a) {
        if (a.kind === 'image') { box.appendChild(photoButton(a)); return; }
        var f = el('div', 'msg-file'); f.appendChild(el('b', null, a.name)); f.appendChild(el('span', null, fileSize(a.size)));
        box.appendChild(f);
      });
      m.appendChild(box);
    }
    if (text) m.appendChild(el('div', 'bubble', text));
    return m;
  }

  function aiNode(msg, animate) {
    var m = el('div', 'msg ai' + (animate ? ' is-new' : ''));
    m.dataset.id = msg.id;
    var body = el('div', 'ai-body');
    var md = el('div', 'md');
    window.ViggoMarkdown.render(md, msg.content || '');
    body.appendChild(md);

    var acts = el('div', 'msg-actions');
    var copy = iconBtn('Скопировать ответ', ICON.copy);
    copy.addEventListener('click', function () {
      window.ViggoMarkdown.copyText(msg.content || '').then(function () {
        copy.replaceChildren(svg(ICON.check));
        setTimeout(function () { copy.replaceChildren(svg(ICON.copy)); }, 1500);
      }, function () { toast('Не удалось скопировать', 'error'); });
    });
    acts.appendChild(copy);
    // Первую задачу (первый запуск) не перегенерируют и не оценивают: её написал не ИИ
    if (!msg.first_task) {
      var regen = iconBtn('Ответить заново', ICON.redo); regen.classList.add('regen');
      regen.addEventListener('click', function () { regenerate(m); });
      acts.appendChild(regen);
    }
    if (!msg.is_demo && !msg.first_task && msg.id && Viggo.post) {
      var up = iconBtn('Хороший ответ', ICON.up), down = iconBtn('Плохой ответ', ICON.down);
      up.classList.add('rate'); down.classList.add('rate');
      var paintRate = function (v) {
        up.setAttribute('aria-pressed', v === 1 ? 'true' : 'false');
        down.setAttribute('aria-pressed', v === -1 ? 'true' : 'false');
      };
      var rate = function (v) {
        var next = msg.rating === v ? 0 : v, prev = msg.rating || 0;
        msg.rating = next; paintRate(next);
        Viggo.post('/api/messages/' + msg.id + '/rate/', { value: next }).then(function (r) {
          if (!r.ok) { msg.rating = prev; paintRate(prev); toast('Не получилось сохранить оценку', 'error'); return; }
          if (next === 1) toast('Спасибо! Такие ответы помогают обучать Viggo', 'success');
          else if (next === -1) toast('Спасибо! Нажми «Ответить заново», чтобы получить другой ответ', 'info');
        });
      };
      paintRate(msg.rating || 0);
      up.addEventListener('click', function () { rate(1); });
      down.addEventListener('click', function () { rate(-1); });
      acts.appendChild(up); acts.appendChild(down);
    }
    if (msg.is_demo) acts.appendChild(el('span', 'demo-flag', 'Демо-ответ: модель сейчас недоступна'));
    body.appendChild(acts);
    m.appendChild(body);
    return m;
  }

  function markLast() {
    var ais = thread.querySelectorAll('.msg.ai');
    ais.forEach(function (n, i) { var b = n.querySelector('.regen'); if (b) b.hidden = i !== ais.length - 1; });
  }

  function typingNode() {
    var m = el('div', 'msg ai typing-row');
    var t = el('div', 'typing'); t.setAttribute('aria-label', 'Viggo печатает');
    t.appendChild(el('i')); t.appendChild(el('i')); t.appendChild(el('i'));
    m.appendChild(t);
    return m;
  }

  function errorNode(text, retry) {
    var box = el('div', 'msg-error');
    box.appendChild(el('span', null, text));
    var b = el('button', 'btn btn-secondary btn-sm', 'Повторить'); b.type = 'button';
    b.addEventListener('click', function () { box.remove(); retry(); });
    box.appendChild(b);
    return box;
  }

  function learnedNote(list) {
    if (!list || !list.length) return;
    list.forEach(function (f) { thread.appendChild(el('div', 'note', 'Запомнил: ' + (f.text || f))); });
    loadFacts();
  }

  function openConv(id) {
    if (sending) { toast('Подожди, Viggo ещё отвечает', 'info'); return; }
    if (writer) writer.skip();
    dropAnchor();
    activeId = id;
    renderConvs();
    if (!id) { setTitle(''); welcome(); input.focus(); setUrl(null); return; }
    thread.textContent = '';
    var sk = el('div', 'conv-skeleton');
    ['', ' w-85', ' w-60'].forEach(function (w) { sk.appendChild(el('span', 'skeleton skeleton-text' + w)); });
    thread.appendChild(sk);
    Viggo.get('/api/conversations/' + id + '/messages/').then(function (r) {
      if (activeId !== id) return;
      if (!r.ok) { toast(r.data.error || 'Диалог не найден', 'error'); openConv(null); return; }
      thread.textContent = '';
      setTitle(r.data.conversation.title);
      setUrl(id);
      var msgs = r.data.messages || [];
      if (!msgs.length) { welcome(); return; }
      msgs.forEach(function (m) { thread.appendChild(m.role === 'user' ? userNode(m.content, false, m.attachments) : aiNode(m)); });
      markLast();
      // Связь оборвалась раньше ответа (или приложение закрыли): даём получить его, не набирая вопрос заново
      if (msgs[msgs.length - 1].role === 'user') thread.appendChild(errorNode('Ответ не дошёл.', answerLast));
      toBottom(true);
    });
  }

  /* ---------- Отправка ---------- */
  function setSending(on) {
    sending = on;
    sendBtn.setAttribute('aria-busy', on ? 'true' : 'false');
    updateSend();
  }
  function updateSend() {
    var uploading = pending.some(function (a) { return a.state === 'uploading'; });
    var ready = pending.some(function (a) { return a.state === 'ready'; });
    var hasText = !!input.value.trim();
    sendBtn.disabled = sending || uploading || (!hasText && !ready);
    var mic = $('mic');
    if (mic) { mic.hidden = hasText || pending.length > 0; sendBtn.hidden = !mic.hidden && !sending; }
  }

  function ensureConv() {
    if (activeId) return Promise.resolve(activeId);
    return Viggo.post('/api/conversations/', {}).then(function (r) {
      if (!r.ok) throw new Error(r.data.error || 'Не удалось создать диалог');
      activeId = r.data.conversation.id;
      upsertConv(r.data.conversation);
      setTitle(r.data.conversation.title);
      return activeId;
    });
  }

  function send() {
    var text = input.value.trim();
    var ready = pending.filter(function (a) { return a.state === 'ready'; });
    if ((!text && !ready.length) || sending) return;
    if (pending.some(function (a) { return a.state === 'uploading'; })) { toast('Подожди, файл ещё загружается', 'info'); return; }
    if (!navigator.onLine) { toast('Нет интернета. Проверь подключение и попробуй снова.', 'error'); return; }
    if (thread.querySelector('.onboard') && window.ViggoOnboarding) window.ViggoOnboarding.skip(me);
    if (thread.querySelector('.welcome')) thread.textContent = '';
    if (writer) writer.skip();  // новый вопрос: прошлый ответ показываем сразу целиком
    input.value = ''; pending = []; renderPending(); autosize();
    var mine = userNode(text, true, ready);
    thread.appendChild(mine);
    anchorTo(mine);
    deliver(text, uid(), ready.map(function (a) { return a.id; }));
  }

  /* ---------- Вложения ---------- */
  var MAX_FILES = 5;

  function renderPending() {
    var row = $('attach-row'); if (!row) return;
    row.textContent = '';
    row.hidden = !pending.length;
    pending.forEach(function (a) {
      var chip = el('div', 'att' + (a.state === 'error' ? ' is-error' : ''));
      if (a.kind === 'image' && a.localUrl) { var img = el('img'); img.src = a.localUrl; img.alt = ''; chip.appendChild(img); }
      else chip.appendChild(el('span', 'att-icon', extOf(a.name)));
      var meta = el('span', 'att-meta'); meta.appendChild(el('b', null, a.name));
      var st = el('span');
      if (a.state === 'uploading') { st.appendChild(el('i', 'spinner-sm')); st.appendChild(document.createTextNode(' загрузка…')); }
      else st.textContent = a.state === 'error' ? (a.error || 'ошибка') : (a.warning || fileSize(a.size));
      meta.appendChild(st); chip.appendChild(meta);
      var x = iconBtn('Убрать ' + a.name, 'M6 6l12 12M18 6L6 18'); x.classList.add('att-x');
      x.addEventListener('click', function () {
        pending = pending.filter(function (p) { return p !== a; });
        if (a.id && a.state === 'ready') Viggo.del('/api/attachments/' + a.id + '/');
        renderPending(); updateSend();
      });
      chip.appendChild(x);
      row.appendChild(chip);
    });
    updateSend();
  }

  // Фото уменьшаем на телефоне: до 1600 px и JPEG — быстрее отправка и меньше трафика
  function shrinkImage(file) {
    return new Promise(function (resolve) {
      // Пробуем сжать любое фото: у снимков с камеры Android тип файла часто пустой
      if (!window.createImageBitmap) { resolve(file); return; }
      createImageBitmap(file).then(function (bmp) {
        var k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
        var c = document.createElement('canvas'); c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
        var ctx = c.getContext('2d');
        ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, c.width, c.height);  // прозрачный фон в JPEG становится чёрным — текста не видно
        ctx.drawImage(bmp, 0, 0, c.width, c.height);
        c.toBlob(function (b) { resolve(b && b.size < file.size ? b : file); }, 'image/jpeg', 0.85);
      }, function () { resolve(file); });
    });
  }

  function addFiles(list) {
    Array.prototype.slice.call(list).forEach(function (file) {
      if (pending.length >= MAX_FILES) { toast('Можно прикрепить до ' + MAX_FILES + ' файлов', 'info'); return; }
      var isImg = /^image\//.test(file.type) || /\.(jpe?g|png|webp|gif|heic|heif)$/i.test(file.name || '') || (!file.type && !/\.[a-z0-9]{1,5}$/i.test(file.name || ''));
      var a = { kind: isImg ? 'image' : 'file', name: file.name || (isImg ? 'photo.jpg' : 'file'), size: file.size, state: 'uploading' };
      if (isImg) a.localUrl = URL.createObjectURL(file);
      pending.push(a); renderPending();
      (isImg ? shrinkImage(file) : Promise.resolve(file)).then(function (blob) {
        var name = isImg && blob !== file ? a.name.replace(/\.[^.]+$/, '') + '.jpg' : a.name;
        if (blob.size > 4 * 1024 * 1024) return { ok: false, data: { error: 'больше 4 МБ' } };
        return Viggo.upload(blob, name);
      }).then(function (r) {
        if (pending.indexOf(a) === -1) return;  // убрали, пока грузилось
        if (r.ok && r.data.attachment) {
          a.id = r.data.attachment.id; a.state = 'ready'; a.size = r.data.attachment.size; a.warning = r.data.attachment.warning;
          if (a.warning) toast(a.warning, 'info');
        } else { a.state = 'error'; a.error = r.data.error || 'не загрузилось'; toast(a.error, 'error'); }
        renderPending();
      });
    });
  }

  if ($('attach') && Viggo.upload) {
    $('attach').addEventListener('click', function () { $('file-input').click(); });
    $('file-input').addEventListener('change', function () { addFiles(this.files); this.value = ''; });
    // Перетаскивание файлов в окно (Windows)
    var main = $('main');
    main.addEventListener('dragover', function (e) { if (e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types, 'Files') !== -1) { e.preventDefault(); main.classList.add('is-drop'); } });
    main.addEventListener('dragleave', function (e) { if (e.target === main) main.classList.remove('is-drop'); });
    main.addEventListener('drop', function (e) { main.classList.remove('is-drop'); if (e.dataTransfer && e.dataTransfer.files.length) { e.preventDefault(); addFiles(e.dataTransfer.files); } });
    // Вставка картинки из буфера (Windows)
    input.addEventListener('paste', function (e) {
      var files = e.clipboardData && e.clipboardData.files;
      if (files && files.length) { e.preventDefault(); addFiles(files); }
    });
  } else if ($('attach')) { $('attach').hidden = true; if ($('mic')) $('mic').hidden = true; }

  /* ---------- Голосовые: запись → текст в поле ввода ---------- */
  var rec = null, recChunks = [], recTimer = null, recStart = 0, recStream = null, recCancelled = false;
  var MAX_REC = 120;
  function recUI(on) {
    $('composer-row').hidden = on; $('rec-bar').hidden = !on;
    if (!on) { clearInterval(recTimer); recTimer = null; }
  }
  function stopTracks() { if (recStream) recStream.getTracks().forEach(function (t) { t.stop(); }); recStream = null; }
  function startRec() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
      toast('Запись голоса на этом устройстве недоступна', 'error'); return;
    }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      recStream = stream; recChunks = []; recCancelled = false;
      var type = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'].filter(function (t) { return MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t); })[0];
      rec = type ? new MediaRecorder(stream, { mimeType: type }) : new MediaRecorder(stream);
      rec.ondataavailable = function (e) { if (e.data && e.data.size) recChunks.push(e.data); };
      rec.onstop = function () { stopTracks(); recUI(false); if (!recCancelled) finishRec(); };
      rec.start(1000);
      recStart = Date.now(); $('rec-time').textContent = '0:00'; $('rec-label').textContent = 'Говори — Viggo превратит запись в текст';
      recUI(true);
      recTimer = setInterval(function () {
        var sec = Math.floor((Date.now() - recStart) / 1000);
        $('rec-time').textContent = Math.floor(sec / 60) + ':' + ('0' + sec % 60).slice(-2);
        if (sec >= MAX_REC) rec.stop();
      }, 250);
    }, function () {
      toast('Нет доступа к микрофону. Разреши его в настройках телефона для Viggo.', 'error');
    });
  }
  function finishRec() {
    var type = (rec && rec.mimeType) || 'audio/webm';
    var blob = new Blob(recChunks, { type: type });
    if (Date.now() - recStart < 700 || blob.size < 1500) { toast('Слишком короткая запись', 'info'); return; }
    var ext = /mp4/.test(type) ? 'm4a' : /ogg/.test(type) ? 'ogg' : 'webm';
    var mic = $('mic'); UI.busy(mic, true); input.placeholder = 'Распознаю голосовое…'; input.disabled = true;
    var lang = pref('voiceLang', 'auto');
    Viggo.upload(blob, 'voice.' + ext, lang !== 'auto' ? { language: lang } : null).then(function (r) {
      UI.busy(mic, false); input.disabled = false; input.placeholder = 'Спроси о любой теме…';
      if (r.ok && r.data.transcript) {
        input.value = (input.value.trim() ? input.value.trim() + ' ' : '') + r.data.transcript;
        autosize();
        if (pref('voiceAutoSend', false)) { send(); return; }
        input.focus();
        toast('Проверь текст и отправь', 'info');
      } else toast(r.data.error || 'Не получилось распознать голосовое', 'error');
    });
  }
  if ($('mic') && Viggo.upload) {
    $('mic').addEventListener('click', startRec);
    $('rec-stop').addEventListener('click', function () { if (rec && rec.state !== 'inactive') rec.stop(); });
    $('rec-cancel').addEventListener('click', function () { recCancelled = true; if (rec && rec.state !== 'inactive') rec.stop(); else { stopTracks(); recUI(false); } });
  }

  /* ---------- Ответ выходит по словам ----------
     Начало (3–4 строки) показываем в темпе чтения, остальное — сразу целиком, чтобы не заставлять ждать. */
  var TYPED_LINES = 4;
  var WORDS_PER_SEC = window.innerWidth < 700 ? 11 : 20;  // на компьютере строка длиннее
  var writer = null;  // ответ, который печатается сейчас
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)');

  // До какого места показать текст, чтобы добавилось одно слово. Формулу, жирный текст, код в строке
  // и строку таблицы открываем целиком, иначе ученик увидит сырые ** и $$. Вернёт from, если конец ещё не пришёл.
  function nextWord(text, from, full) {
    var m = /^\s*\S+/.exec(text.slice(from));
    if (!m) return full ? text.length : from;
    var to = from + m[0].length;
    if (to === text.length && !full) return from;  // слово ещё не пришло целиком
    var start = text.lastIndexOf('\n', to - 1) + 1, end = text.indexOf('\n', to), closed = end !== -1 || full;
    if (end === -1) end = text.length;
    var head = text.slice(start, to), word = head.trim();
    function until(mark, at, far) {
      var i = text.indexOf(mark, at);
      if (i === -1 || i > far) return -1;
      i += mark.length;
      while (i < text.length && !/\s/.test(text.charAt(i))) i++;  // знак препинания после формулы
      return i;
    }
    if (/^(```|~~~)/.test(word)) return closed ? Math.min(text.length, end + 1) : from;
    if ((text.slice(0, start).match(/^\s*(```|~~~)/gm) || []).length % 2) return to;  // внутри кода
    if (/^\|/.test(word)) {
      if (!closed) return from;
      var sep = /^\n\s*\|?[\s:|-]*-{2,}[\s:|-]*(\n|$)/.exec(text.slice(end));  // шапка таблицы — вместе с чертой под ней
      if (!sep && !full && text.length <= end + 1) return from;
      return end + (sep ? sep[0].replace(/\n$/, '').length : 0);
    }
    var block = /^(\$\$|\\\[)/.exec(word);
    if (block) {
      var fin = until(block[1] === '$$' ? '$$' : '\\]', start + head.indexOf(block[1]) + 2, text.length);
      return fin !== -1 ? Math.max(fin, to) : full ? to : from;
    }
    if (/^(#{1,4}|[-*+•]|\d+[.)]|>)$/.test(word)) {  // значок списка или заголовка — вместе с первым словом
      if (/\S/.test(text.slice(to, end))) return nextWord(text, to, full);
      return closed ? to : from;
    }
    var marks = [['`', '`'], ['**', '**'], ['$', '$'], ['\\(', '\\)']];
    for (var k = 0; k < marks.length; k++) {
      var opened = head.split(marks[k][0]).length - 1, shut = marks[k][0] === marks[k][1] ? opened % 2 === 0 : head.split(marks[k][1]).length - 1 >= opened;
      if (shut) continue;
      var z = until(marks[k][1], to, end);
      if (z !== -1 && z - to < 160) return z;
      if (z === -1 && !closed && end - to < 160) return from;
    }
    return to;
  }

  // Граница, до которой абзацы уже готовы и больше не изменятся: их не перерисовываем
  function settled(text, from, to) {
    var cut = text.lastIndexOf('\n\n', to - 1);
    while (cut > from) {
      var part = text.slice(from, cut);
      if ((part.match(/^\s*(```|~~~)/gm) || []).length % 2 === 0 && part.split('$$').length % 2 && part.split('\\[').length === part.split('\\]').length) return cut + 2;
      cut = text.lastIndexOf('\n\n', cut - 1);
    }
    return from;
  }

  function liveNode() {
    var m = el('div', 'msg ai is-new is-typing');
    var body = el('div', 'ai-body'), md = el('div', 'md'), tail = document.createDocumentFragment();
    body.appendChild(md); m.appendChild(body);
    var text = '', shown = 0, fixed = 0, kept = 0, full = false, onEnd = null, timer = null, budget = 1, at = 0, all = false;

    function paint() {
      var next = settled(text, fixed, shown), box = el('div');
      while (md.childNodes.length > kept) md.removeChild(md.lastChild);
      if (next > fixed) {
        window.ViggoMarkdown.render(box, text.slice(fixed, next));
        while (box.firstChild) md.appendChild(box.firstChild);
        fixed = next; kept = md.childNodes.length;
      }
      window.ViggoMarkdown.render(box, text.slice(fixed, shown));
      while (box.firstChild) tail.appendChild(box.firstChild);
      md.appendChild(tail);
    }
    // Сколько строк уже на экране — по высоте текста: на телефоне и на компьютере строки разной длины
    function enough() {
      var line = parseFloat(getComputedStyle(md).lineHeight) || 26;
      return md.offsetHeight >= line * (TYPED_LINES - 0.4);
    }
    function finish() {
      if (timer) clearTimeout(timer);
      timer = null;
      if (writer === api) writer = null;
      var f = onEnd; onEnd = null;
      if (f) f();
    }
    function tick() {
      timer = null;
      var now = Date.now();
      if (all && full) { finish(); return; }
      budget = all ? Infinity : Math.min(budget + WORDS_PER_SEC * Math.min(now - at, 250) / 1000, 40);
      at = now;
      var before = shown;
      while (budget >= 1 && shown < text.length) {
        var to = nextWord(text, shown, full);
        if (to <= shown) break;
        shown = to; budget -= 1;
      }
      if (shown !== before) { paint(); all = all || enough(); }
      if (full && shown >= text.length) { finish(); return; }
      if (shown < text.length || full) timer = setTimeout(tick, Math.max(40, (Date.now() - now) * 3));  // слабому телефону — реже
    }
    function wake() { if (!timer) { at = Date.now(); timer = setTimeout(tick, 0); } }
    var api = {
      node: m,
      add: function (piece) { text += piece; wake(); },
      // Ответ пришёл целиком: допечатываем и вызываем done
      end: function (whole, done) {
        onEnd = done; full = true;
        if (whole && whole.slice(0, shown) === text.slice(0, shown)) text = whole;
        if (calm.matches || document.hidden || !m.isConnected) finish(); else wake();
      },
      skip: function () { if (full) finish(); },
      stop: function () { onEnd = null; finish(); }
    };
    // Не хочется ждать — касание показывает ответ целиком
    m.addEventListener('click', function (e) { if (!e.target.closest('a, button') && !String(getSelection())) api.skip(); });
    writer = api;
    return api;
  }
  document.addEventListener('visibilitychange', function () { if (document.hidden && writer) writer.skip(); });

  // Общий путь для отправки и «Ответить заново»: поток, если он есть, иначе обычный запрос
  function ask(url, body, before) {
    // Включённые плагины (только в приложениях): модель знает, например, про SQL-песочницу
    if (window.ViggoPlugins) body.plugins = window.ViggoPlugins.active();
    var typing = typingNode();
    if (before) before.replaceWith(typing); else thread.appendChild(typing);
    if (lastUser()) anchorTo(lastUser()); else reveal(typing);
    var live = null;
    function start() { live = liveNode(); typing.replaceWith(live.node); }
    var call = Viggo.stream
      ? Viggo.stream(url + '?stream=1', body, function (ev) {
          if (ev.type !== 'delta') return;
          if (!live) start();
          live.add(ev.text);
        })
      : Viggo.post(url, body);
    return call.then(function (r) {
      if (!r.ok) {
        if (live) live.stop();
        (live ? live.node : typing).remove();
        var err = new Error(r.data.error || 'Не удалось получить ответ'); err.data = r.data; throw err;
      }
      if (!live) start();
      var msg = r.data.assistant_message;
      // Новый вопрос можно писать сразу: ответ допечатывается сам, экран при этом не двигаем
      live.end(msg.content || '', function () {
        if (!live.node.isConnected) return;  // уже открыли другой диалог
        live.node.replaceWith(aiNode(msg));
        learnedNote(r.data.learned);
        markLast();
      });
      if (r.data.conversation) { upsertConv(r.data.conversation); setTitle(r.data.conversation.title); setUrl(activeId); }
      if (window.ViggoLimits) window.ViggoLimits.load();
      return r;
    });
  }

  function deliver(text, clientId, attIds) {
    setSending(true);
    ensureConv().then(function (id) {
      var body = { content: text, client_id: clientId };
      if (attIds && attIds.length) body.attachments = attIds;
      return ask('/api/conversations/' + id + '/messages/', body);
    }).catch(function (e) {
      if (e.data && e.data.code === 'limit' && window.ViggoLimits) {
        // Лимит закончился: вопрос не сохранился — убираем его из ленты и возвращаем в поле ввода
        var mine = thread.querySelectorAll('.msg.user'); if (mine.length) mine[mine.length - 1].remove();
        var card = window.ViggoLimits.card(e.data);
        dropAnchor(); thread.appendChild(card);
        if (!input.value) { input.value = text; input.dispatchEvent(new Event('input')); }
        toBottom(true);
        return;
      }
      // Повтор с тем же client_id: сервер не создаст второе сообщение
      var bad = errorNode(e.message, function () { deliver(text, clientId, attIds); });
      thread.appendChild(bad); reveal(bad);
    }).then(function () { setSending(false); });
  }

  // Ответ на последний вопрос, который остался без ответа
  function answerLast() {
    if (sending || !activeId) return;
    setSending(true);
    ask('/api/conversations/' + activeId + '/regenerate/', {}).catch(function (e) {
      var bad = e.data && e.data.code === 'limit' && window.ViggoLimits ? window.ViggoLimits.card(e.data) : errorNode(e.message, answerLast);
      thread.appendChild(bad); reveal(bad);
    }).then(function () { setSending(false); });
  }

  function regenerate(node) {
    if (sending || !activeId) return;
    setSending(true);
    var placeholder = el('div'); node.replaceWith(placeholder);
    ask('/api/conversations/' + activeId + '/regenerate/', {}, placeholder).catch(function (e) {
      thread.appendChild(node); markLast();
      if (e.data && e.data.code === 'limit' && window.ViggoLimits) { var card = window.ViggoLimits.card(e.data); thread.appendChild(card); reveal(card); return; }
      toast(e.message || 'Не получилось ответить заново', 'error');
    }).then(function () { setSending(false); });
  }

  /* ---------- Поле ввода ---------- */
  function autosize() {
    input.style.setProperty('height', 'auto');
    input.style.setProperty('height', Math.min(input.scrollHeight, 200) + 'px');
    updateSend();
  }
  var canHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  function pref(k, d) { return window.ViggoPrefs ? window.ViggoPrefs.get(k) : d; }
  input.addEventListener('input', autosize);
  // Плагин просит Viggo разобрать результат: текст попадает в поле ввода, ученик сам решает, отправлять ли
  document.addEventListener('viggo:ask', function (e) {
    if (!e.detail || !e.detail.text) return;
    input.value = e.detail.text; autosize(); input.focus();
    try { input.setSelectionRange(input.value.length, input.value.length); } catch (err) { /* не все поля умеют */ }
  });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && canHover && pref('enterSend', true)) { e.preventDefault(); send(); }
  });
  $('composer').addEventListener('submit', function (e) { e.preventDefault(); send(); });

  /* ---------- Переименование и удаление ---------- */
  $('rename').addEventListener('click', function () {
    var c = convs.filter(function (x) { return x.id === activeId; })[0];
    $('rename-input').value = c ? c.title : '';
    UI.openModal('rename-dlg', $('rename'));
    setTimeout(function () { $('rename-input').select(); }, 30);
  });
  $('rename-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var t = $('rename-input').value.trim(); if (!t || !activeId) return;
    Viggo.patch('/api/conversations/' + activeId + '/', { title: t }).then(function (r) {
      if (!r.ok) { toast(r.data.error || 'Не удалось переименовать', 'error'); return; }
      $('rename-dlg').close();
      upsertConv(r.data.conversation); setTitle(r.data.conversation.title);
      toast('Диалог переименован', 'success');
    });
  });

  var toDelete = null;
  function askDelete(c, from) {
    toDelete = c;
    $('del-text').textContent = '«' + (c.title || 'Новый диалог') + '» удалится вместе с сообщениями. Вернуть его будет нельзя.';
    UI.openModal('delete-dlg', from);
  }
  $('del-confirm').addEventListener('click', function () {
    var c = toDelete; if (!c) return;
    Viggo.del('/api/conversations/' + c.id + '/').then(function (r) {
      if (!r.ok) { toast(r.data.error || 'Не удалось удалить', 'error'); return; }
      $('delete-dlg').close();
      convs = convs.filter(function (x) { return x.id !== c.id; });
      if (activeId === c.id) openConv(null); else renderConvs();
      toast('Диалог удалён', 'success');
    });
  });

  /* ---------- Память и контекст ---------- */
  function renderFacts() {
    $('mem-count').textContent = facts.length;
    var list = $('facts'); list.textContent = '';
    var chips = $('panel-facts'); chips.textContent = '';
    if (!facts.length) {
      list.appendChild(el('li', 'empty', 'Пока пусто. Добавь факт или просто расскажи о себе в чате.'));
      chips.appendChild(el('li', 'empty', 'Пока ничего не запомнено'));
    }
    facts.forEach(function (f) {
      var li = el('li'); var s = el('span', null, f.text);
      if (f.source === 'auto') { s.appendChild(document.createTextNode(' ')); s.appendChild(el('small', null, 'из чата')); }
      var b = iconBtn('Удалить факт', ICON.trash);
      b.addEventListener('click', function () {
        Viggo.del('/api/memory/' + f.id + '/').then(function (r) { if (r.ok) loadFacts(); else toast('Не удалось удалить', 'error'); });
      });
      li.appendChild(s); li.appendChild(b); list.appendChild(li);
    });
    facts.slice(0, 8).forEach(function (f) { chips.appendChild(el('li', null, f.text)); });
    dispatchEvent(new CustomEvent('viggo:facts', { detail: facts.length }));  // счётчик в настройках
  }
  function loadFacts() {
    return Viggo.get('/api/memory/').then(function (r) { if (r.ok) { facts = r.data.facts || []; renderFacts(); } });
  }
  $('fact-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var v = $('fact-input').value.trim(); if (!v) return;
    Viggo.post('/api/memory/', { text: v }).then(function (r) {
      if (r.ok) { $('fact-input').value = ''; loadFacts(); } else toast(r.data.error || 'Не удалось добавить', 'error');
    });
  });
  $('open-memory').addEventListener('click', function () { closeSide(); UI.openModal('memory-dlg', $('open-memory')); });
  $('panel-memory').addEventListener('click', function () { UI.openModal('memory-dlg', $('panel-memory')); });

  function fillPanel(u) {
    if (!u) return;
    $('p-level').textContent = LEVELS[u.level] || '—';
    $('p-style').textContent = STYLES[u.answer_style] || '—';
    $('p-goals').textContent = u.goals || 'Не указаны';
  }
  fillPanel(me);
  // Приложение сообщает об изменённом профиле (после сохранения настроек)
  addEventListener('viggo:user', function (e) { fillPanel(e.detail); });
  if (!APP) Viggo.get('/api/auth/me/').then(function (r) { if (r.ok) fillPanel(r.data.user); });

  // Правая панель: состояние запоминается в браузере
  var panel = $('panel'), pt = $('panel-toggle');
  function setPanel(on) {
    panel.hidden = !on; pt.setAttribute('aria-pressed', on ? 'true' : 'false');
    try { localStorage.setItem('viggo:panel', on ? '1' : '0'); } catch (e) { /* хранилище недоступно */ }
  }
  var savedPanel = '1';
  try { savedPanel = localStorage.getItem('viggo:panel') || '1'; } catch (e) { /* хранилище недоступно */ }
  setPanel(savedPanel === '1');
  pt.addEventListener('click', function () { setPanel(panel.hidden); });

  /* ---------- Статус модели и сеть ---------- */
  function setStatus(online) {
    var dot = $('status-dot');
    dot.className = online ? 'dot' : 'dot dot-off';
    dot.setAttribute('title', online ? 'Модель на связи' : 'Модель недоступна — ответы будут демо');
  }
  Viggo.get('/api/model/').then(function (r) { setStatus(r.ok && r.data.online); });

  function netState() { $('offline-bar').hidden = navigator.onLine; }
  addEventListener('online', netState); addEventListener('offline', netState); netState();

  /* ---------- Мобильное меню ---------- */
  var side = $('side'), scrim = $('scrim');
  function openSide() { side.classList.add('is-open'); scrim.hidden = false; $('side-open').setAttribute('aria-expanded', 'true'); $('new-chat').focus(); }
  function closeSide() { if (!side.classList.contains('is-open')) return; side.classList.remove('is-open'); scrim.hidden = true; $('side-open').setAttribute('aria-expanded', 'false'); }
  $('side-open').addEventListener('click', openSide);
  $('side-close').addEventListener('click', closeSide);
  // Переход на другой экран из меню (Прогресс, Настройки, Помощь) закрывает меню и затемнение:
  // иначе после возврата в чат они оставались поверх и перехватывали нажатия
  side.addEventListener('click', function (e) { if (e.target.closest('[data-go]')) closeSide(); });
  addEventListener('hashchange', closeSide);
  scrim.addEventListener('click', closeSide);
  addEventListener('keydown', function (e) { if (e.key === 'Escape') closeSide(); });

  // Клавиатура на телефоне: подгоняем высоту под видимую область
  if (window.visualViewport) {
    var vv = window.visualViewport;
    var fit = function () { document.documentElement.style.setProperty('--vvh', vv.height + 'px'); if (anchor) { if (anchor.isConnected) anchorTop(); } else if (document.activeElement === input) toBottom(true); };
    vv.addEventListener('resize', fit); fit();
  }

  $('new-chat').addEventListener('click', function () { openConv(null); closeSide(); });
  $('search').addEventListener('input', renderConvs);
  $('logout').addEventListener('click', function () { Viggo.logout(); });

  /* ---------- Старт ---------- */
  window.ViggoChat.open = function (id) { closeSide(); openConv(id); };
  // Диалог, которого ещё нет в списке (задача дня): добавляем и открываем
  window.ViggoChat.openNew = function (conv) { closeSide(); upsertConv(conv); openConv(conv.id); };
  // Новый диалог с готовым текстом (с экрана «Прогресс»): ученик сам решает, отправить ли
  window.ViggoChat.compose = function (text) {
    closeSide(); openConv(null);
    setTimeout(function () { input.value = text; autosize(); input.focus(); }, 0);
  };
  window.ViggoChat.loadFacts = loadFacts;  // память очистили в настройках — обновляем список и панель
  /* Свернул приложение — чат остаётся. Вышел кнопкой «Назад» — при возвращении новый чат: Android 12+ в этом случае
     приложение не закрывает, а прячет. Недописанный вопрос, файл или ответ, который ещё идёт, не теряем. */
  if (APP) {
    var exited = false;
    window.ViggoChat.left = function () { exited = true; };
    document.addEventListener('visibilitychange', function () {
      if (document.hidden || !exited) return;
      exited = false;
      if (!activeId || sending || input.value.trim() || pending.length) return;
      closeSide(); openConv(null);
      if (!canHover) input.blur();  // клавиатура сама не выскакивает
    });
  }
  updateSend();  // при старте видна одна кнопка: микрофон
  var startId = savedConv();
  // На сайте профиль берём с сервера, в приложении он уже есть после входа
  var meReady = (me || APP) ? Promise.resolve(me) : Viggo.get('/api/auth/me/').then(function (r) { return r.ok ? r.data.user : null; }, function () { return null; });
  Promise.all([loadConvs(), meReady]).then(function (res) {
    var who = res[1], Onb = window.ViggoOnboarding;
    // Новый ученик: сначала три вопроса и первая задача
    if (Onb && Onb.should(who, convs)) { firstRun(who); return; }
    openConv(startId && convs.some(function (c) { return c.id === startId; }) ? startId : null);
  });
  function firstRun(who) {
    activeId = null; setTitle(''); setUrl(null);
    window.ViggoOnboarding.show(thread, who, LOGO, function (conv) {
      if (who) who.needs_onboarding = false;
      upsertConv(conv);
      openConv(conv.id);
    }, function () { welcome(); input.focus(); });
  }
  loadFacts();
  }
})();
