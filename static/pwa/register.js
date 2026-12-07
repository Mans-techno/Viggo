/* Регистрирует service worker, чтобы сайт ставился как приложение */
if ('serviceWorker' in navigator) {
  addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
}
