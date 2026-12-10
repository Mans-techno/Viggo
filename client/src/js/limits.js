/* Лимиты ученика: проценты за 24 часа и за неделю, подсказка над полем ввода, карточка «лимит закончился». */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var last = null;

  function when(iso) {
    if (!iso) return '';
    var d = new Date(iso), now = new Date();
    var hm = d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
    var tomorrow = new Date(now); tomorrow.setDate(now.getDate() + 1);
    if (d.toDateString() === now.toDateString()) return 'сегодня в ' + hm;
    if (d.toDateString() === tomorrow.toDateString()) return 'завтра в ' + hm;
    return d.toLocaleDateString('ru-RU', { weekday: 'short', day: 'numeric', month: 'long' }) + ' в ' + hm;
  }

  function paint(box, w) {
    if (!box) return;
    var bar = box.querySelector('.limit-bar i');
    bar.style.width = w.percent + '%';
    box.classList.toggle('warn', w.percent >= 80 && w.percent < 100);
    box.classList.toggle('full', w.percent >= 100);
    box.querySelector('.limit-val').textContent = 'использовано ' + w.percent + '%';
    box.querySelector('.limit-note').textContent = w.percent > 0 && w.reset_at ? (w.percent >= 100 ? 'Снова можно спрашивать ' : 'Полностью обновится ') + when(w.reset_at) : 'Лимит полностью свободен';
  }

  function hint(s) {
    var h = $('limit-hint'); if (!h) return;
    if (!s || s.unlimited) { h.hidden = true; return; }
    var w = s.week.percent >= s.day.percent ? s.week : s.day, name = w === s.week ? 'недельного' : 'дневного';
    if (w.percent < 80) { h.hidden = true; return; }
    h.textContent = w.percent >= 100 ? 'Лимит закончился. Снова можно спрашивать ' + when(w.reset_at) + '.'
                                    : 'Использовано ' + w.percent + '% ' + name + ' лимита.';
    h.classList.toggle('full', w.percent >= 100);
    h.hidden = false;
  }

  function apply(s) {
    last = s;
    var unl = !!s.unlimited;
    if ($('lim-unl')) $('lim-unl').hidden = !unl;
    ['lim-day', 'lim-week'].forEach(function (id) { if ($(id)) $(id).hidden = unl; });
    if (!unl) { paint($('lim-day'), s.day); paint($('lim-week'), s.week); }
    var m = $('menu-limits');
    if (m) m.textContent = unl ? 'Без лимитов' : 'Сегодня использовано ' + s.day.percent + '%';
    hint(s);
  }

  function load() {
    if (!window.Viggo || !Viggo.hasSession()) return Promise.resolve(null);
    return Viggo.get('/api/usage/').then(function (r) { if (r.ok) apply(r.data); return r.ok ? r.data : null; });
  }

  // Карточка в чате вместо ошибки, когда лимит закончился
  function card(data) {
    var box = document.createElement('div'); box.className = 'limit-card';
    var h = document.createElement('b'); h.textContent = data.error || 'Лимит закончился';
    var p = document.createElement('p');
    p.textContent = 'Снова можно спрашивать ' + (when(data.reset_at) || 'чуть позже') + '. Лимит восстанавливается сам — ничего делать не нужно.';
    var a = document.createElement('a'); a.href = '#settings/limits'; a.className = 'btn btn-secondary btn-sm'; a.textContent = 'Мои лимиты';
    box.appendChild(h); box.appendChild(p); box.appendChild(a);
    if (data.usage) apply(data.usage);
    return box;
  }

  window.ViggoLimits = { load: load, card: card, last: function () { return last; } };
})();
