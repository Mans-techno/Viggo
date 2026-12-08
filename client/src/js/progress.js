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
