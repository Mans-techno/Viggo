/* Страница после входа через Google: открывается в браузере, а сам вход получает приложение */
(function () {
  // В адресе остались одноразовые коды входа — убираем их из строки и истории
  try { history.replaceState(null, '', location.pathname); } catch (e) {}

  var left = false;
  window.addEventListener('blur', function () { left = true; });
  document.addEventListener('visibilitychange', function () { if (document.hidden) left = true; });
  document.getElementById('back').addEventListener('click', function () {
    left = false;
    setTimeout(function () {
      // Браузер никуда не переключился: в старых версиях для Windows ссылка viggo:// не работает
      if (left) return;
      document.getElementById('hint').hidden = true;
      document.getElementById('hint-manual').hidden = false;
    }, 1800);
  });
})();
