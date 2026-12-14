/* Настройки этого устройства: тема, размер текста, отправка по Enter, голосовые.
   Подключается в <head>, чтобы тема и размер текста применились до отрисовки. */
(function () {
  'use strict';
  var KEY = 'viggo:prefs';
  var DEFAULTS = { enterSend: true, suggestions: true, voiceLang: 'auto', voiceAutoSend: false, textSize: 'm', lessMotion: false, reminderOn: false, reminderHour: '18', plugins: {} };
  var data = {};
  try { data = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { data = {}; }
  var root = document.documentElement;
  var dark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;

  function theme() { try { return localStorage.getItem('viggo-theme') || 'dark'; } catch (e) { return 'dark'; } }
  function applyTheme() {
    var t = theme();
    var light = t === 'light' || (t === 'system' && dark && dark.matches);
    if (light) root.dataset.theme = 'light'; else delete root.dataset.theme;
  }
  function apply() {
    root.dataset.text = get('textSize');
    if (get('lessMotion')) root.dataset.motion = 'less'; else delete root.dataset.motion;
    applyTheme();
  }
  function get(k) { return Object.prototype.hasOwnProperty.call(data, k) ? data[k] : DEFAULTS[k]; }
  function set(k, v) {
    data[k] = v;
    try { localStorage.setItem(KEY, JSON.stringify(data)); } catch (e) { /* хранилище недоступно */ }
    apply();
  }
  function setTheme(t) {
    try { localStorage.setItem('viggo-theme', t); } catch (e) { /* хранилище недоступно */ }
    applyTheme();
  }
  if (dark && dark.addEventListener) dark.addEventListener('change', applyTheme);
  apply();
  window.ViggoPrefs = { get: get, set: set, theme: theme, setTheme: setTheme };
})();
