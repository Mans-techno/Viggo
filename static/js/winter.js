/* Новогодний снег: падает на фоне и понемногу ложится на поле ввода.
   В открытом диалоге снега нет, чтобы не мешал читать; на новом диалоге он снова идёт.
   Работает сам с 15 декабря по 15 января. Когда движение отключено
   (в системе или в «Внешнем виде»), снег не падает — остаётся только сугроб. */
(function () {
  'use strict';
  var now = new Date(), month = now.getMonth(), day = now.getDate();
  if (!((month === 11 && day >= 15) || (month === 0 && day <= 15))) return;

  var root = document.documentElement;
  var canvas = document.createElement('canvas');
  var ctx = canvas.getContext('2d');
  if (!ctx) return;
  canvas.className = 'winter-snow';
  canvas.setAttribute('aria-hidden', 'true');
  document.body.appendChild(canvas);

  var STEP = 3;            // ширина столбика сугроба, px
  var FRAME = 1000 / 30;   // 30 кадров в секунду: бережём батарею
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  var box = document.getElementById('composer');
  var area = document.getElementById('main');
  var thread = document.getElementById('thread');
  var width = 0, height = 0, flakes = [], pile = [], raf = 0, last = 0, off = false, offTimer = 0;

  function still() { return calm.matches || root.dataset.motion === 'less'; }

  // На экране чат, и в нём уже есть переписка (не приветствие)
  function talking() {
    return !!(thread && box && box.offsetWidth && !thread.querySelector('.welcome, .onboard'));
  }

  // Предел сугроба: неровный, к краям сходит на нет
  function limit(i, n) {
    var x = i * STEP, edge = Math.min(1, Math.min(i, n - 1 - i) * STEP / 46);
    return (6.5 + 1.8 * Math.sin(x / 47) + 1.3 * Math.sin(x / 19 + 2)) * Math.sin(edge * Math.PI / 2);
  }

  function resize() {
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth; height = window.innerHeight;
    canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var count = Math.max(28, Math.min(90, Math.round(width * height / 16000)));
    while (flakes.length < count) flakes.push(make(true));
    flakes.length = count;
  }

  function make(anywhere) {
    var near = Math.random();
    var r = area && area.offsetWidth ? area.getBoundingClientRect() : { left: 0, width: width };
    return {
      x: r.left + Math.random() * r.width, y: anywhere ? Math.random() * height : -6,
      r: 0.8 + near * 1.9, v: 26 + near * 44, a: near < .4 ? 0 : near < .75 ? 1 : 2,
      sway: 6 + Math.random() * 12, phase: Math.random() * 6.28
    };
  }

  // Где сейчас поле ввода; скрытое поле не учитываем
  function ledge() {
    if (!box || !box.offsetWidth) return null;
    var r = box.getBoundingClientRect(), n = Math.floor(r.width / STEP) + 1;
    if (pile.length !== n) {
      var old = pile, next = [];
      for (var i = 0; i < n; i++) next.push(old.length ? Math.min(old[Math.floor(i * old.length / n)], limit(i, n)) : 0);
      pile = next;
    }
    return { left: r.left, top: r.top, width: r.width, radius: Math.min(26, r.height / 2) };
  }

  // Верхний край поля с учётом скруглённых углов
  function edgeY(l, x) {
    var d = Math.min(x, l.width - x);
    if (d >= l.radius) return l.top;
    var k = l.radius - Math.max(0, d);
    return l.top + l.radius - Math.sqrt(l.radius * l.radius - k * k);
  }

  function land(x, r) {
    var c = Math.round(x / STEP), n = pile.length;
    for (var i = Math.max(0, c - 6); i <= Math.min(n - 1, c + 6); i++) {
      pile[i] = Math.min(limit(i, n), pile[i] + r * .42 * Math.exp(-(i - c) * (i - c) / 9));
    }
  }

  function drawPile(l) {
    var n = pile.length, i, x;
    ctx.beginPath();
    for (i = 0; i < n; i++) { x = i * STEP; ctx.lineTo(l.left + x, edgeY(l, x) - pile[i]); }
    for (i = n - 1; i >= 0; i--) { x = i * STEP; ctx.lineTo(l.left + x, edgeY(l, x) + 1.5); }
    ctx.closePath();
    ctx.fill();
  }

  function draw(dt) {
    var light = root.dataset.theme === 'light';
    var rgb = light ? '148,170,196' : '236,244,250';
    var alpha = light ? [.4, .55, .75] : [.22, .4, .62];
    var l = ledge(), moving = dt > 0, i, f, x;
    ctx.clearRect(0, 0, width, height);
    if (moving) {
      for (i = 0; i < flakes.length; i++) {
        f = flakes[i];
        f.y += f.v * dt; f.phase += dt * .9; f.x += Math.cos(f.phase) * f.sway * dt;
        if (l) {
          x = f.x - l.left;
          if (x >= 0 && x <= l.width) {
            var top = edgeY(l, x) - (pile[Math.round(x / STEP)] || 0);
            if (f.y >= top && f.y - f.v * dt <= top + 4) { land(x, f.r); flakes[i] = make(false); continue; }
          }
        }
        if (f.y > height + 6) flakes[i] = make(false);
      }
      for (var layer = 0; layer < 3; layer++) {
        ctx.fillStyle = 'rgba(' + rgb + ',' + alpha[layer] + ')';
        ctx.beginPath();
        for (i = 0; i < flakes.length; i++) {
          f = flakes[i];
          if (f.a === layer) { ctx.moveTo(f.x + f.r, f.y); ctx.arc(f.x, f.y, f.r, 0, 6.2832); }
        }
        ctx.fill();
      }
    }
    if (l) {
      if (!moving) for (i = 0; i < pile.length; i++) pile[i] = limit(i, pile.length) * .8;
      ctx.fillStyle = light ? 'rgb(203,217,233)' : 'rgba(' + rgb + ',.92)';
      drawPile(l);
    }
  }

  function tick(t) {
    raf = requestAnimationFrame(tick);
    if (t - last < FRAME - 2) return;
    var dt = Math.min(.06, (t - last) / 1000);
    last = t;
    draw(dt);
  }

  // Диалог начался — снег плавно гаснет и останавливается; новый диалог — идёт заново
  function sync() {
    var hide = talking();
    if (hide === off) { if (!raf && !off) start(); return; }
    off = hide;
    canvas.classList.toggle('is-off', off);
    clearTimeout(offTimer);
    if (off) offTimer = setTimeout(function () { cancelAnimationFrame(raf); raf = 0; pile = []; ctx.clearRect(0, 0, width, height); }, 700);
    else start();
  }

  function start() {
    cancelAnimationFrame(raf); raf = 0;
    if (document.hidden || off) return;
    if (still()) { draw(0); return; }
    last = performance.now();
    raf = requestAnimationFrame(tick);
  }

  window.addEventListener('resize', function () { resize(); if (!raf) start(); });
  document.addEventListener('visibilitychange', start);
  if (calm.addEventListener) calm.addEventListener('change', start);
  new MutationObserver(start).observe(root, { attributes: true, attributeFilter: ['data-motion', 'data-theme'] });
  // Без анимации сугроб перерисовываем, только когда поле ввода меняет размер или место
  if (box && window.ResizeObserver) {
    var watch = new ResizeObserver(sync);
    watch.observe(box); if (area) watch.observe(area);
  }
  if (thread) new MutationObserver(sync).observe(thread, { childList: true });
  resize();
  off = talking();
  canvas.classList.toggle('is-off', off);
  start();
})();
