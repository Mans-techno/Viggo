/* Экран «Прогресс»: серия дней, активность за две недели, предметы и последние темы.
   Все цифры — из настоящих диалогов ученика; когда данных нет, показываем пустое состояние. */
(function () {
  'use strict';

  var DAYS = ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'];

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function plural(n, one, few, many) {
    var m10 = n % 10, m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }
  function stat(value, label, note, hot) {
    var s = el('div', 'stat' + (hot ? ' is-hot' : ''));
    s.appendChild(el('b', null, String(value)));
    s.appendChild(el('span', null, label));
    if (note) s.appendChild(el('small', null, note));
    return s;
  }
  function card(title) {
    var c = el('section', 'set-card');
    c.appendChild(el('h2', null, title));
    return c;
  }

  function draw(root, d) {
    root.textContent = '';
    if (!d.totals.questions) {
      var e = el('div', 'set-card empty-progress');
      e.appendChild(el('h2', null, 'Здесь появится твой прогресс'));
      e.appendChild(el('p', null, 'Задай Viggo первый вопрос — мы начнём считать дни занятий, вопросы и предметы.'));
      var b = el('button', 'btn btn-primary', 'Задать вопрос'); b.type = 'button'; b.setAttribute('data-go', 'chat');
      e.appendChild(b);
      root.appendChild(e);
      return;
    }

    var row = el('div', 'stat-row');
    var cur = d.streak.current;
    row.appendChild(stat(cur, plural(cur, 'день подряд', 'дня подряд', 'дней подряд'),
      d.streak.best > cur ? 'рекорд — ' + d.streak.best : (cur > 1 ? 'твой рекорд' : (cur ? '' : 'начни сегодня')), cur > 0));
    row.appendChild(stat(d.week.questions, plural(d.week.questions, 'вопрос', 'вопроса', 'вопросов') + ' за неделю'));
    row.appendChild(stat(d.totals.questions, plural(d.totals.questions, 'вопрос', 'вопроса', 'вопросов') + ' всего',
      d.totals.active_days + ' ' + plural(d.totals.active_days, 'день', 'дня', 'дней') + ' с занятиями'));
    root.appendChild(row);

    // Активность за 14 дней: высота столбика — число вопросов, подпись над ним
    var act = card('Активность за две недели');
    var max = Math.max.apply(null, d.days.map(function (x) { return x.questions; })) || 1;
    var bars = el('div', 'bars'), labels = el('div', 'bar-days');
    bars.setAttribute('role', 'img');
    bars.setAttribute('aria-label', 'Вопросов по дням: ' + d.days.map(function (x) { return x.date.slice(5) + ' — ' + x.questions; }).join(', '));
    d.days.forEach(function (x, i) {
      var b = el('div', 'bar' + (x.questions ? ' has' : '') + (i === d.days.length - 1 ? ' today' : ''));
      b.appendChild(el('em', null, x.questions ? String(x.questions) : ''));
      var fill = el('i'); fill.style.setProperty('height', Math.max(3, Math.round(x.questions / max * 100)) + '%');
      b.appendChild(fill); bars.appendChild(b);
      var day = new Date(x.date + 'T12:00:00');
      labels.appendChild(el('span', null, i === d.days.length - 1 ? 'сег' : DAYS[day.getDay()]));
    });
    act.appendChild(bars); act.appendChild(labels);
    root.appendChild(act);

    // Предметы
    if (d.subjects.length) {
      var sc = card('Предметы');
      var top = d.subjects[0].questions || 1, list = el('ul', 'subj-list');
      d.subjects.forEach(function (s) {
        var li = el('li'), head = el('div', 'subj-head');
        head.appendChild(el('strong', null, s.name));
        head.appendChild(el('span', null, s.questions + ' ' + plural(s.questions, 'вопрос', 'вопроса', 'вопросов') + ' · ' +
          s.conversations + ' ' + plural(s.conversations, 'диалог', 'диалога', 'диалогов')));
        var m = el('div', 'meter'), f = el('i'); f.style.setProperty('width', Math.max(4, Math.round(s.questions / top * 100)) + '%');
        m.appendChild(f); li.appendChild(head); li.appendChild(m); list.appendChild(li);
      });
      sc.appendChild(list); root.appendChild(sc);
    }

    // Память о темах: где ошибки повторяются, что уже получается, что изучается
    if (d.topics && d.topics.length) root.appendChild(topicsCard(d.topics));

    // Продолжить, где остановился
    if (d.recent.length) {
      var rc = card('Продолжить');
      var rl = el('ul', 'recent-list');
      d.recent.forEach(function (c) {
        var li = el('li'), b = el('button'); b.type = 'button';
        b.appendChild(el('span', 't', c.title || 'Новый диалог'));
        b.appendChild(el('span', 'tag', d.subject_names[c.subject] || 'Другое'));
        b.addEventListener('click', function () { window.ViggoApp.openConversation(c.id); });
        li.appendChild(b); rl.appendChild(li);
      });
      rc.appendChild(rl); root.appendChild(rc);
    }
  }

  function forgetBtn(t, li) {
    var b = el('button', 'icon-btn topic-x'); b.type = 'button';
    b.setAttribute('aria-label', 'Забыть тему «' + t.name + '»');
    b.textContent = '×';
    b.addEventListener('click', function () {
      Viggo.del('/api/topics/' + t.id + '/').then(function (r) {
        if (r.ok) li.remove(); else Viggo.toast(r.data.error || 'Не удалось удалить', 'error');
      });
    });
    return b;
  }

  function topicsCard(topics) {
    var c = card('Темы');
    c.appendChild(el('p', null, 'Viggo отмечает темы из твоих вопросов и учитывает их в ответах.'));
    var weak = topics.filter(function (t) { return t.status === 'weak'; });
    var strong = topics.filter(function (t) { return t.status === 'strong'; });
    var learning = topics.filter(function (t) { return t.status === 'learning'; });

    if (weak.length) {
      c.appendChild(el('h3', 'topic-group', 'Стоит повторить'));
      var wl = el('ul', 'topic-list');
      weak.forEach(function (t) {
        var li = el('li', 'topic-weak'), body = el('div', 'topic-body');
        body.appendChild(el('strong', null, t.name));
        body.appendChild(el('span', null, t.last_mistake ? 'Ошибка: ' + t.last_mistake : t.subject_name));
        var go = el('button', 'btn btn-secondary btn-sm', 'Разобрать'); go.type = 'button';
        go.addEventListener('click', function () {
          window.ViggoApp.compose('Давай разберём тему «' + t.name + '».' + (t.last_mistake ? ' В прошлый раз я ошибся: ' + t.last_mistake + '.' : '') +
            ' Объясни, где обычно ошибаются, и проверь меня одним вопросом.');
        });
        li.appendChild(body); li.appendChild(go); li.appendChild(forgetBtn(t, li)); wl.appendChild(li);
      });
      c.appendChild(wl);
    }
    [['Получается', strong, 'chip-strong'], ['Изучаешь', learning, '']].forEach(function (g) {
      if (!g[1].length) return;
      c.appendChild(el('h3', 'topic-group', g[0]));
      var ul = el('ul', 'topic-chips'), SHOW = 10;
      g[1].forEach(function (t, n) {
        var li = el('li', g[2]); li.title = t.name;
        li.appendChild(el('span', null, t.name)); li.appendChild(forgetBtn(t, li));
        if (n >= SHOW) li.hidden = true;
        ul.appendChild(li);
      });
      c.appendChild(ul);
      if (g[1].length > SHOW) {  // длинный список сворачиваем, чтобы экран не превращался в стену тем
        var more = el('button', 'linklike topic-more', 'Показать все (' + g[1].length + ')'); more.type = 'button';
        more.addEventListener('click', function () {
          var open = more.dataset.open === '1';
          Array.prototype.forEach.call(ul.children, function (li, n) { if (n >= SHOW) li.hidden = open; });
          more.dataset.open = open ? '0' : '1';
          more.textContent = open ? 'Показать все (' + g[1].length + ')' : 'Свернуть';
        });
        c.appendChild(more);
      }
    });
    return c;
  }

  window.ViggoProgress = {
    load: function () {
      var root = document.getElementById('progress-body');
      var tz = 'Asia/Dushanbe';
      try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || tz; } catch (e) { /* старый WebView */ }
      Viggo.get('/api/progress/?tz=' + encodeURIComponent(tz)).then(function (r) {
        if (r.ok) { draw(root, r.data); return; }
        root.textContent = '';
        var e = el('div', 'set-card empty-progress');
        e.appendChild(el('p', null, r.data.error || 'Не удалось загрузить прогресс.'));
        var b = el('button', 'btn btn-secondary', 'Повторить'); b.type = 'button';
        b.addEventListener('click', window.ViggoProgress.load);
        e.appendChild(b); root.appendChild(e);
      });
    }
  };
})();
