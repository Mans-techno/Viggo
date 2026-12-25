/* Новогодний снег: падает на фоне и понемногу ложится на поле ввода.
   В открытом диалоге снега нет, чтобы не мешал читать; на новом диалоге он снова идёт.
   Со снегом можно играть: курсор или палец разгоняет снежинки и смахивает сугроб,
   нажатие на пустое место подбрасывает горсть снега.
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
  var powder = [], hand = null;   // снежная пыль и движение курсора/пальца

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
      sway: 6 + Math.random() * 12, phase: Math.random() * 6.28, ix: 0, iy: 0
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

  // ---------- Игра со снегом ----------
  function puff(x, y, vx, vy) {
    if (powder.length < 140) powder.push({ x: x, y: y, vx: vx, vy: vy, r: .8 + Math.random() * 1.5, life: 1 });
  }

  function clamp(v, m) { return Math.max(-m, Math.min(m, v)); }

  function move(x, y) {
    if (!raf || off) return;
    var t = performance.now(), prev = hand;
    if (!prev || t - prev.t > 120) { hand = { x: x, y: y, vx: 0, vy: 0, t: t }; return; }
    var dt = Math.max(8, t - prev.t) / 1000;
    hand = { x: x, y: y, vx: clamp((x - prev.x) / dt, 900), vy: clamp((y - prev.y) / dt, 900), t: t };
    sweep(prev, hand);
  }

  // Рука прошла по сугробу: снег слетает, потом нападает новый
  function sweep(a, b) {
    var l = ledge();
    if (!l || Math.max(a.y, b.y) < l.top - 16 || Math.min(a.y, b.y) > l.top + 8) return;
    var from = Math.min(a.x, b.x) - l.left - 14, to = Math.max(a.x, b.x) - l.left + 14;
    for (var i = Math.max(0, Math.ceil(from / STEP)); i <= Math.min(pile.length - 1, Math.floor(to / STEP)); i++) {
      if (pile[i] < .4) continue;
      var x = i * STEP;
      if (Math.random() < pile[i] / 9) {
        puff(l.left + x, edgeY(l, x) - pile[i], b.vx * .25 + (Math.random() - .5) * 90, -40 - Math.random() * 110);
      }
      pile[i] *= .25;
    }
  }

  function burst(x, y) {
    if (!raf || off) return;
    for (var i = 0; i < 18; i++) {
      var a = Math.random() * 6.2832, v = 40 + Math.random() * 130;
      puff(x, y, Math.cos(a) * v, Math.sin(a) * v - 60);
    }
  }

  // Снежинки рядом с рукой уносит в сторону движения
  function blow(f, dt) {
    if (hand) {
      var dx = f.x - hand.x, dy = f.y - hand.y, d = Math.sqrt(dx * dx + dy * dy);
      if (d < 110) {
        var k = 1 - d / 110;
        f.ix = clamp(f.ix + (hand.vx * 1.6 + dx / (d + 1) * 260) * k * dt, 260);
        f.iy = clamp(f.iy + (hand.vy * 1.6 + dy / (d + 1) * 260) * k * dt, 260);
      }
    }
    var slow = Math.exp(-1.8 * dt);
    f.ix *= slow; f.iy *= slow;
  }

  function drawPowder(dt, rgb, alpha) {
    var keep = [];
    for (var i = 0; i < powder.length; i++) {
      var p = powder[i];
      p.life -= dt * .8;
      if (p.life <= 0) continue;
      p.vx *= Math.exp(-1.5 * dt); p.vy += 170 * dt;
      p.x += p.vx * dt; p.y += p.vy * dt;
      ctx.fillStyle = 'rgba(' + rgb + ',' + (alpha * Math.min(1, p.life * 1.6)).toFixed(2) + ')';
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.2832); ctx.fill();
      keep.push(p);
    }
    powder = keep;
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
        blow(f, dt);
        var before = f.y;
        f.y += (f.v + f.iy) * dt; f.phase += dt * .9; f.x += (Math.cos(f.phase) * f.sway + f.ix) * dt;
        if (l) {
          x = f.x - l.left;
          if (x >= 0 && x <= l.width) {
            var top = edgeY(l, x) - (pile[Math.round(x / STEP)] || 0);
            if (f.y >= top && before <= top + 4) { land(x, f.r); flakes[i] = make(false); continue; }
          }
        }
        if (f.y > height + 6 || f.x < -30 || f.x > width + 30) flakes[i] = make(false);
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
      drawPowder(dt, rgb, light ? .8 : .85);
      if (hand && performance.now() - hand.t > 120) hand = null;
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
    if (off) offTimer = setTimeout(function () { cancelAnimationFrame(raf); raf = 0; pile = []; powder = []; ctx.clearRect(0, 0, width, height); }, 700);
    else start();
  }

  function start() {
    cancelAnimationFrame(raf); raf = 0;
    if (document.hidden || off) return;
    if (still()) { draw(0); return; }
    last = performance.now();
    raf = requestAnimationFrame(tick);
  }

  // Только слушаем: клики, ввод и прокрутка работают как обычно
  window.addEventListener('pointermove', function (e) { if (e.pointerType !== 'touch') move(e.clientX, e.clientY); }, { passive: true });
  window.addEventListener('touchmove', function (e) { var t = e.touches[0]; if (t) move(t.clientX, t.clientY); }, { passive: true });
  window.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('a, button, input, textarea, select, label, summary, dialog, form, .side, .panel, .scrim')) return;
    burst(e.clientX, e.clientY);
  });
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
