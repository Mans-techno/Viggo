(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var thread = $('thread'), input = $('input'), sendBtn = $('send'), list = $('chat-list');
  var LOGO = document.querySelector('.brand img').getAttribute('src');
  var userName = document.querySelector('.app').dataset.userName || '';
  var convs = [], activeId = null, busy = false, query = '', facts = [];

  // ---------- Текст сообщения: блоки кода, `код`, **жирный** — без HTML от модели ----------
  function inline(parent, text) {
    var re = /(`[^`\n]+`|\*\*[^*\n]+\*\*)/g, last = 0, m;
    while ((m = re.exec(text))) {
      if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      var tok = m[0], el;
      if (tok.charAt(0) === '`') { el = document.createElement('code'); el.textContent = tok.slice(1, -1); }
      else { el = document.createElement('strong'); el.textContent = tok.slice(2, -2); }
      parent.appendChild(el); last = m.index + tok.length;
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
  }
  function renderBody(el, text) {
    var parts = String(text).split(/```[\w+-]*\n?/);
    parts.forEach(function (part, i) {
      if (!part) return;
      if (i % 2 === 1) {
        var pre = document.createElement('pre'), code = document.createElement('code');
        code.textContent = part.replace(/\n$/, ''); pre.appendChild(code);
        var b = document.createElement('button'); b.type = 'button'; b.className = 'copy'; b.textContent = 'Копировать';
        b.addEventListener('click', function () {
          navigator.clipboard.writeText(code.textContent).then(function () { b.textContent = 'Скопировано'; setTimeout(function () { b.textContent = 'Копировать'; }, 1500); })
            .catch(function () { Viggo.toast('Не удалось скопировать', 'error'); });
        });
        pre.appendChild(b); el.appendChild(pre);
      } else inline(el, part);
    });
  }
  function addMsg(role, text, opts) {
    var row = document.createElement('div'); row.className = 'msg ' + role;
    if (role === 'assistant') { var img = document.createElement('img'); img.className = 'bot'; img.src = LOGO; img.alt = ''; row.appendChild(img); }
    var body = document.createElement('div'); body.className = 'body'; renderBody(body, text);
    if (opts && opts.demo) { var f = document.createElement('span'); f.className = 'demo-flag'; f.textContent = 'Демо-ответ: модель сейчас не в сети'; body.appendChild(f); }
    row.appendChild(body); thread.appendChild(row); scrollDown(); return row;
  }
  function addNote(text) { var n = document.createElement('div'); n.className = 'note'; n.textContent = text; thread.appendChild(n); scrollDown(); }
  function scrollDown() { var m = $('messages'); m.scrollTop = m.scrollHeight; }

  // ---------- Приветствие ----------
  var SUGGEST = [
    ['Программирование', 'Объясни, что такое рекурсия, на простом примере'],
    ['SQL', 'Чем отличается WHERE от HAVING?'],
    ['Математика', 'Помоги понять, как решать квадратные уравнения'],
    ['Учёба', 'Составь мне план изучения Python на месяц']
  ];
  function welcome() {
    thread.innerHTML = '';
    var w = document.createElement('div'); w.className = 'welcome';
    var img = document.createElement('img'); img.src = LOGO; img.alt = '';
    var h = document.createElement('h1'); h.textContent = (userName ? userName + ', ' : '') + 'что изучаем сегодня?';
    var p = document.createElement('p');
    p.textContent = facts.length ? 'Я помню о тебе ' + facts.length + ' ' + plural(facts.length, 'факт', 'факта', 'фактов') + ' и учитываю их в ответах.' : 'Спроси о любой теме или выбери пример.';
    var g = document.createElement('div'); g.className = 'suggest';
    SUGGEST.forEach(function (s) {
      var b = document.createElement('button'); b.type = 'button';
      var t = document.createElement('span'); t.textContent = s[0]; b.appendChild(t); b.appendChild(document.createTextNode(s[1]));
      b.addEventListener('click', function () { send(s[1]); }); g.appendChild(b);
    });
    w.appendChild(img); w.appendChild(h); w.appendChild(p); w.appendChild(g); thread.appendChild(w);
  }
  function plural(n, a, b, c) { var m10 = n % 10, m100 = n % 100; if (m10 === 1 && m100 !== 11) return a; if (m10 >= 2 && m10 <= 4 && (m100 < 10 || m100 >= 20)) return b; return c; }

  // ---------- Список диалогов ----------
  function groupOf(iso) {
    var d = new Date(iso), now = new Date(), day = 86400000;
    var start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    if (d.getTime() >= start) return 'Сегодня';
    if (d.getTime() >= start - day) return 'Вчера';
    if (d.getTime() >= start - 7 * day) return 'Эта неделя';
    return 'Раньше';
  }
  function renderList() {
    list.innerHTML = '';
    var shown = convs.filter(function (c) { return !query || (c.title || '').toLowerCase().indexOf(query) !== -1; });
    if (!shown.length) { var e = document.createElement('li'); e.className = 'chat-empty'; e.textContent = query ? 'Ничего не найдено' : 'Здесь появятся твои диалоги'; list.appendChild(e); return; }
    var last = '';
    shown.forEach(function (c) {
      var g = groupOf(c.updated_at);
      if (g !== last) { var gl = document.createElement('li'); gl.className = 'chat-group'; gl.textContent = g; list.appendChild(gl); last = g; }
      var li = document.createElement('li'); li.className = 'chat-item' + (c.id === activeId ? ' active' : '');
      var b = document.createElement('button'); b.type = 'button'; b.className = 'open'; b.textContent = c.title || 'Новый диалог';
      if (c.id === activeId) b.setAttribute('aria-current', 'true');
      b.addEventListener('click', function () { open(c.id); closeSide(); });
      var d = document.createElement('button'); d.type = 'button'; d.className = 'icon-btn del'; d.setAttribute('aria-label', 'Удалить диалог «' + (c.title || 'Новый диалог') + '»');
      d.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>';
      d.addEventListener('click', function () { askDelete(c); });
      li.appendChild(b); li.appendChild(d); list.appendChild(li);
    });
  }
  function loadList() {
    return Viggo.get('/api/conversations/').then(function (r) {
      if (r.ok) { convs = r.data.conversations; renderList(); }
    });
  }
  function current() { for (var i = 0; i < convs.length; i++) if (convs[i].id === activeId) return convs[i]; return null; }
  function setTitle() { var c = current(); $('chat-title').textContent = c ? (c.title || 'Новый диалог') : 'Новый диалог'; $('rename').hidden = !c; }

  function open(id) {
    activeId = id; history.replaceState(null, '', id ? '#c' + id : location.pathname);
    renderList(); setTitle();
    if (!id) { welcome(); return; }
    thread.innerHTML = '';
    var w = document.createElement('div'); w.className = 'msg assistant'; w.innerHTML = '<div class="body"><span class="typing"><i></i><i></i><i></i></span></div>'; thread.appendChild(w);
    Viggo.get('/api/conversations/' + id + '/messages/').then(function (r) {
      if (activeId !== id) return;
      thread.innerHTML = '';
      if (!r.ok) { Viggo.toast(r.data.error || 'Диалог не найден', 'error'); open(null); return; }
      if (!r.data.messages.length) { welcome(); return; }
      r.data.messages.forEach(function (m) { addMsg(m.role, m.content); });
    });
  }

  // ---------- Отправка ----------
  function send(text) {
    text = (text || '').trim();
    if (!text || busy) return;
    busy = true; input.value = ''; autosize(); toggle();
    if (!activeId) thread.innerHTML = '';
    addMsg('user', text);
    var wait = document.createElement('div'); wait.className = 'msg assistant';
    wait.innerHTML = '<img class="bot" alt="" src="' + LOGO + '"><div class="body"><span class="typing" aria-label="Viggo думает"><i></i><i></i><i></i></span></div>';
    thread.appendChild(wait); scrollDown();

    var ready = activeId ? Promise.resolve(activeId) : Viggo.post('/api/conversations/', {}).then(function (r) {
      if (!r.ok) throw r; convs.unshift(r.data.conversation); activeId = r.data.conversation.id;
      history.replaceState(null, '', '#c' + activeId); return activeId;
    });
    ready.then(function (id) { return Viggo.post('/api/conversations/' + id + '/messages/', { content: text }); })
      .then(function (r) {
        wait.remove(); busy = false; toggle();
        if (!r.ok) { failed(text, r.data.error); return; }
        var d = r.data;
        (d.learned || []).forEach(function (f) { addNote('Запомнил: ' + f); });
        if (d.learned && d.learned.length) loadFacts();
        addMsg('assistant', d.assistant_message.content, { demo: d.demo });
        if (d.demo) setStatus(false);
        for (var i = 0; i < convs.length; i++) if (convs[i].id === d.conversation.id) convs.splice(i, 1);
        convs.unshift(d.conversation); renderList(); setTitle();
      })
      .catch(function (r) { wait.remove(); busy = false; toggle(); failed(text, r && r.data && r.data.error); });
  }
  function failed(text, msg) {
    var row = document.createElement('div'); row.className = 'error-row';
    var s = document.createElement('span'); s.textContent = msg || 'Сообщение не отправилось.';
    var b = document.createElement('button'); b.type = 'button'; b.className = 'btn btn-ghost'; b.textContent = 'Повторить';
    b.addEventListener('click', function () { row.remove(); var prev = row.previousElementSibling; if (prev && prev.classList.contains('user')) prev.remove(); send(text); });
    row.appendChild(s); row.appendChild(b); thread.appendChild(row); scrollDown();
  }

  // ---------- Ввод ----------
  function autosize() { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 200) + 'px'; }
  function toggle() { sendBtn.disabled = busy || !input.value.trim(); }
  input.addEventListener('input', function () { autosize(); toggle(); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && matchMedia('(hover: hover)').matches) { e.preventDefault(); send(input.value); }
  });
  $('form').addEventListener('submit', function (e) { e.preventDefault(); send(input.value); });
  $('new-chat').addEventListener('click', function () { open(null); closeSide(); input.focus(); });
  $('search').addEventListener('input', function () { query = this.value.trim().toLowerCase(); renderList(); });
  $('logout').addEventListener('click', Viggo.logout);

  // ---------- Переименование и удаление ----------
  var renameDlg = $('rename-dlg'), delDlg = $('delete-dlg'), memDlg = $('memory-dlg'), toDelete = null;
  [renameDlg, delDlg, memDlg].forEach(Viggo.closeOnBackdrop);
  $('rename').addEventListener('click', function () { var c = current(); if (!c) return; $('rename-input').value = c.title || ''; renameDlg.showModal(); });
  $('rename-form').addEventListener('submit', function (e) {
    e.preventDefault(); var c = current(); var t = $('rename-input').value.trim(); if (!c || !t) return;
    Viggo.patch('/api/conversations/' + c.id + '/', { title: t }).then(function (r) {
      if (r.ok) { c.title = r.data.conversation.title; renderList(); setTitle(); renameDlg.close(); }
      else Viggo.toast(r.data.error || 'Не получилось', 'error');
    });
  });
  function askDelete(c) { toDelete = c; $('del-text').textContent = '«' + (c.title || 'Новый диалог') + '» удалится навсегда.'; delDlg.showModal(); }
  $('del-confirm').addEventListener('click', function () {
    var c = toDelete; if (!c) return;
    Viggo.del('/api/conversations/' + c.id + '/').then(function (r) {
      delDlg.close();
      if (!r.ok) { Viggo.toast(r.data.error || 'Не получилось удалить', 'error'); return; }
      convs = convs.filter(function (x) { return x.id !== c.id; });
      if (activeId === c.id) open(null); else renderList();
      Viggo.toast('Диалог удалён', 'ok');
    });
  });

  // ---------- Память ----------
  function loadFacts() {
    return Viggo.get('/api/memory/').then(function (r) { if (r.ok) { facts = r.data.facts; $('mem-count').textContent = facts.length; renderFacts(); } });
  }
  function renderFacts() {
    var ul = $('facts'); ul.innerHTML = '';
    if (!facts.length) { var e = document.createElement('li'); e.className = 'empty'; e.textContent = 'Пока пусто. Расскажи о себе в диалоге или добавь факт ниже.'; ul.appendChild(e); return; }
    facts.forEach(function (f) {
      var li = document.createElement('li'); var s = document.createElement('span'); s.textContent = f.text;
      var src = document.createElement('small'); src.className = 'src'; src.textContent = f.source === 'manual' ? 'вручную' : 'авто';
      var b = document.createElement('button'); b.type = 'button'; b.className = 'icon-btn'; b.setAttribute('aria-label', 'Забыть: ' + f.text);
      b.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
      b.addEventListener('click', function () { Viggo.del('/api/memory/' + f.id + '/').then(function (r) { if (r.ok) loadFacts(); }); });
      li.appendChild(s); li.appendChild(src); li.appendChild(b); ul.appendChild(li);
    });
  }
  $('open-memory').addEventListener('click', function () { loadFacts(); closeSide(); memDlg.showModal(); });
  $('fact-form').addEventListener('submit', function (e) {
    e.preventDefault(); var v = $('fact-input').value.trim(); if (!v) return;
    Viggo.post('/api/memory/', { text: v }).then(function (r) {
      if (r.ok) { $('fact-input').value = ''; loadFacts(); } else Viggo.toast(r.data.error || 'Не получилось', 'error');
    });
  });

  // ---------- Мобильное меню ----------
  function openSide() { $('sidebar').classList.add('open'); $('scrim').hidden = false; }
  function closeSide() { $('sidebar').classList.remove('open'); $('scrim').hidden = true; }
  $('open-side').addEventListener('click', openSide); $('close-side').addEventListener('click', closeSide); $('scrim').addEventListener('click', closeSide);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeSide(); });

  // ---------- Статус модели ----------
  function setStatus(on) {
    $('status-dot').className = 'dot' + (on ? '' : ' off');
    $('status-text').textContent = $('status-text').dataset.base + (on ? ' · в сети' : ' · демо-режим');
  }
  $('status-text').dataset.base = $('status-text').textContent;
  Viggo.get('/api/model/').then(function (r) { setStatus(r.ok && r.data.online); });

  // ---------- Старт ----------
  Promise.all([loadList(), loadFacts()]).then(function () {
    var m = location.hash.match(/^#c(\d+)$/), id = m ? Number(m[1]) : null;
    open(id && convs.some(function (c) { return c.id === id; }) ? id : null);
  });
})();
