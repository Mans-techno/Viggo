/* Подключается в <head> до отрисовки, чтобы светлая тема не «мигала» тёмной. */
try { if (localStorage.getItem('viggo-theme') === 'light') document.documentElement.dataset.theme = 'light'; } catch (e) { /* без хранилища — тёмная тема */ }
