/* Первый запуск Viggo: три вопроса (предмет, уровень, цель) и сразу первая задача.
   Показывается в чате новому ученику, у которого ещё нет ни одного сообщения.
   Каждый выбор — одно нажатие; после третьего сервер создаёт диалог с задачей. Текст — только через textContent. */
(function () {
  'use strict';

  var SUBJECTS = [
    ['sql', 'SQL и базы данных'], ['python', 'Python'], ['math', 'Математика'], ['english', 'Английский'],
    ['physics', 'Физика'], ['chemistry', 'Химия'], ['other', 'Другое']
  ];
  var LEVELS = [
    ['beginner', 'Начинающий', 'Объясняю с нуля, без сложных терминов'],
    ['intermediate', 'Средний', 'Основы знаешь — идём глубже'],
    ['advanced', 'Продвинутый', 'Коротко, по делу, с тонкостями']
  ];
  var GOALS = [
    ['exam', 'Подготовиться к экзамену'], ['school', 'Подтянуть учёбу в школе или вузе'],
    ['work', 'Для работы или своего проекта'], ['interest', 'Просто интересно']
  ];

  function flagKey(me) { return 'viggo:onboarded:' + ((me && me.id) || ''); }
  function done(me) { try { localStorage.setItem(flagKey(me), '1'); } catch (e) { /* без хранилища */ } }
  function skipped(me) { try { return localStorage.getItem(flagKey(me)) === '1'; } catch (e) { return false; } }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  // Показывать ли первый запуск: сервер говорит «новый», диалогов нет, на этом устройстве ещё не проходили
  function should(me, convs) {
    return !!(me && me.needs_onboarding && !(convs && convs.length) && !skipped(me));
  }

  // box — куда рисовать (лента чата); logo — картинка Viggo; onDone(conversation, user) — когда задача готова;
  // onSkip() — ученик решил начать без вопросов
  function show(box, me, logo, onDone, onSkip) {
    var answers = {}, step = 0;
    var root = el('div', 'welcome onboard');
    box.textContent = '';
    box.appendChild(root);

    function header(n, title, sub) {
      root.textContent = '';
      var img = el('img'); img.src = logo; img.alt = ''; root.appendChild(img);
      var first = ((me && me.name) || '').split(' ')[0];
      if (n === 1) root.appendChild(el('p', 'onb-hello', first ? 'Привет, ' + first + '! Давай настроим Viggo под тебя.' : 'Давай настроим Viggo под тебя.'));
      root.appendChild(el('p', 'onb-step', 'Шаг ' + n + ' из 3'));
      var h = el('h1', null, title); h.tabIndex = -1; root.appendChild(h);
      if (sub) root.appendChild(el('p', null, sub));
      return h;
    }
    function footer() {
      var row = el('div', 'onb-foot');
      if (step > 0) {
        var back = el('button', 'btn btn-ghost', 'Назад'); back.type = 'button';
        back.addEventListener('click', function () { step--; render(); });
        row.appendChild(back);
      }
      var skip = el('button', 'btn btn-ghost', 'Пропустить'); skip.type = 'button';
      skip.addEventListener('click', function () { done(me); onSkip(); });
      row.appendChild(skip);
      root.appendChild(row);
    }
    function options(list, field, cls) {
      var wrap = el('div', 'onb-options ' + cls);
      list.forEach(function (o) {
        var b = el('button', null); b.type = 'button';
        b.appendChild(el('b', null, o[1]));
        if (o[2]) b.appendChild(el('span', null, o[2]));
        if (answers[field] === o[0]) b.setAttribute('aria-pressed', 'true');
        b.addEventListener('click', function () { answers[field] = o[0]; step++; render(); });
        wrap.appendChild(b);
      });
      root.appendChild(wrap);
    }

    function submit() {
      var h = header(3, 'Готовлю первую задачу…');
      root.appendChild(el('span', 'skeleton skeleton-text'));
      Viggo.post('/api/onboarding/', answers).then(function (r) {
        if (r.ok) { done(me); onDone(r.data.conversation, r.data.user); return; }
        if (r.status === 409) { done(me); onSkip(); return; }  // уже проходил на другом устройстве
        h.textContent = 'Не получилось подготовить задачу';
        root.lastChild.remove();
        root.appendChild(el('p', null, (r.data && r.data.error) || 'Проверь интернет и попробуй ещё раз.'));
        var again = el('button', 'btn btn-primary', 'Попробовать ещё раз'); again.type = 'button';
        again.addEventListener('click', submit);
        root.appendChild(again);
        step = 2; footer();
      }, function () {
        step = 2; render();
        if (window.Viggo && Viggo.toast) Viggo.toast('Нет связи с сервером', 'error');
      });
    }

    function render() {
      var h;
      if (step === 0) {
        h = header(1, 'Что будем изучать?');
        options(SUBJECTS, 'subject', 'onb-grid');
      } else if (step === 1) {
        h = header(2, 'Какой у тебя уровень?', 'Можно поменять потом в настройках.');
        options(LEVELS, 'level', 'onb-list');
      } else if (step === 2) {
        h = header(3, 'Зачем тебе это?');
        options(GOALS, 'goal', 'onb-list');
      } else {
        submit();
        return;
      }
      footer();
      if (step > 0 && h) h.focus();
    }
    render();
  }

  window.ViggoOnboarding = { should: should, show: show, skip: done };
})();
