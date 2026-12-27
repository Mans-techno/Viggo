/* Главная: живой пример урока, появление секций, шаги по очереди. */
(function () {
  'use strict';
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---------- Пример урока ----------
  var LANG = document.documentElement.lang;
  var TYPING = { en: 'Viggo is typing', tg: 'Viggo менависад' }[LANG] || 'Viggo печатает';
  var LESSONS = {
    sql: {
      q: 'Не понимаю, чем WHERE отличается от HAVING',
      a: [['Шаг 1.', ' WHERE отбирает строки до группировки.'], ['Шаг 2.', ' HAVING фильтрует уже готовые группы.'], ['', 'Дать задачу, чтобы проверить?']],
      mem: 'Запомнил: тема — группировка в SQL'
    },
    python: {
      q: 'Почему мой цикл while никогда не заканчивается?',
      a: [['Шаг 1.', ' Посмотри на условие: оно всегда остаётся True.'], ['Шаг 2.', ' Внутри цикла меняй переменную из условия, например i += 1.'], ['', 'Покажешь свой код?']],
      mem: 'Запомнил: трудности — циклы'
    },
    math: {
      q: 'Как решить x² − 5x + 6 = 0?',
      a: [['Шаг 1.', ' Ищем два числа: в сумме 5, в произведении 6.'], ['Шаг 2.', ' Это 2 и 3, значит (x − 2)(x − 3) = 0.'], ['', 'Какие тогда корни, как думаешь?']],
      mem: 'Запомнил: изучает квадратные уравнения'
    }
  };
  var TRANSLATED = {
    en: {
      sql: {
        q: 'I don\'t get how WHERE differs from HAVING',
        a: [['Step 1.', ' WHERE picks rows before grouping.'], ['Step 2.', ' HAVING filters the groups afterwards.'], ['', 'Want a task to check yourself?']],
        mem: 'Remembered: topic — grouping in SQL'
      },
      python: {
        q: 'Why does my while loop never end?',
        a: [['Step 1.', ' Look at the condition: it always stays True.'], ['Step 2.', ' Change the variable from the condition inside the loop, for example i += 1.'], ['', 'Will you show me your code?']],
        mem: 'Remembered: finds loops hard'
      },
      math: {
        q: 'How do I solve x² − 5x + 6 = 0?',
        a: [['Step 1.', ' Find two numbers with sum 5 and product 6.'], ['Step 2.', ' They are 2 and 3, so (x − 2)(x − 3) = 0.'], ['', 'So what are the roots, do you think?']],
        mem: 'Remembered: studies quadratic equations'
      }
    },
    tg: {
      sql: {
        q: 'Намефаҳмам, WHERE аз HAVING чӣ фарқ дорад',
        a: [['Қадами 1.', ' WHERE сатрҳоро пеш аз гурӯҳбандӣ интихоб мекунад.'], ['Қадами 2.', ' HAVING гурӯҳҳои тайёрро филтр мекунад.'], ['', 'Барои санҷиш масъала диҳам?']],
        mem: 'Дар хотир гирифтам: мавзӯъ — гурӯҳбандӣ дар SQL'
      },
      python: {
        q: 'Чаро сикли while-и ман ҳеҷ гоҳ тамом намешавад?',
        a: [['Қадами 1.', ' Ба шарт нигоҳ кун: он ҳамеша True мемонад.'], ['Қадами 2.', ' Дар дохили сикл тағйирёбандаи шартро иваз кун, масалан i += 1.'], ['', 'Кодатро нишон медиҳӣ?']],
        mem: 'Дар хотир гирифтам: сиклҳо душворанд'
      },
      math: {
        q: 'x² − 5x + 6 = 0-ро чӣ тавр ҳал кунам?',
        a: [['Қадами 1.', ' Ду ададеро меёбем, ки суммаашон 5 ва ҳосили зарбашон 6 аст.'], ['Қадами 2.', ' Инҳо 2 ва 3, пас (x − 2)(x − 3) = 0.'], ['', 'Ба фикри ту, решаҳо кадоманд?']],
        mem: 'Дар хотир гирифтам: муодилаҳои квадратиро меомӯзад'
      }
    }
  };
  LESSONS = TRANSLATED[LANG] || LESSONS;
  var demo = document.querySelector('[data-demo]');
  if (demo) {
    var thread = demo.querySelector('[data-thread]');
    var tabs = Array.prototype.slice.call(demo.querySelectorAll('[data-topic]'));
    var timers = [], auto = true, order = ['sql', 'python', 'math'], current = 'sql';

    function later(fn, ms) { timers.push(setTimeout(fn, reduce ? 0 : ms)); }
    function clear() { timers.forEach(clearTimeout); timers = []; }
    function el(cls, html) { var d = document.createElement('div'); d.className = cls + (reduce ? '' : ' is-new'); if (html !== undefined) d.textContent = html; thread.appendChild(d); return d; }
    function answer(parts) {
      var d = el('bubble ai');
      parts.forEach(function (p, i) {
        if (i) d.appendChild(document.createElement('br'));
        if (p[0]) { var b = document.createElement('b'); b.textContent = p[0]; d.appendChild(b); }
        d.appendChild(document.createTextNode(p[1]));
      });
    }
    function play(topic) {
      clear(); current = topic; thread.textContent = '';
      tabs.forEach(function (t) { var on = t.dataset.topic === topic; t.setAttribute('aria-selected', String(on)); t.tabIndex = on ? 0 : -1; });
      var L = LESSONS[topic];
      el('bubble user', L.q);
      var typing;
      later(function () { typing = el('bubble ai typing'); typing.setAttribute('aria-label', TYPING); typing.innerHTML = '<i></i><i></i><i></i>'; }, 500);
      later(function () { typing.remove(); answer(L.a); }, 1700);
      later(function () { var c = el('memory-chip'); var dot = document.createElement('span'); dot.className = 'dot'; c.appendChild(dot); c.appendChild(document.createTextNode(L.mem)); }, 2500);
      if (auto && !reduce) later(function () { play(order[(order.indexOf(topic) + 1) % order.length]); }, 7500);
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { auto = false; play(t.dataset.topic); });
      t.addEventListener('keydown', function (e) {
        var d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return;
        e.preventDefault(); auto = false; var n = tabs[(i + d + tabs.length) % tabs.length]; n.focus(); play(n.dataset.topic);
      });
    });
    // Пример оживает, только когда виден на экране
    if ('IntersectionObserver' in window && !reduce) {
      var started = false;
      new IntersectionObserver(function (es, obs) {
        if (es[0].isIntersecting && !started) { started = true; play('sql'); obs.disconnect(); }
      }, { threshold: .4 }).observe(demo);
    }
  }

  if (reduce || !('IntersectionObserver' in window)) return;

  // ---------- Появление секций ----------
  document.documentElement.classList.add('js-reveal');
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('is-visible'); io.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -10% 0px' });
  document.querySelectorAll('.section-head, .features, .subjects, .safety, .cta-inner').forEach(function (n) { n.classList.add('reveal'); io.observe(n); });

  // ---------- Шаги загораются по очереди ----------
  var steps = document.querySelectorAll('.steps li');
  if (steps.length) {
    new IntersectionObserver(function (es, obs) {
      if (!es[0].isIntersecting) return; obs.disconnect();
      steps.forEach(function (s, i) { setTimeout(function () { s.classList.add('is-lit'); }, 250 + i * 350); });
    }, { threshold: .5 }).observe(document.querySelector('.steps'));
  }
})();
