/* Задача дня на Android: раз в день телефон сам показывает уведомление.
   Здесь только настройки: включено ли, во сколько и какой текст показать (тема, где ученик ошибался).
   Текст берём с сервера при каждом открытии приложения и при уходе в фон. Токены телефону не передаём.
   В Windows и на сайте моста ViggoAndroid нет — карточка в настройках скрыта, ничего не происходит. */
(function () {
  'use strict';

  var A = window.ViggoAndroid;
  var Prefs = window.ViggoPrefs;
  var $ = function (id) { return document.getElementById(id); };

  function tz() { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { return ''; } }
  function hour() { return parseInt(Prefs.get('reminderHour'), 10) || 18; }

  function send() {
    if (!Viggo.hasSession()) return;
    // Настройку сохраняем сразу, текст — когда ответит сервер (без сети остаётся прошлый)
    A.setReminder(!!Prefs.get('reminderOn'), hour(), '', '');
    Viggo.get('/api/daily/?tz=' + encodeURIComponent(tz())).then(function (r) {
      if (!r.ok) return;
      A.setReminder(!!Prefs.get('reminderOn'), hour(), r.data.title || '', r.data.text || '');
      if (r.data.studied_today) A.studiedToday();
    });
  }
  // Профиль приходит несколько раз подряд — отправляем один раз
  var timer = null;
  function sync() {
    if (!A) return;
    clearTimeout(timer);
    timer = setTimeout(send, 300);
  }

  function markCard() {
    if (!A) return;
    var on = !!Prefs.get('reminderOn');
    $('reminder-time').hidden = !on;
    $('reminder-blocked').hidden = !on || A.notificationsAllowed();
  }

  if (!A) return;
  // Нет входа (вышел или удалил аккаунт) — напоминаний нет
  if (Viggo.hasSession()) sync(); else A.clearReminder();

  $('reminder-card').hidden = false;
  markCard();
  $('reminder-on').addEventListener('change', function () {
    if (this.checked) A.askNotifications();
    markCard(); sync();
  });
  document.querySelector('[data-pref-group="reminderHour"]').addEventListener('click', function (e) {
    if (e.target.closest('button')) sync();
  });
  $('reminder-allow').addEventListener('click', function () { A.askNotifications(); });

  addEventListener('viggo:user', sync);
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { if (A) send(); } else markCard();  // вернулись из настроек телефона — обновляем подсказку
  });
  Viggo.onSessionEnd(function () { A.clearReminder(); });
})();
