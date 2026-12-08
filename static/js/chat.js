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
  var SUGGEST = [
    ['SQL', 'Объясни JOIN на простом примере с двумя таблицами'],
    ['Python', 'Чем список отличается от кортежа? Покажи код'],
    ['Математика', 'Как решать квадратные уравнения через дискриминант?'],
    ['Английский', 'Когда использовать Present Perfect, а когда Past Simple?']
  ];

  var convs = [];
  var activeId = null;
  var sending = false;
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
    trash: 'M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3'
  };
  function uid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 12);
  }
  function nearBottom() { return scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 140; }
  function toBottom(force) { if (force || nearBottom()) scroll.scrollTop = scroll.scrollHeight; }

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
    thread.textContent = '';
    var w = el('div', 'welcome');
    var img = el('img'); img.src = LOGO; img.alt = ''; w.appendChild(img);
    var name = userName.split(' ')[0];
    w.appendChild(el('h1', null, name ? 'Привет, ' + name + '!' : 'Привет!'));
    w.appendChild(el('p', null, 'Спроси о любой теме — объясню по шагам, с примерами и кодом.'));
    var s = el('div', 'suggest');
    SUGGEST.forEach(function (x) {
      var b = el('button'); b.type = 'button';
      b.appendChild(el('span', null, x[0])); b.appendChild(document.createTextNode(x[1]));
      b.addEventListener('click', function () { input.value = x[1]; autosize(); send(); });
      s.appendChild(b);
    });
    w.appendChild(s);
    thread.appendChild(w);
  }

  function userNode(text, animate) {
    var m = el('div', 'msg user' + (animate ? ' is-new' : ''));
    m.appendChild(el('div', 'bubble', text));
    return m;
  }

  function aiNode(msg, animate) {
    var m = el('div', 'msg ai' + (animate ? ' is-new' : ''));
    m.dataset.id = msg.id;
    var ava = el('img', 'ava'); ava.src = LOGO; ava.alt = ''; m.appendChild(ava);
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
    var regen = iconBtn('Ответить заново', ICON.redo); regen.classList.add('regen');
    regen.addEventListener('click', function () { regenerate(m); });
    acts.appendChild(regen);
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
    var ava = el('img', 'ava'); ava.src = LOGO; ava.alt = ''; m.appendChild(ava);
    var t = el('div', 'typing'); t.setAttribute('aria-label', 'Viggo печатает');
    t.appendChild(el('i')); t.appendChild(el('i')); t.appendChild(el('i'));
    t.appendChild(el('span', 'typing-label', 'Viggo думает…'));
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
    if (sending) return;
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
      msgs.forEach(function (m) { thread.appendChild(m.role === 'user' ? userNode(m.content) : aiNode(m)); });
      markLast();
      toBottom(true);
    });
  }

  /* ---------- Отправка ---------- */
  function setSending(on) {
    sending = on;
    sendBtn.setAttribute('aria-busy', on ? 'true' : 'false');
    updateSend();
  }
  function updateSend() { sendBtn.disabled = sending || !input.value.trim(); }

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
    if (!text || sending) return;
    if (!navigator.onLine) { toast('Нет интернета. Проверь подключение и попробуй снова.', 'error'); return; }
    if (thread.querySelector('.welcome')) thread.textContent = '';
    input.value = ''; autosize();
    thread.appendChild(userNode(text, true));
    toBottom(true);
    deliver(text, uid());
  }

  // Ответ, который печатается по мере генерации. Перерисовываем не чаще ~10 раз в секунду.
  function liveNode() {
    var m = el('div', 'msg ai is-new');
    var ava = el('img', 'ava'); ava.src = LOGO; ava.alt = ''; m.appendChild(ava);
    var body = el('div', 'ai-body'); var md = el('div', 'md'); body.appendChild(md); m.appendChild(body);
    var text = '', timer = null;
    function paint() { timer = null; var stick = nearBottom(); window.ViggoMarkdown.render(md, text); if (stick) toBottom(true); }
    return {
      node: m,
      add: function (piece) { text += piece; if (!timer) timer = setTimeout(paint, 90); },
      stop: function () { if (timer) clearTimeout(timer); timer = null; }
    };
  }

  // Общий путь для отправки и «Ответить заново»: поток, если он есть, иначе обычный запрос
  function ask(url, body, before) {
    var typing = typingNode();
    if (before) before.replaceWith(typing); else thread.appendChild(typing);
    toBottom(true);
    var live = null;
    var call = Viggo.stream
      ? Viggo.stream(url + '?stream=1', body, function (ev) {
          if (ev.type !== 'delta') return;
          if (!live) { live = liveNode(); typing.replaceWith(live.node); }
          live.add(ev.text);
        })
      : Viggo.post(url, body);
    return call.then(function (r) {
      if (live) live.stop();
      var spot = live ? live.node : typing;
      if (!r.ok) { spot.remove(); throw new Error(r.data.error || 'Не удалось получить ответ'); }
      spot.replaceWith(aiNode(r.data.assistant_message, !live));
      learnedNote(r.data.learned);
      if (r.data.conversation) { upsertConv(r.data.conversation); setTitle(r.data.conversation.title); setUrl(activeId); }
      markLast();
      toBottom(true);
      return r;
    });
  }

  function deliver(text, clientId) {
    setSending(true);
    ensureConv().then(function (id) {
      return ask('/api/conversations/' + id + '/messages/', { content: text, client_id: clientId });
    }).catch(function (e) {
      // Повтор с тем же client_id: сервер не создаст второе сообщение
      thread.appendChild(errorNode(e.message, function () { deliver(text, clientId); }));
      toBottom(true);
    }).then(function () { setSending(false); });
  }

  function regenerate(node) {
    if (sending || !activeId) return;
    setSending(true);
    var placeholder = el('div'); node.replaceWith(placeholder);
    ask('/api/conversations/' + activeId + '/regenerate/', {}, placeholder).catch(function (e) {
      thread.appendChild(node); markLast();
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
  input.addEventListener('input', autosize);
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && canHover) { e.preventDefault(); send(); }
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
    var fit = function () { document.documentElement.style.setProperty('--vvh', vv.height + 'px'); if (document.activeElement === input) toBottom(true); };
    vv.addEventListener('resize', fit); fit();
  }

  $('new-chat').addEventListener('click', function () { openConv(null); closeSide(); });
  $('search').addEventListener('input', renderConvs);
  $('logout').addEventListener('click', function () { Viggo.logout(); });

  /* ---------- Старт ---------- */
  window.ViggoChat.open = function (id) { closeSide(); openConv(id); };
  // Новый диалог с готовым текстом (с экрана «Прогресс»): ученик сам решает, отправить ли
  window.ViggoChat.compose = function (text) {
    closeSide(); openConv(null);
    setTimeout(function () { input.value = text; autosize(); input.focus(); }, 0);
  };
  var startId = savedConv();
  loadConvs().then(function () { openConv(startId && convs.some(function (c) { return c.id === startId; }) ? startId : null); });
  loadFacts();
  }
})();
