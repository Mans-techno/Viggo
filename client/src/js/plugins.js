/* Плагины Viggo: инструменты внутри приложения, которые дополняют чат. Экрана с переключателями в настройках нет; ранее сделанный выбор сохраняется.
   SQL-песочница работает в приложении, «Поиск в интернете» и «Вычисления» — инструменты модели на сервере. Новый плагин: добавить запись в LIST и его код отдельным файлом.
   Выбор хранится на устройстве (ViggoPrefs). Список включённых уходит на сервер с каждым вопросом,
   чтобы модель знала, чем ученик может пользоваться (например, писала SQL для учебной базы). */
(function () {
  'use strict';

  var LIST = [
    {
      id: 'sql',
      name: 'SQL-песочница',
      about: 'Под каждым SQL-запросом в ответе — кнопка «Запустить». Запрос выполняется прямо в приложении на учебной базе, без интернета.',
      on: true  // по умолчанию включён
    },
    {
      id: 'web',
      name: 'Поиск в интернете',
      about: 'Viggo ищет свежую информацию в интернете — новости, даты, новые версии программ — и даёт ссылки на источники. Ответ с поиском приходит чуть дольше.',
      on: false
    },
    {
      id: 'code',
      name: 'Вычисления',
      about: 'Viggo сам запускает Python-код: точно считает, проверяет решения и код, строит таблицы значений. Меньше ошибок в математике.',
      on: false
    }
  ];

  function state() {
    var s = window.ViggoPrefs ? window.ViggoPrefs.get('plugins') : null;
    return s && typeof s === 'object' ? s : {};
  }
  function find(id) { return LIST.filter(function (p) { return p.id === id; })[0]; }
  function enabled(id) {
    var p = find(id); if (!p) return false;
    var s = state();
    return Object.prototype.hasOwnProperty.call(s, id) ? !!s[id] : p.on;
  }
  function set(id, on) {
    var s = {}, cur = state();
    Object.keys(cur).forEach(function (k) { s[k] = cur[k]; });
    s[id] = !!on;
    if (window.ViggoPrefs) window.ViggoPrefs.set('plugins', s);
  }
  function active() { return LIST.filter(function (p) { return enabled(p.id); }).map(function (p) { return p.id; }); }

  window.ViggoPlugins = { list: LIST, enabled: enabled, set: set, active: active };
})();
