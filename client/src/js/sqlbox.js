/* Плагин «SQL-песочница»: запросы из ответа Viggo выполняются прямо в приложении.
   База — SQLite в памяти (sql.js, WebAssembly), учебные таблицы ниже. Сервер и модель не нужны.
   Изменения (INSERT, UPDATE, DELETE) живут до перезапуска приложения или до «Сбросить базу».
   Таблицы нарочно не совпадают с экзаменом модели (training/exam.jsonl), чтобы не портить замер. */
(function () {
  'use strict';

  var SEED = "CREATE TABLE departments(id INTEGER PRIMARY KEY, name TEXT, city TEXT);\nINSERT INTO departments VALUES (1,'Разработка','Душанбе'),(2,'Продажи','Худжанд'),(3,'Дизайн','Душанбе'),(4,'Поддержка','Бохтар');\nCREATE TABLE employees(id INTEGER PRIMARY KEY, name TEXT, department_id INTEGER, position TEXT, salary INTEGER, hired TEXT);\nINSERT INTO employees VALUES (1,'Акбар',1,'Разработчик',9000,'2022-03-01'),(2,'Гулнора',1,'Тимлид',14000,'2019-09-15'),(3,'Сухроб',2,'Менеджер',7000,'2023-01-10'),(4,'Лола',3,'Дизайнер',8000,'2021-06-20'),(5,'Бахром',1,'Стажёр',3000,'2025-10-01'),(6,'Муниса',2,'Менеджер',7500,'2020-11-05'),(7,'Комрон',NULL,'Аналитик',8500,'2024-02-12'),(8,'Нилуфар',4,'Оператор',4500,'2023-07-30'),(9,'Икром',3,'Дизайнер',9500,'2018-04-18'),(10,'Ситора',1,'Разработчик',10000,'2021-12-01');\nCREATE TABLE projects(id INTEGER PRIMARY KEY, title TEXT, budget INTEGER, start_date TEXT);\nINSERT INTO projects VALUES (1,'Мобильное приложение',50000,'2026-01-15'),(2,'Новый сайт',20000,'2026-03-01'),(3,'CRM для продаж',35000,'2025-11-10'),(4,'Чат-бот поддержки',15000,'2026-06-01');\nCREATE TABLE assignments(employee_id INTEGER, project_id INTEGER, hours INTEGER);\nINSERT INTO assignments VALUES (1,1,120),(2,1,60),(10,1,140),(4,2,80),(9,2,40),(1,3,30),(3,3,50),(6,3,45),(8,4,70),(5,4,90),(10,4,20);\nCREATE TABLE movies(id INTEGER PRIMARY KEY, title TEXT, year INTEGER, genre TEXT, rating REAL, minutes INTEGER);\nINSERT INTO movies VALUES (1,'Тайна горного озера',2019,'Детектив',7.8,112),(2,'Космический рейс',2023,'Фантастика',8.4,135),(3,'Летние каникулы',2015,'Комедия',6.9,95),(4,'Последний поезд',2021,'Драма',8.1,128),(5,'Робот и мальчик',2024,'Мультфильм',7.5,88),(6,'Город без света',2018,'Фантастика',6.4,104),(7,'Шахматист',2020,'Драма',8.7,121),(8,'Смешные соседи',2022,'Комедия',5.9,90);\nCREATE TABLE tickets(id INTEGER PRIMARY KEY, movie_id INTEGER, sold_on TEXT, price INTEGER, seats INTEGER);\nINSERT INTO tickets VALUES (1,2,'2026-12-01',40,3),(2,2,'2026-12-02',40,5),(3,7,'2026-12-01',35,2),(4,5,'2026-12-03',25,4),(5,1,'2026-12-03',30,1),(6,4,'2026-12-04',35,2),(7,2,'2026-12-05',45,6),(8,3,'2026-12-05',20,2),(9,5,'2026-12-06',25,3),(10,7,'2026-12-06',35,4);";

  // Схема для экрана «Плагины» и для подсказки модели (держать в согласии с SEED)
  var TABLES = [
    { name: 'departments', about: 'отделы компании', cols: 'id, name, city' },
    { name: 'employees', about: 'сотрудники', cols: 'id, name, department_id, position, salary, hired' },
    { name: 'projects', about: 'проекты', cols: 'id, title, budget, start_date' },
    { name: 'assignments', about: 'кто сколько часов работал над проектом', cols: 'employee_id, project_id, hours' },
    { name: 'movies', about: 'фильмы', cols: 'id, title, year, genre, rating, minutes' },
    { name: 'tickets', about: 'продажи билетов', cols: 'id, movie_id, sold_on, price, seats' }
  ];
  var MAX_ROWS = 100;

  var SQL = null, db = null, loading = null;

  function loadEngine() {
    if (SQL) return Promise.resolve(SQL);
    if (loading) return loading;
    loading = new Promise(function (resolve, reject) {
      function init() {
        window.initSqlJs({ locateFile: function () { return 'vendor/sqljs/sql-wasm.wasm'; } })
          .then(function (lib) { SQL = lib; resolve(lib); }, reject);
      }
      if (window.initSqlJs) { init(); return; }
      var s = document.createElement('script');
      s.src = 'vendor/sqljs/sql-wasm.js';
      s.onload = init;
      s.onerror = function () { reject(new Error('Не удалось загрузить SQL-песочницу')); };
      document.head.appendChild(s);
    });
    loading.catch(function () { loading = null; });
    return loading;
  }

  function fresh() {
    if (db) db.close();
    db = new SQL.Database();
    db.run('PRAGMA foreign_keys = ON;');
    db.exec(SEED);
  }

  // Выполняет запрос(ы). Ответ: { results: [{columns, rows, total}], changed, error }
  function run(code) {
    return loadEngine().then(function () {
      if (!db) fresh();
      try {
        var before = totalChanges();
        var out = db.exec(code).map(function (r) {
          return { columns: r.columns, rows: r.values.slice(0, MAX_ROWS), total: r.values.length };
        });
        return { results: out, changed: totalChanges() - before };
      } catch (e) {
        return { results: [], error: humanError(String(e && e.message || e)) };
      }
    }, function (e) {
      return { results: [], error: e.message || 'Не удалось запустить SQL-песочницу' };
    });
  }

  function totalChanges() {
    try { return db.exec('SELECT total_changes()')[0].values[0][0]; } catch (e) { return 0; }
  }

  // Частые ошибки SQLite — понятным языком, оригинал остаётся в скобках
  function humanError(msg) {
    var m;
    if ((m = msg.match(/no such table: (\S+)/))) return 'Таблицы ' + m[1] + ' нет в учебной базе. (' + msg + ')';
    if ((m = msg.match(/no such column: (\S+)/))) return 'Колонки ' + m[1] + ' нет. Проверь название. (' + msg + ')';
    if (/syntax error/.test(msg)) return 'Ошибка в записи запроса. (' + msg + ')';
    return msg;
  }

  function reset() {
    if (SQL) fresh();
  }

  var SQL_LANGS = { sql: 1, sqlite: 1, postgresql: 1, postgres: 1, mysql: 1, plsql: 1, tsql: 1 };
  function isSql(lang) { return !!SQL_LANGS[String(lang || '').toLowerCase()]; }

  window.ViggoSqlBox = { run: run, reset: reset, tables: TABLES, isSql: isSql, maxRows: MAX_ROWS };
})();
