/* Демонстрация состояний на служебной странице /ui/ */
(function () {
  'use strict';
  document.querySelectorAll('[data-toast]').forEach(function (b) {
    var texts = { success: 'Настройки сохранены', error: 'Не удалось сохранить: нет связи с сервером', info: 'Viggo запомнил: изучаешь Python' };
    b.addEventListener('click', function () { ViggoUI.toast(texts[b.dataset.toast], b.dataset.toast); });
  });
  document.querySelectorAll('[data-demo-busy]').forEach(function (b) {
    b.addEventListener('click', function () { ViggoUI.busy(b, true); setTimeout(function () { ViggoUI.busy(b, false); }, 1600); });
  });
  document.querySelectorAll('[data-toggle-press]').forEach(function (b) {
    b.addEventListener('click', function () { b.setAttribute('aria-pressed', String(b.getAttribute('aria-pressed') !== 'true')); });
  });
  document.querySelectorAll('[data-show-pass]').forEach(function (b) {
    var input = b.parentElement.querySelector('input');
    b.addEventListener('click', function () {
      var show = input.type === 'password'; input.type = show ? 'text' : 'password';
      b.setAttribute('aria-label', show ? 'Скрыть пароль' : 'Показать пароль');
    });
  });
  var t = document.getElementById('theme-toggle');
  t.addEventListener('click', function () { ViggoUI.setTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'); });
})();
