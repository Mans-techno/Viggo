/* Viggo Design System — поведение компонентов без фреймворков.
   Подключается на всех новых страницах. Всё работает с клавиатуры. */
(function () {
  'use strict';

  // Подписи на языке страницы (<html lang>); приложение всегда на русском
  var WORDS = {
    ru: { close: 'Закрыть уведомление', menuOpen: 'Открыть меню', menuClose: 'Закрыть меню' },
    en: { close: 'Close notification', menuOpen: 'Open menu', menuClose: 'Close menu' },
    tg: { close: 'Пӯшидани огоҳинома', menuOpen: 'Кушодани меню', menuClose: 'Пӯшидани меню' }
  };
  var W = WORDS[document.documentElement.lang] || WORDS.ru;

  // ---------- Уведомления ----------
  var ICON_CLOSE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  function toast(text, kind, ms) {
    var box = document.getElementById('toasts');
    if (!box) { box = document.createElement('div'); box.id = 'toasts'; box.className = 'toasts'; box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'polite'); document.body.appendChild(box); }
    var t = document.createElement('div'); t.className = 'toast'; t.dataset.kind = kind || 'info';
    var s = document.createElement('span'); s.className = 'toast-text'; s.textContent = text;
    var b = document.createElement('button'); b.type = 'button'; b.className = 'icon-btn'; b.setAttribute('aria-label', W.close); b.innerHTML = ICON_CLOSE;
    t.appendChild(s); t.appendChild(b); box.appendChild(t);
    function close() { if (t.classList.contains('is-leaving')) return; t.classList.add('is-leaving'); setTimeout(function () { t.remove(); }, 220); }
    b.addEventListener('click', close);
    var timer = setTimeout(close, ms || (kind === 'error' ? 6000 : 3800));
    t.addEventListener('mouseenter', function () { clearTimeout(timer); });
    t.addEventListener('mouseleave', function () { timer = setTimeout(close, 2000); });
    return close;
  }

  // ---------- Модальные окна (нативный <dialog>: фокус и Esc работают сами) ----------
  function initModal(dlg) {
    if (dlg.dataset.ready) return; dlg.dataset.ready = '1';
    var opener = null;
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
    dlg.querySelectorAll('[data-close]').forEach(function (b) { b.addEventListener('click', function () { dlg.close(); }); });
    dlg.addEventListener('close', function () { if (opener && opener.focus) opener.focus(); });
    dlg.openFrom = function (el) { opener = el || document.activeElement; dlg.showModal(); };
  }
  function openModal(id, from) { var d = document.getElementById(id); if (!d) return; initModal(d); d.openFrom(from); }

  // ---------- Подсказки: data-tooltip="текст" ----------
  var tip = null;
  function showTip(el) {
    hideTip(); var text = el.getAttribute('data-tooltip'); if (!text) return;
    tip = document.createElement('div'); tip.className = 'tooltip'; tip.setAttribute('role', 'tooltip'); tip.id = 'vg-tooltip'; tip.textContent = text;
    document.body.appendChild(tip); el.setAttribute('aria-describedby', 'vg-tooltip');
    var r = el.getBoundingClientRect(), tr = tip.getBoundingClientRect();
    var top = r.top - tr.height - 8; if (top < 8) top = r.bottom + 8;
    var left = Math.min(Math.max(8, r.left + r.width / 2 - tr.width / 2), innerWidth - tr.width - 8);
    tip.style.top = top + 'px'; tip.style.left = left + 'px';
  }
  function hideTip() { if (tip) { tip.remove(); tip = null; } document.querySelectorAll('[aria-describedby="vg-tooltip"]').forEach(function (e) { e.removeAttribute('aria-describedby'); }); }
  function initTooltips(root) {
    (root || document).querySelectorAll('[data-tooltip]').forEach(function (el) {
      if (el.dataset.tipReady) return; el.dataset.tipReady = '1';
      el.addEventListener('mouseenter', function () { if (matchMedia('(hover: hover)').matches) showTip(el); });  // на телефоне подсказка оставалась висеть
      el.addEventListener('focus', function () { if (el.matches(':focus-visible')) showTip(el); });
      ['mouseleave', 'blur', 'click'].forEach(function (ev) { el.addEventListener(ev, hideTip); });
    });
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') hideTip(); });
  addEventListener('scroll', hideTip, { passive: true });

  // ---------- Выпадающий список ----------
  // <div class="dropdown" data-dropdown><button class="select-btn" aria-haspopup="listbox">…</button>
  //   <ul class="menu" role="listbox" hidden><li role="option" data-value="x">…</li></ul>
  //   <input type="hidden" name="…"></div>
  function initDropdown(dd) {
    if (dd.dataset.ready) return; dd.dataset.ready = '1';
    var btn = dd.querySelector('.select-btn'), menu = dd.querySelector('.menu'), input = dd.querySelector('input[type=hidden]');
    var label = btn.querySelector('[data-label]') || btn;
    var opts = Array.prototype.slice.call(menu.querySelectorAll('[role=option]'));
    var idx = -1;
    menu.id = menu.id || 'menu-' + Math.random().toString(36).slice(2, 8);
    btn.setAttribute('aria-controls', menu.id); btn.setAttribute('aria-expanded', 'false');
    opts.forEach(function (o, i) { o.id = o.id || menu.id + '-' + i; o.tabIndex = -1; });

    function enabled() { return opts.filter(function (o) { return o.getAttribute('aria-disabled') !== 'true'; }); }
    function mark(i) {
      opts.forEach(function (o) { o.classList.remove('is-active'); });
      idx = i; if (opts[i]) { opts[i].classList.add('is-active'); menu.setAttribute('aria-activedescendant', opts[i].id); opts[i].scrollIntoView({ block: 'nearest' }); }
    }
    function open() {
      if (btn.disabled) return; menu.hidden = false; btn.setAttribute('aria-expanded', 'true');
      var sel = opts.findIndex(function (o) { return o.getAttribute('aria-selected') === 'true'; });
      mark(sel >= 0 ? sel : opts.indexOf(enabled()[0])); menu.tabIndex = -1; menu.focus();
    }
    function close(focusBtn) { menu.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (focusBtn) btn.focus(); }
    function choose(o) {
      if (!o || o.getAttribute('aria-disabled') === 'true') return;
      opts.forEach(function (x) { x.setAttribute('aria-selected', String(x === o)); });
      label.textContent = o.textContent.trim(); if (input) input.value = o.dataset.value;
      dd.dispatchEvent(new CustomEvent('change', { detail: { value: o.dataset.value } }));
      close(true);
    }
    function move(d) {
      var en = enabled(); if (!en.length) return;
      var cur = en.indexOf(opts[idx]); var next = en[(cur + d + en.length) % en.length]; mark(opts.indexOf(next));
    }
    btn.addEventListener('click', function () { menu.hidden ? open() : close(true); });
    btn.addEventListener('keydown', function (e) { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); open(); } });
    menu.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
      else if (e.key === 'Home') { e.preventDefault(); mark(opts.indexOf(enabled()[0])); }
      else if (e.key === 'End') { e.preventDefault(); var en = enabled(); mark(opts.indexOf(en[en.length - 1])); }
      else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(opts[idx]); }
      else if (e.key === 'Escape' || e.key === 'Tab') { close(e.key === 'Escape'); }
    });
    opts.forEach(function (o) {
      o.addEventListener('click', function () { choose(o); });
      o.addEventListener('mousemove', function () { if (o.getAttribute('aria-disabled') !== 'true') mark(opts.indexOf(o)); });
    });
    document.addEventListener('click', function (e) { if (!dd.contains(e.target) && !menu.hidden) close(false); });
  }

  // ---------- Вкладки ----------
  function initTabs(list) {
    if (list.dataset.ready) return; list.dataset.ready = '1';
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role=tab]'));
    function select(t, focus) {
      tabs.forEach(function (x) {
        var on = x === t; x.setAttribute('aria-selected', String(on)); x.tabIndex = on ? 0 : -1;
        var p = document.getElementById(x.getAttribute('aria-controls')); if (p) p.hidden = !on;
      });
      if (focus) t.focus();
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(t); });
      t.addEventListener('keydown', function (e) {
        var d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return;
        e.preventDefault(); select(tabs[(i + d + tabs.length) % tabs.length], true);
      });
    });
  }

  // ---------- Навигация: фон при прокрутке и мобильное меню ----------
  function initNav(nav) {
    if (nav.dataset.ready) return; nav.dataset.ready = '1';
    function onScroll() { nav.classList.toggle('is-scrolled', scrollY > 8); }
    onScroll(); addEventListener('scroll', onScroll, { passive: true });
    var toggle = nav.querySelector('.nav-toggle'), drawer = document.getElementById(toggle && toggle.getAttribute('aria-controls'));
    if (!toggle || !drawer) return;
    function set(open) {
      toggle.setAttribute('aria-expanded', String(open)); drawer.hidden = !open;
      toggle.setAttribute('aria-label', open ? W.menuClose : W.menuOpen);
      nav.classList.toggle('is-scrolled', open || scrollY > 8);
    }
    toggle.addEventListener('click', function () { set(drawer.hidden); });
    drawer.addEventListener('click', function (e) { if (e.target.closest('a')) set(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !drawer.hidden) { set(false); toggle.focus(); } });
  }

  // ---------- Тема ----------
  function setTheme(t) {
    if (t === 'light') document.documentElement.dataset.theme = 'light'; else delete document.documentElement.dataset.theme;
    try { localStorage.setItem('viggo-theme', t); } catch (e) { /* хранилище недоступно — тема не запомнится */ }
  }

  // ---------- Состояние загрузки кнопки ----------
  function busy(btn, on) { btn.setAttribute('aria-busy', String(!!on)); btn.disabled = !!on; }

  function init(root) {
    root = root || document;
    root.querySelectorAll('dialog.modal').forEach(initModal);
    root.querySelectorAll('[data-dropdown]').forEach(initDropdown);
    root.querySelectorAll('[role=tablist]').forEach(initTabs);
    root.querySelectorAll('.nav').forEach(initNav);
    initTooltips(root);
    // Значение прогресса берём из aria-valuenow: CSP запрещает inline-стили в HTML
    root.querySelectorAll('.progress[aria-valuenow]').forEach(function (p) { p.style.setProperty('--value', p.getAttribute('aria-valuenow')); });
    root.querySelectorAll('[data-open-modal]').forEach(function (b) {
      if (b.dataset.ready) return; b.dataset.ready = '1';
      b.addEventListener('click', function () { openModal(b.getAttribute('data-open-modal'), b); });
    });
  }

  window.ViggoUI = { toast: toast, openModal: openModal, busy: busy, setTheme: setTheme, init: init };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { init(); }); else init();
})();
