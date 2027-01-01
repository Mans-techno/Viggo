/* Безопасный Markdown для ответов Viggo.
   Строит DOM напрямую (никакого innerHTML из текста модели), поэтому HTML в ответе
   показывается как текст. Поддержано: заголовки, списки, таблицы, цитаты, код с подсветкой,
   формулы ($…$ и $$…$$), ссылки, жирный и курсив. Подсветка и формулы грузятся только когда нужны. */
(function () {
  'use strict';

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  // ---------- Строчные элементы ----------
  var INLINE = /(`[^`\n]+`)|(\$[^$\n]+?\$)|(\*\*[^*\n]+\*\*)|(__[^_\n]+__)|(\*[^*\s][^*\n]*\*)|(_[^_\s][^_\n]*_)|(\[[^\]\n]+\]\((https?:\/\/[^\s)]+)\))|(\$\$[^\n]+?\$\$)/g;
  var WORDCH = /[0-9A-Za-zА-Яа-яЁёҒғӢӣҚқӮӯҲҳҶҷ]/;
  function inline(parent, text) {
    // Своё выражение на каждый вызов: inline() вызывает себя для **жирного** и *курсива*,
    // а общий /g-regex сбрасывал позицию внешнего цикла — страница зависала навсегда.
    var re = new RegExp(INLINE.source, 'g'), last = 0, m;
    while ((m = re.exec(text))) {
      // order_id, 2*3*4, __init__ — это имена и вычисления, а не курсив и жирный: оставляем как есть
      if (m[4] || m[5] || m[6]) {
        var before = text.charAt(m.index - 1), after = text.charAt(m.index + m[0].length);
        if (WORDCH.test(before) || WORDCH.test(after) || (m[4] && /^__[a-z]+(_[a-z]+)*__$/.test(m[0]))) { re.lastIndex = m[4] && !WORDCH.test(before) && !WORDCH.test(after) ? m.index + m[0].length : m.index + 1; continue; }
      }
      if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      var t = m[0], node;
      if (m[1]) {
        // `\frac{a}{b}` в обратных кавычках — это формула, а не код
        var code = t.slice(1, -1);
        if (/\\(frac|sqrt|text|cdot|times|sum|int|pi|alpha|beta|Delta|le|ge|neq|pm|infty)\b|\^\{|_\{/.test(code) && !/[;(){}]\s*$|=>|\bdef\b|\breturn\b/.test(code.replace(/\{[^}]*\}/g, ''))) {
          node = el('span', 'md-math'); node.dataset.math = code; node.textContent = code;
        } else node = el('code', 'md-code', code);
      }
      else if (m[2]) {
        // $5 и $10 в обычном тексте — не формула: формула не начинается и не кончается пробелом
        var inner = t.slice(1, -1);
        var mathy = /\\[a-zA-Z]+|[\^_=]/.test(inner);
        if ((/^\s|\s$/.test(inner) && !mathy) || /^\d/.test(inner) && /\d$/.test(inner) && !/[\\^_=+]/.test(inner)) { node = document.createTextNode(t); }
        else { node = el('span', 'md-math'); node.dataset.math = inner.trim(); node.textContent = inner.trim(); }
      }
      else if (m[3] || m[4]) { node = el('strong'); inline(node, t.slice(2, -2)); }
      else if (m[5] || m[6]) { node = el('em'); inline(node, t.slice(1, -1)); }
      else if (m[9]) {
        node = el('span', 'md-math md-math-block'); node.dataset.math = t.slice(2, -2); node.dataset.display = '1'; node.textContent = node.dataset.math;
      }
      else if (m[7]) {
        node = el('a'); node.href = m[8]; if (!window.VIGGO_APP) node.target = '_blank'; node.rel = 'noopener noreferrer';  // в приложении внешние ссылки и так открывает браузер
        node.textContent = t.slice(1, t.indexOf(']('));
      }
      parent.appendChild(node);
      last = m.index + t.length;
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
  }

  function lines(parent, arr) {
    arr.forEach(function (line, i) { if (i) parent.appendChild(el('br')); inline(parent, line); });
  }

  // ---------- Блоки ----------
  function splitRow(row) {
    return row.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(function (c) { return c.trim(); });
  }

  // Модель переносит строки в ячейках тегом <br>: делаем настоящий перенос, а пункты «• …» — списком.
  // <br> внутри `кода` и ячейка из одного <br> (урок по HTML) остаются текстом.
  function cell(parent, text) {
    var parts = [''];
    text.split(/(`[^`]*`|<br\s*\/?>)/i).forEach(function (s) {
      if (/^<br/i.test(s)) parts.push(''); else parts[parts.length - 1] += s;
    });
    parts = parts.map(function (s) { return s.trim(); }).filter(Boolean);
    if (parts.length < 2 && !/^[•‣▪]\s/.test(parts[0] || '')) { inline(parent, parts[0] || text); return; }
    var list = null, plain = false;
    parts.forEach(function (s) {
      var m = s.match(/^[•‣▪·*–-]\s+(.*)$/);
      if (m) {
        if (!list) { list = el('ul'); parent.appendChild(list); }
        var li = el('li'); inline(li, m[1]); list.appendChild(li); plain = false;
      } else {
        if (plain) parent.appendChild(el('br'));
        inline(parent, s); list = null; plain = true;
      }
    });
  }

  // Таблица с длинным текстом на телефоне превращается в карточки (стили — .is-cards в chat.css)
  function markCards(scroll, table) {
    var heads = [].map.call(table.tHead.rows[0].cells, function (c) { return c.textContent; }), longest = 0;
    var cells = table.tBodies[0].querySelectorAll('td');
    cells.forEach(function (c) { longest = Math.max(longest, c.textContent.length); });
    if (heads.length < 2 || longest <= (heads.length === 2 ? 60 : 28)) return;
    scroll.classList.add('is-cards');
    cells.forEach(function (c) { if (c.cellIndex && heads[c.cellIndex]) c.dataset.label = heads[c.cellIndex]; });
  }

  function codeBlock(lang, code) {
    var wrap = el('div', 'md-pre');
    var head = el('div', 'md-pre-head');
    head.appendChild(el('span', 'md-lang', lang || 'код'));
    var copy = el('button', 'md-copy', 'Копировать'); copy.type = 'button';
    copy.addEventListener('click', function () {
      copyText(code).then(function () { copy.textContent = 'Скопировано'; setTimeout(function () { copy.textContent = 'Копировать'; }, 1500); });
    });
    var pre = el('pre'); var c = el('code', lang ? 'language-' + lang.toLowerCase() : '', code);
    // Плагин «SQL-песочница» (только в приложениях): кнопка «Запустить» под SQL-кодом
    var box = window.ViggoSqlBox, plugins = window.ViggoPlugins;
    if (box && plugins && plugins.enabled('sql') && box.isSql(lang) && code.trim()) {
      var run = el('button', 'md-run', 'Запустить'); run.type = 'button';
      var out = el('div', 'md-result'); out.hidden = true; out.setAttribute('aria-live', 'polite');
      run.addEventListener('click', function () {
        run.disabled = true; run.textContent = 'Выполняю…';
        box.run(code).then(function (r) {
          run.disabled = false; run.textContent = 'Запустить ещё раз';
          showResult(out, r, code);
        });
      });
      head.appendChild(run);
      head.appendChild(copy);
      pre.appendChild(c); wrap.appendChild(head); wrap.appendChild(pre); wrap.appendChild(out);
      return wrap;
    }
    head.appendChild(copy);
    pre.appendChild(c); wrap.appendChild(head); wrap.appendChild(pre);
    return wrap;
  }

  // Результат запроса из SQL-песочницы: таблица, число изменённых строк или ошибка
  function showResult(out, r, code) {
    out.textContent = ''; out.hidden = false;
    out.classList.toggle('is-error', !!r.error);
    if (r.error) { out.appendChild(el('p', 'md-result-note', r.error)); out.appendChild(askButton(code, r)); return; }
    r.results.forEach(function (res) {
      var scroll = el('div', 'md-table'), table = el('table'), thead = el('thead'), tr = el('tr');
      res.columns.forEach(function (col) { tr.appendChild(el('th', '', col)); });
      thead.appendChild(tr); table.appendChild(thead);
      var tbody = el('tbody');
      res.rows.forEach(function (row) {
        var rtr = el('tr');
        row.forEach(function (v) { rtr.appendChild(v === null ? el('td', 'md-null', 'NULL') : el('td', '', String(v))); });
        tbody.appendChild(rtr);
      });
      table.appendChild(tbody); scroll.appendChild(table); out.appendChild(scroll);
      var note = res.total === 0 ? 'Запрос ничего не вернул.'
        : res.total > res.rows.length ? 'Показаны первые ' + res.rows.length + ' строк из ' + res.total + '.'
        : 'Строк: ' + res.total + '.';
      out.appendChild(el('p', 'md-result-note', note));
    });
    if (!r.results.length) {
      out.appendChild(el('p', 'md-result-note', r.changed ? 'Готово. Изменено строк: ' + r.changed + '.' : 'Готово. Запрос ничего не вернул.'));
    }
    out.appendChild(askButton(code, r));
  }

  // «Спросить Viggo»: запрос и его результат (или ошибка) уходят в поле ввода, Viggo разберёт их в ответе
  function askButton(code, r) {
    var b = el('button', 'md-ask', r.error ? 'Спросить Viggo об ошибке' : 'Спросить Viggo о результате'); b.type = 'button';
    b.addEventListener('click', function () {
      document.dispatchEvent(new CustomEvent('viggo:ask', { detail: { text: askText(code, r) } }));
    });
    return b;
  }
  function askText(code, r) {
    var t = 'Я запустил в SQL-песочнице запрос:\n```sql\n' + code.trim() + '\n```\n';
    if (r.error) return t + 'Получил ошибку: ' + r.error + '\nОбъясни, в чём ошибка и как её исправить.';
    var parts = r.results.map(function (res) {
      var head = '| ' + res.columns.join(' | ') + ' |';
      var rows = res.rows.slice(0, 10).map(function (row) {
        return '| ' + row.map(function (v) { return v === null ? 'NULL' : String(v).replace(/\|/g, '/'); }).join(' | ') + ' |';
      });
      return [head, '|' + res.columns.map(function () { return ' --- '; }).join('|') + '|'].concat(rows).join('\n')
        + (res.total > rows.length ? '\n(всего строк: ' + res.total + ', показаны первые ' + rows.length + ')' : '');
    });
    if (!parts.length) parts = [r.changed ? 'Запрос изменил строк: ' + r.changed + '.' : 'Запрос ничего не вернул.'];
    return t + 'Результат:\n' + parts.join('\n\n') + '\nОбъясни результат: почему получилось именно так?';
  }

  // Модели иногда пишут формулы как \[ … \] и \( … \): приводим к $$…$$ и $…$, иначе видно сырой LaTeX.
  // Блок сворачиваем в одну строку и оставляем отступ — так формула внутри пункта списка остаётся в нём.
  function mathDelims(all) {
    return all.split(/(```[\s\S]*?(?:```|$))/).map(function (s, k) { return k % 2 ? s : fixMath(s); }).join('');
  }
  function fixMath(s) {
    return s
      .replace(/(^|\n)([ \t]*)\\\[([\s\S]+?)\\\]/g, function (_, nl, ind, body) {
        return nl + ind + '$$' + body.replace(/\s*\n\s*/g, ' ').trim() + '$$';
      })
      .replace(/\\\[([\s\S]+?)\\\]/g, function (_, body) { return '$$' + body.replace(/\s*\n\s*/g, ' ').trim() + '$$'; })
      .replace(/\\\(([^\n]+?)\\\)/g, function (_, body) { body = body.trim(); return /^[\d\s.,]+$/.test(body) ? body : '$' + body + '$'; })  // \(10\) — просто число: $10$ приняли бы за цену
      // Многострочный $$ … $$ (часто внутри пункта списка) — в одну строку с тем же отступом
      .replace(/(^|\n)([ \t]*)\$\$[ \t]*\n([\s\S]+?)\n[ \t]*\$\$/g, function (_, nl, ind, body) {
        return nl + ind + '$$' + body.replace(/\s*\n\s*/g, ' ').trim() + '$$';
      });
  }

  function render(target, text) {
    target.textContent = '';  // повторный вызов (печать по мере ответа) перерисовывает, а не дописывает
    var src = mathDelims(String(text || '').replace(/\r\n?/g, '\n').replace(/【[^】\n]{0,80}】/g, '')).split('\n');
    var i = 0, para = [];
    function flush() { if (para.length) { var p = el('p'); lines(p, para); target.appendChild(p); para = []; } }

    while (i < src.length) {
      var line = src[i], m;
      // Код
      if ((m = line.match(/^\s*(```|~~~)\s*([\w+#.-]*)\s*$/))) {
        flush(); var fence = m[1], lang = m[2], buf = []; i++;
        while (i < src.length && src[i].trim() !== fence) { buf.push(src[i]); i++; }
        i++; target.appendChild(codeBlock(lang, buf.join('\n'))); continue;
      }
      // Формула блоком
      if (line.trim().indexOf('$$') === 0) {
        flush(); var t = line.trim().slice(2), mb = [];
        if (t.slice(-2) === '$$' && t.length > 2) { mb.push(t.slice(0, -2)); i++; }
        else {
          if (t) mb.push(t); i++;
          while (i < src.length && src[i].trim().slice(-2) !== '$$') { mb.push(src[i]); i++; }
          if (i < src.length) { mb.push(src[i].trim().slice(0, -2)); i++; }
        }
        var d = el('div', 'md-math md-math-block'); d.dataset.math = mb.join('\n'); d.dataset.display = '1'; d.textContent = mb.join('\n');
        target.appendChild(d); continue;
      }
      // Пустая строка
      if (!line.trim()) { flush(); i++; continue; }
      // Заголовок
      if ((m = line.match(/^(#{1,4})\s+(.*)$/))) {
        flush(); var h = el('h' + Math.min(6, m[1].length + 2), 'md-h'); inline(h, m[2]); target.appendChild(h); i++; continue;
      }
      // Линия
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); target.appendChild(el('hr')); i++; continue; }
      // Цитата
      if (/^\s*>/.test(line)) {
        flush(); var q = el('blockquote'), qb = [];
        while (i < src.length && /^\s*>/.test(src[i])) { qb.push(src[i].replace(/^\s*>\s?/, '')); i++; }
        var qp = el('p'); lines(qp, qb); q.appendChild(qp); target.appendChild(q); continue;
      }
      // Таблица
      if (line.indexOf('|') !== -1 && i + 1 < src.length && /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(src[i + 1])) {
        flush(); var scroll = el('div', 'md-table'), table = el('table'), thead = el('thead'), tr = el('tr');
        splitRow(line).forEach(function (c) { var th = el('th'); cell(th, c); tr.appendChild(th); });
        thead.appendChild(tr); table.appendChild(thead); i += 2;
        var tbody = el('tbody');
        while (i < src.length && src[i].indexOf('|') !== -1 && src[i].trim()) {
          var r = el('tr'); splitRow(src[i]).forEach(function (c) { var td = el('td'); cell(td, c); r.appendChild(td); });
          tbody.appendChild(r); i++;
        }
        table.appendChild(tbody); markCards(scroll, table); scroll.appendChild(table); target.appendChild(scroll); continue;
      }
      // Списки
      if ((m = line.match(/^\s*([-*+•]|\d+[.)])\s+(.*)$/))) {
        flush(); var ordered = /\d/.test(m[1]), list = el(ordered ? 'ol' : 'ul');
        if (ordered) list.start = parseInt(m[1], 10) || 1;
        while (i < src.length && (m = src[i].match(/^\s*([-*+•]|\d+[.)])\s+(.*)$/)) && /\d/.test(m[1]) === ordered) {
          var li = el('li'); inline(li, m[2]); i++;
          // Продолжение пункта на следующих строках с отступом
          while (i < src.length && /^\s{2,}\S/.test(src[i]) && !/^\s*([-*+•]|\d+[.)])\s+/.test(src[i])) { li.appendChild(el('br')); inline(li, src[i].trim()); i++; }
          list.appendChild(li);
        }
        target.appendChild(list); continue;
      }
      para.push(line); i++;
    }
    flush();
    enhance(target);
  }

  // ---------- Подсветка и формулы: загружаем по требованию ----------
  var loaded = {};
  function load(name) {
    if (loaded[name]) return loaded[name];
    var cfg = document.getElementById('md-assets');
    if (!cfg) return Promise.reject(new Error('no assets'));
    loaded[name] = new Promise(function (resolve, reject) {
      if (name === 'katex') {
        var css = document.createElement('link'); css.rel = 'stylesheet'; css.href = cfg.dataset.katexCss; document.head.appendChild(css);
      }
      var s = document.createElement('script'); s.src = cfg.dataset[name === 'katex' ? 'katexJs' : 'hljsJs'];
      s.onload = resolve; s.onerror = reject; document.head.appendChild(s);
    });
    return loaded[name];
  }

  function enhance(root) {
    var codes = root.querySelectorAll('.md-pre code');
    if (codes.length) load('hljs').then(function () {
      codes.forEach(function (c) { if (window.hljs && !c.dataset.highlighted) { try { window.hljs.highlightElement(c); } catch (e) { /* оставим без подсветки */ } } });
    }).catch(function () {});
    var maths = root.querySelectorAll('[data-math]');
    if (maths.length) load('katex').then(function () {
      maths.forEach(function (m) {
        try { window.katex.render(m.dataset.math, m, { displayMode: m.dataset.display === '1', throwOnError: false, trust: false, strict: 'ignore' }); }
        catch (e) { /* формула останется текстом */ }
      });
    }).catch(function () {});
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    var ta = el('textarea'); ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } finally { ta.remove(); }
    return Promise.resolve();
  }

  window.ViggoMarkdown = { render: render, copyText: copyText };
})();
