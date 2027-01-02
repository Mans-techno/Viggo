"""Переводы сайта: русский текст → (английский, таджикский).

Ключ — русский текст из шаблона, пробелы и &nbsp; схлопываются. Новый текст на сайте
оберни в {% t %}…{% endt %} и добавь сюда: тест test_site_translations проверит, что ничего не забыто.
"""
TEXTS = {
    "Viggo — персональный AI-наставник": (
        "Viggo — your personal AI tutor",
        "Viggo — устоди шахсии AI"),
    "Перейти к содержимому": (
        "Skip to content",
        "Гузаштан ба мундариҷа"),
    "Viggo — на главную": (
        "Viggo — home",
        "Viggo — ба саҳифаи асосӣ"),
    "Возможности": (
        "Features",
        "Имкониятҳо"),
    "Предметы": (
        "Subjects",
        "Фанҳо"),
    "Как это работает": (
        "How it works",
        "Чӣ тавр кор мекунад"),
    "Безопасность": (
        "Security",
        "Бехатарӣ"),
    "Открыть меню": (
        "Open menu",
        "Кушодани меню"),
    "Скачать приложение": (
        "Get the app",
        "Боргирии барнома"),
    "Меню": (
        "Menu",
        "Меню"),
    "Помощь": (
        "Help",
        "Кӯмак"),
    "Персональный AI-наставник, который подстраивается под твой уровень и помнит, что ты уже прошёл.": (
        "A personal AI tutor that adapts to your level and remembers what you have already covered.",
        "Устоди шахсии AI, ки ба сатҳи ту мувофиқ мешавад ва дар хотир дорад, ки чиро аллакай омӯхтаӣ."),
    "· обновлено": (
        "· updated",
        "· навсозӣ:"),
    "Что умеет Viggo": (
        "What Viggo can do",
        "Viggo чӣ карда метавонад"),
    "Математика": (
        "Maths",
        "Математика"),
    "Английский": (
        "English",
        "Забони англисӣ"),
    "Информация": (
        "Information",
        "Маълумот"),
    "Конфиденциальность": (
        "Privacy",
        "Махфият"),
    "Условия использования": (
        "Terms of use",
        "Шартҳои истифода"),
    "Viggo AI — ИИ-репетитор для учёбы": (
        "Viggo AI — your AI tutor for studying",
        "Viggo AI — репетитори зеҳни сунъӣ барои таҳсил"),
    "Viggo объясняет сложные темы по шагам, подстраивается под твой уровень и помнит, что ты уже прошёл. Бесплатно для Android и Windows.": (
        "Viggo explains difficult topics step by step, adapts to your level and remembers what you have covered. Free for Android and Windows.",
        "Viggo мавзӯъҳои душворро қадам ба қадам мефаҳмонад, ба сатҳи ту мувофиқ мешавад ва дар ёд дорад, ки чиро омӯхтаӣ. Барои Android ва Windows ройгон."),
    "учится каждый день": (
        "learns every day",
        "ҳар рӯз меомӯзад"),
    "Учись умнее. Расти быстрее. Вместе с Viggo.": (
        "Study smarter. Grow faster. With Viggo.",
        "Оқилона&nbsp;омӯз. Зуд&nbsp;рушд&nbsp;кун. Бо&nbsp;Viggo."),
    "Твой персональный AI-наставник, который адаптируется к твоему уровню, объясняет сложные темы и помогает достигать настоящих результатов.": (
        "Your personal AI tutor that adapts to your level, explains difficult topics and helps you get real results.",
        "Устоди шахсии AI, ки ба сатҳи ту мувофиқ мешавад, мавзӯъҳои душворро мефаҳмонад ва барои ба даст овардани натиҷаи воқеӣ кӯмак мекунад."),
    "Начать обучение": (
        "Start learning",
        "Оғози омӯзиш"),
    "Посмотреть возможности": (
        "See features",
        "Дидани имкониятҳо"),
    "в сети": (
        "online",
        "онлайн"),
    "Пример урока": (
        "Sample lesson",
        "Намунаи дарс"),
    "Не понимаю, чем WHERE отличается от HAVING": (
        "I don't get how WHERE differs from HAVING",
        "Намефаҳмам, WHERE аз HAVING чӣ фарқ дорад"),
    "Шаг 1.": (
        "Step 1.",
        "Қадами 1."),
    "WHERE отбирает строки до группировки.": (
        "WHERE picks rows before grouping.",
        "WHERE сатрҳоро пеш аз гурӯҳбандӣ интихоб мекунад."),
    "Шаг 2.": (
        "Step 2.",
        "Қадами 2."),
    "HAVING фильтрует уже готовые группы.": (
        "HAVING filters the groups afterwards.",
        "HAVING гурӯҳҳои тайёрро филтр мекунад."),
    "Дать задачу, чтобы проверить?": (
        "Want a task to check yourself?",
        "Барои санҷиш масъала диҳам?"),
    "Запомнил: тема — группировка в SQL": (
        "Remembered: topic — grouping in SQL",
        "Дар хотир гирифтам: мавзӯъ — гурӯҳбандӣ дар SQL"),
    "Спроси о любой теме…": (
        "Ask about any topic…",
        "Дар бораи ҳар мавзӯъ пурс…"),
    "Не просто чат‑бот, а наставник": (
        "Not just a chatbot, but a tutor",
        "На танҳо чат-бот, балки устод"),
    "Viggo помнит, что ты уже знаешь, и ведёт к ответу, а не выдаёт его сразу.": (
        "Viggo remembers what you already know and leads you to the answer instead of just giving it away.",
        "Viggo дар хотир дорад, ки ту чиро медонӣ, ва туро ба ҷавоб мебарад, на ин ки онро якбора медиҳад."),
    "Персональный наставник": (
        "Personal tutor",
        "Устоди шахсӣ"),
    "Учитывает твои цели, уровень и удобный стиль: по шагам, кратко или с примерами.": (
        "Takes your goals, level and preferred style into account: step by step, brief or with examples.",
        "Ҳадафҳо, сатҳ ва услуби барои ту қулайро ба назар мегирад: қадам ба қадам, кӯтоҳ ё бо мисолҳо."),
    "Адаптивное обучение": (
        "Adaptive learning",
        "Омӯзиши мутобиқшаванда"),
    "Объясняет проще, если тема не заходит, и глубже, если ты уже уверен.": (
        "Explains more simply when a topic doesn't click, and goes deeper when you're confident.",
        "Агар мавзӯъ душвор бошад, соддатар мефаҳмонад, ва агар худро боварӣ ҳис кунӣ, амиқтар."),
    "Память прогресса": (
        "Progress memory",
        "Хотираи пешрафт"),
    "Запоминает, что ты изучаешь и что даётся трудно. Всё это можно посмотреть и удалить.": (
        "Remembers what you study and what you find hard. You can view and delete all of it.",
        "Дар хотир медорад, ки чиро меомӯзӣ ва чӣ бароят душвор аст. Ҳамаи инро дидан ва нест кардан мумкин аст."),
    "Код, формулы и таблицы": (
        "Code, formulas and tables",
        "Код, формулаҳо ва ҷадвалҳо"),
    "Код с подсветкой и кнопкой «Копировать», формулы и таблицы — прямо в ответе.": (
        "Highlighted code with a Copy button, formulas and tables — right in the answer.",
        "Коди рангкардашуда бо тугмаи «Нусхабардорӣ», формулаҳо ва ҷадвалҳо — бевосита дар ҷавоб."),
    "Помнит твои ошибки": (
        "Remembers your mistakes",
        "Хатоҳоятро дар хотир дорад"),
    "Показывает, где именно ошибка, запоминает тему и возвращается к ней, пока не начнёт получаться.": (
        "Shows exactly where the mistake is, remembers the topic and comes back to it until you get it.",
        "Нишон медиҳад, ки хато дар куҷост, мавзӯъро дар хотир мегирад ва то аз худ карданат ба он бармегардад."),
    "История обучения": (
        "Learning history",
        "Таърихи омӯзиш"),
    "Все диалоги сохраняются. Можно вернуться к любой теме и продолжить.": (
        "All chats are saved. You can go back to any topic and carry on.",
        "Ҳамаи сӯҳбатҳо нигоҳ дошта мешаванд. Ба ҳар мавзӯъ баргашта, идома додан мумкин аст."),
    "Начали с того, что Viggo знает лучше всего. Новые предметы открываем, когда модель объясняет их без ошибок.": (
        "We started with what Viggo knows best. New subjects open once the model explains them without mistakes.",
        "Аз он чизе оғоз кардем, ки Viggo беҳтар медонад. Фанҳои навро вақте илова мекунем, ки модел бехато мефаҳмонад."),
    "Доступно": (
        "Available",
        "Дастрас"),
    "Базовый уровень": (
        "Basic level",
        "Сатҳи ибтидоӣ"),
    "Скоро": (
        "Soon",
        "Ба зудӣ"),
    "Начать": (
        "Start",
        "Оғоз"),
    "Как работает Viggo": (
        "How Viggo works",
        "Viggo чӣ тавр кор мекунад"),
    "Выбираешь предмет": (
        "You pick a subject",
        "Фанро интихоб мекунӣ"),
    "Python, SQL, математика или любая своя тема.": (
        "Python, SQL, maths or any topic of your own.",
        "Python, SQL, математика ё ҳар мавзӯи дигар."),
    "Viggo узнаёт твой уровень": (
        "Viggo learns your level",
        "Viggo сатҳи туро муайян мекунад"),
    "По твоим ответам и настройкам понимает, с чего начать.": (
        "Your answers and settings tell it where to start.",
        "Аз рӯи ҷавобҳо ва танзимоти ту мефаҳмад, ки аз куҷо оғоз кунад."),
    "Объясняет и даёт задания": (
        "Explains and gives tasks",
        "Мефаҳмонад ва супориш медиҳад"),
    "По шагам, с примерами и проверкой понимания.": (
        "Step by step, with examples and checks.",
        "Қадам ба қадам, бо мисолҳо ва санҷиши фаҳмиш."),
    "Подстраивает обучение": (
        "Adjusts the learning",
        "Омӯзишро мутобиқ мекунад"),
    "Запоминает трудные темы и возвращается к ним.": (
        "Remembers difficult topics and comes back to them.",
        "Мавзӯъҳои душворро дар хотир гирифта, ба онҳо бармегардад."),
    "Твои данные — только твои": (
        "Your data is yours alone",
        "Маълумоти ту — танҳо аз они ту"),
    "Учёба — личное. Вот как Viggo это защищает.": (
        "Studying is personal. Here is how Viggo protects it.",
        "Таҳсил кори шахсӣ аст. Viggo онро чунин ҳифз мекунад."),
    "Начни учиться сегодня": (
        "Start learning today",
        "Омӯзишро имрӯз оғоз кун"),
    "Скачай Viggo на телефон или компьютер — регистрация внутри приложения.": (
        "Download Viggo to your phone or computer — you sign up inside the app.",
        "Viggo-ро ба телефон ё компютер боргирӣ кун — бақайдгирӣ дар дохили барнома аст."),
    "Скачать Viggo для Android и Windows": (
        "Download Viggo for Android and Windows",
        "Боргирии Viggo барои Android ва Windows"),
    "Скачай приложение Viggo для Android или Windows. Регистрация и чат с AI-наставником — внутри приложения.": (
        "Download the Viggo app for Android or Windows. Sign-up and the AI tutor chat are inside the app.",
        "Барномаи Viggo-ро барои Android ё Windows боргирӣ кун. Бақайдгирӣ ва сӯҳбат бо устоди AI — дар дохили барнома."),
    "Скачать Viggo": (
        "Download Viggo",
        "Боргирии Viggo"),
    "Регистрация, чат и прогресс — внутри приложения. Аккаунт один на всех устройствах.": (
        "Sign-up, chat and progress are inside the app. One account for all your devices.",
        "Бақайдгирӣ, чат ва пешрафт — дар дохили барнома. Як ҳисоб барои ҳамаи дастгоҳҳо."),
    "Android 8 и новее · файл APK": (
        "Android 8 or newer · APK file",
        "Android 8 ва навтар · файли APK"),
    "МБ": (
        "MB",
        "МБ"),
    "Скачать APK": (
        "Download APK",
        "Боргирии APK"),
    "Готовится": (
        "Coming soon",
        "Омода мешавад"),
    "Windows 10 и 11 · установщик": (
        "Windows 10 and 11 · installer",
        "Windows 10 ва 11 · насбкунанда"),
    "Скачать для Windows": (
        "Download for Windows",
        "Боргирӣ барои Windows"),
    "Как установить": (
        "How to install",
        "Чӣ тавр насб кардан мумкин аст"),
    "Скачай APK и открой файл.": (
        "Download the APK and open the file.",
        "APK-ро боргирӣ карда, файлро кушо."),
    "Телефон спросит разрешение на установку из этого источника — разреши для браузера.": (
        "Your phone will ask for permission to install from this source — allow it for the browser.",
        "Телефон барои насб аз ин манбаъ иҷозат мепурсад — барои браузер иҷозат деҳ."),
    "Нажми «Установить». Viggo появится среди приложений.": (
        "Tap Install. Viggo will appear among your apps.",
        "Тугмаи «Насб кардан»-ро пахш кун. Viggo дар байни барномаҳо пайдо мешавад."),
    "Скачай установщик и запусти его.": (
        "Download the installer and run it.",
        "Насбкунандаро боргирӣ карда, ба кор дарор."),
    "Если Windows покажет «Система Windows защитила ваш компьютер» — нажми «Подробнее» → «Выполнить в любом случае». Так бывает с новыми программами без платной подписи.": (
        "If Windows shows “Windows protected your PC”, click “More info” → “Run anyway”. This happens with new programs that have no paid signature.",
        "Агар Windows паёми «Система Windows защитила ваш компьютер»-ро нишон диҳад, «Подробнее» → «Выполнить в любом случае»-ро пахш кун. Ин бо барномаҳои нави бе имзои пулакӣ рӯй медиҳад."),
    "Viggo появится в меню «Пуск».": (
        "Viggo will appear in the Start menu.",
        "Viggo дар менюи «Пуск» пайдо мешавад."),
    "Версия": (
        "Version",
        "Версияи"),
    "от": (
        "·",
        "аз"),
    "Приложения собираются — загляни через несколько минут.": (
        "The apps are being built — check back in a few minutes.",
        "Барномаҳо омода шуда истодаанд — баъд аз чанд дақиқа баргард."),
    "Открыть веб-версию": (
        "Open the web version",
        "Кушодани версияи веб"),
    "У меня есть аккаунт": (
        "I have an account",
        "Ман ҳисоб дорам"),
    "Версии для iPhone пока нет.": (
        "There is no iPhone version yet.",
        "Версия барои iPhone ҳоло нест."),
    "Помощь · Viggo": (
        "Help · Viggo",
        "Кӯмак · Viggo"),
    "Ответы на частые вопросы о Viggo: память, приложение, безопасность и данные.": (
        "Answers to common questions about Viggo: memory, the app, security and data.",
        "Ҷавоб ба саволҳои маъмул дар бораи Viggo: хотира, барнома, бехатарӣ ва маълумот."),
    "Ответы на частые вопросы.": (
        "Answers to common questions.",
        "Ҷавоб ба саволҳои маъмул."),
    "Начало": (
        "Getting started",
        "Оғоз"),
    "Что такое Viggo?": (
        "What is Viggo?",
        "Viggo чист?"),
    "Viggo — ИИ-наставник для учёбы. Он объясняет темы по шагам, даёт задачи для проверки и подстраивается под твой уровень. В основе — небольшая открытая модель, которую мы дообучаем на проверенных учебных задачах.": (
        "Viggo is an AI tutor for studying. It explains topics step by step, gives tasks to check yourself and adapts to your level. It is based on a small open model that we fine-tune on verified study tasks.",
        "Viggo — устоди AI барои таҳсил аст. Ӯ мавзӯъҳоро қадам ба қадам мефаҳмонад, барои санҷиш масъала медиҳад ва ба сатҳи ту мувофиқ мешавад. Дар асоси он модели хурди кушода аст, ки мо онро бо масъалаҳои санҷидашудаи таълимӣ иловатан меомӯзонем."),
    "Каким предметам он учит?": (
        "Which subjects does it teach?",
        "Ӯ кадом фанҳоро меомӯзонад?"),
    "Лучше всего Viggo знает программирование и базы данных (SQL). С математикой, языками и другими предметами он тоже помогает, но пока на базовом уровне. С каждой версией модели список растёт.": (
        "Viggo is best at programming and databases (SQL). It also helps with maths, languages and other subjects, but at a basic level for now. The list grows with every version of the model.",
        "Viggo барномасозӣ ва пойгоҳи додаҳоро (SQL) аз ҳама беҳтар медонад. Дар математика, забонҳо ва фанҳои дигар низ кӯмак мекунад, вале ҳоло дар сатҳи ибтидоӣ. Бо ҳар версияи модел рӯйхат меафзояд."),
    "Как задать вопрос, чтобы получить лучший ответ?": (
        "How should I ask to get the best answer?",
        "Барои гирифтани ҷавоби беҳтар чӣ тавр савол диҳам?"),
    "Пиши, что именно непонятно и что ты уже пробовал. Например: «Не понимаю, зачем нужен GROUP BY, вот мой запрос…». Если решаешь задачу сам, попроси подсказку вместо готового ответа.": (
        "Write what exactly is unclear and what you have already tried. For example: “I don't understand why GROUP BY is needed, here is my query…”. If you are solving a task yourself, ask for a hint instead of the full answer.",
        "Навис, ки маҳз чӣ нофаҳмост ва чиро аллакай санҷидаӣ. Масалан: «Намефаҳмам, GROUP BY барои чӣ лозим аст, ана дархости ман…». Агар масъаларо худат ҳал карда истода бошӣ, ба ҷойи ҷавоби тайёр ишора пурс."),
    "Почему ответ помечен «Демо»?": (
        "Why is an answer marked “Demo” (Демо)?",
        "Чаро ҷавоб бо «Демо» ишора шудааст?"),
    "Значит, сервер модели сейчас выключен. Диалоги и память всё равно сохраняются, а когда модель снова в сети, Viggo ответит по-настоящему.": (
        "It means the model server is off right now. Your chats and memory are still saved, and once the model is back online Viggo will answer for real.",
        "Яъне сервери модел ҳоло хомӯш аст. Сӯҳбатҳо ва хотира ба ҳар ҳол нигоҳ дошта мешаванд, ва вақте ки модел боз ба кор медарояд, Viggo ҷавоби воқеӣ медиҳад."),
    "Память": (
        "Memory",
        "Хотира"),
    "Что Viggo помнит?": (
        "What does Viggo remember?",
        "Viggo чиро дар хотир медорад?"),
    "Ход текущего диалога, факты о тебе (имя, что изучаешь, что даётся трудно) и прошлые чаты. В новом чате спроси «помнишь ту задачу?», и Viggo поищет её в прежних диалогах. Факты видны в разделе «Память» в чате.": (
        "The current chat, facts about you (your name, what you study, what you find hard) and your past chats. In a new chat, ask “remember that task?” and Viggo will look for it in your earlier chats. The facts are listed under Memory (Память) in the chat.",
        "Рафти сӯҳбати ҷорӣ, маълумот дар бораи ту (ном, чиро меомӯзӣ, чӣ бароят душвор аст) ва чатҳои гузашта. Дар чати нав пурс: «он масъала дар ёдат ҳаст?», ва Viggo онро дар сӯҳбатҳои пештара меҷӯяд. Маълумот дар бахши «Память» (Хотира) дар чат намоён аст."),
    "Как он запоминает?": (
        "How does it remember?",
        "Ӯ чӣ тавр дар хотир мегирад?"),
    "Если включена автоматическая память, Viggo замечает в твоих сообщениях фразы вроде «меня зовут…», «я изучаю…», «мне сложно…» и сохраняет их. Факты можно добавить и вручную.": (
        "If automatic memory is on, Viggo notices phrases in your messages such as “my name is…”, “I'm studying…”, “I find it hard…” and saves them. You can also add facts by hand.",
        "Агар хотираи худкор фаъол бошад, Viggo дар паёмҳоят ибораҳоеро мисли «номи ман…», «ман … меомӯзам», «бароям душвор аст…» пайхас карда, нигоҳ медорад. Маълумотро дастӣ ҳам илова кардан мумкин аст."),
    "Как сделать, чтобы он что-то забыл?": (
        "How do I make it forget something?",
        "Чӣ тавр кунам, ки ӯ чизеро фаромӯш кунад?"),
    "Открой «Память» в чате и удали нужный факт. Чтобы Viggo не вспоминал какой-то чат, удали этот диалог. Забыть всё сразу или выключить память можно в Настройки → Память и данные.": (
        "Open Memory (Память) in the chat and delete the fact. To stop Viggo from recalling a chat, delete that chat. You can forget everything at once or turn memory off in Settings → Memory and data (Настройки → Память и данные).",
        "Дар чат «Память»-ро кушода, маълумоти лозимаро нест кун. Барои он ки Viggo ягон чатро ба ёд наорад, ҳамон сӯҳбатро нест кун. Ҳамаашро якбора фаромӯш кардан ё хотираро хомӯш кардан дар «Настройки → Память и данные» мумкин аст."),
    "Безопасность и данные": (
        "Security and data",
        "Бехатарӣ ва маълумот"),
    "Как хранится мой пароль?": (
        "How is my password stored?",
        "Пароли ман чӣ тавр нигоҳ дошта мешавад?"),
    "Мы храним не сам пароль, а его надёжный хэш. Восстановить пароль из хэша нельзя, даже нам.": (
        "We don't store the password itself, only a strong hash of it. A password cannot be recovered from the hash, not even by us.",
        "Мо худи паролро не, балки хэши боэътимоди онро нигоҳ медорем. Аз хэш барқарор кардани парол имконнопазир аст, ҳатто барои мо."),
    "Кто видит мои диалоги?": (
        "Who can see my chats?",
        "Сӯҳбатҳои маро кӣ мебинад?"),
    "Только ты. Каждый запрос к диалогам и памяти проверяет, что они принадлежат именно тебе.": (
        "Only you. Every request for chats and memory checks that they belong to you.",
        "Танҳо ту. Ҳар дархост ба сӯҳбатҳо ва хотира месанҷад, ки онҳо маҳз аз они туянд."),
    "Как устроен вход?": (
        "How does sign-in work?",
        "Воридшавӣ чӣ тавр кор мекунад?"),
    "После входа браузер получает два токена (JWT) в защищённых cookie, недоступных скриптам на странице. Короткий токен живёт 15 минут и обновляется автоматически, длинный — 30 дней. Каждый запрос, который что-то меняет, дополнительно защищён от CSRF.": (
        "After you sign in, the browser gets two tokens (JWT) in protected cookies that scripts on the page cannot read. The short one lives for 15 minutes and renews automatically, the long one for 30 days. Every request that changes something is also protected against CSRF.",
        "Баъди воридшавӣ браузер ду токен (JWT) дар cookie-ҳои ҳифзшуда мегирад, ки ба скриптҳои саҳифа дастнорасанд. Токени кӯтоҳ 15 дақиқа амал мекунад ва худкор нав мешавад, токени дароз — 30 рӯз. Ҳар дархосте, ки чизеро тағйир медиҳад, иловатан аз CSRF ҳифз шудааст."),
    "Я вошёл на чужом компьютере. Что делать?": (
        "I signed in on someone else's computer. What should I do?",
        "Ман аз компютери каси дигар ворид шудам. Чӣ кор кунам?"),
    "Смени пароль в Настройки → Аккаунт и безопасность: все остальные устройства сразу выйдут из аккаунта.": (
        "Change your password in Settings → Account and security (Настройки → Аккаунт и безопасность): all other devices will be signed out at once.",
        "Паролро дар «Настройки → Аккаунт и безопасность» иваз кун: ҳамаи дастгоҳҳои дигар дарҳол аз ҳисоб мебароянд."),
    "Как удалить аккаунт?": (
        "How do I delete my account?",
        "Ҳисобро чӣ тавр нест кунам?"),
    "Настройки → Память и данные → Удалить аккаунт. Аккаунт, диалоги и память удалятся навсегда.": (
        "Settings → Memory and data → Delete account (Настройки → Память и данные → Удалить аккаунт). The account, chats and memory are deleted forever.",
        "«Настройки → Память и данные → Удалить аккаунт». Ҳисоб, сӯҳбатҳо ва хотира барои ҳамеша нест мешаванд."),
    "Конфиденциальность · Viggo": (
        "Privacy · Viggo",
        "Махфият · Viggo"),
    "Какие данные хранит Viggo, зачем и как их удалить.": (
        "What data Viggo stores, why, and how to delete it.",
        "Viggo кадом маълумотро нигоҳ медорад, барои чӣ ва чӣ тавр онро нест кардан мумкин аст."),
    "Политика конфиденциальности": (
        "Privacy policy",
        "Сиёсати махфият"),
    "Обновлено 1 января 2027": (
        "Updated 1 January 2027",
        "Навсозӣ: 1 январи 2027"),
    "Вход через Google": (
        "Signing in with Google",
        "Воридшавӣ тавассути Google"),
    "Если ты входишь через Google, мы получаем от него твоё имя и email и используем их только для аккаунта Viggo. Пароль Google мы не видим, доступа к твоей почте, файлам и контактам у нас нет.": (
        "If you sign in with Google, we receive your name and email from it and use them only for your Viggo account. We never see your Google password and have no access to your mail, files or contacts.",
        "Агар ту тавассути Google ворид шавӣ, мо аз он ном ва email-и туро мегирем ва онҳоро танҳо барои аккаунти Viggo истифода мебарем. Мо пароли Google-и туро намебинем ва ба почта, файлҳо ва контактҳои ту дастрасӣ надорем."),
    "Что мы храним": (
        "What we store",
        "Мо чиро нигоҳ медорем"),
    "Аккаунт:": (
        "Account:",
        "Ҳисоб:"),
    "имя, email и хэш пароля. Сам пароль не хранится.": (
        "name, email and a password hash. The password itself is not stored.",
        "ном, email ва хэши парол. Худи парол нигоҳ дошта намешавад."),
    "Настройки обучения:": (
        "Learning settings:",
        "Танзимоти омӯзиш:"),
    "уровень, стиль объяснений, язык ответов и цели.": (
        "level, explanation style, answer language and goals.",
        "сатҳ, услуби фаҳмондан, забони ҷавобҳо ва ҳадафҳо."),
    "Диалоги:": (
        "Chats:",
        "Сӯҳбатҳо:"),
    "твои сообщения и ответы Viggo.": (
        "your messages and Viggo's answers.",
        "паёмҳои ту ва ҷавобҳои Viggo."),
    "Память:": (
        "Memory:",
        "Хотира:"),
    "короткие факты об учёбе, например «изучает Python». Их видишь и удаляешь ты.": (
        "short facts about your studies, such as “studies Python”. You see them and you delete them.",
        "маълумоти кӯтоҳ дар бораи таҳсил, масалан «Python меомӯзад». Онҳоро худат мебинӣ ва нест мекунӣ."),
    "Зачем": (
        "Why",
        "Барои чӣ"),
    "Только чтобы Viggo объяснял под тебя и помнил прогресс между занятиями. Мы не продаём данные и не показываем рекламу.": (
        "Only so that Viggo can explain things your way and remember progress between sessions. We don't sell data and don't show ads.",
        "Танҳо барои он ки Viggo ба ту мувофиқ фаҳмонад ва пешрафтро дар байни дарсҳо дар хотир дорад. Мо маълумотро намефурӯшем ва реклама нишон намедиҳем."),
    "Оценки ответов и обучение Viggo": (
        "Answer ratings and training Viggo",
        "Баҳои ҷавобҳо ва омӯзонидани Viggo"),
    "Под ответами Viggo есть кнопки 👍 и 👎. Ответ, который ты отметил 👍, вместе с вопросом и несколькими сообщениями перед ним может стать примером для обучения нашей собственной модели. Перед этим из текста убираются почты, телефоны, ники и твоё имя, а имя и email аккаунта не попадают в примеры. Если не хочешь участвовать — просто не ставь 👍. Обезличенная копия такого примера сохраняется отдельно и остаётся, даже если удалить диалог; чтобы убрать её, сними 👍 до удаления. Неоценённые диалоги для обучения не используются.": (
        "Viggo's answers have 👍 and 👎 buttons. An answer you mark 👍, together with the question and a few messages before it, may become an example for training our own model. Before that, emails, phone numbers, usernames and your name are removed from the text, and the account's name and email never go into the examples. If you don't want to take part, simply don't use 👍. An anonymised copy of such an example is stored separately and remains even if you delete the chat; to remove it, take the 👍 back before deleting. Unrated chats are not used for training.",
        "Дар зери ҷавобҳои Viggo тугмаҳои 👍 ва 👎 ҳастанд. Ҷавобе, ки ту бо 👍 ишора кардӣ, ҳамроҳ бо савол ва чанд паёми пеш аз он метавонад барои омӯзонидани модели худи мо намуна шавад. Пеш аз ин аз матн суроғаҳои почта, рақамҳои телефон, никҳо ва номи ту тоза карда мешаванд, ном ва email-и ҳисоб бошад, ба намунаҳо дохил намешаванд. Агар иштирок кардан нахоҳӣ, танҳо 👍 нагузор. Нусхаи беноми чунин намуна алоҳида нигоҳ дошта мешавад ва ҳатто баъди нест кардани сӯҳбат мемонад; барои нест кардани он, 👍-ро пеш аз нест кардани сӯҳбат бардор. Сӯҳбатҳои бе баҳо барои омӯзонидан истифода намешаванд."),
    "Кому передаются сообщения": (
        "Who receives the messages",
        "Паёмҳо ба кӣ фиристода мешаванд"),
    "Чтобы получить ответ, текст диалога и сохранённые факты отправляются модели. Если ты спрашиваешь о прошлых чатах, вместе с ними отправляются подходящие места из этих чатов. Сейчас это наша модель или временно внешний сервис с открытой моделью (Groq). Имя и email модели не передаются, кроме случаев, когда ты сам пишешь их в сообщении.": (
        "To get an answer, the chat text and saved facts are sent to the model. If you ask about past chats, the matching parts of those chats are sent too. At the moment this is our model or, temporarily, an external service with an open model (Groq). Your name and email are not passed to the model unless you write them in a message yourself.",
        "Барои гирифтани ҷавоб матни сӯҳбат ва маълумоти нигоҳдошташуда ба модел фиристода мешаванд. Агар дар бораи чатҳои гузашта пурсӣ, қисмҳои мувофиқи онҳо низ фиристода мешаванд. Ҳоло ин модели мо ё муваққатан хидмати берунӣ бо модели кушода (Groq) аст. Ном ва email ба модел дода намешаванд, ба истиснои ҳолатҳое, ки худат онҳоро дар паём менависӣ."),
    "Как удалить": (
        "How to delete",
        "Чӣ тавр нест кардан мумкин аст"),
    "В настройках можно очистить память, удалить все диалоги или весь аккаунт. Удаление окончательное.": (
        "In the settings you can clear memory, delete all chats or the whole account. Deletion is final.",
        "Дар танзимот хотираро тоза кардан, ҳамаи сӯҳбатҳо ё тамоми ҳисобро нест кардан мумкин аст. Баъди нест кардан барқарор намешавад."),
    "Соединение шифруется (HTTPS), ключи входа хранятся в защищённых cookie, а доступ к диалогам и памяти есть только у владельца аккаунта.": (
        "The connection is encrypted (HTTPS), sign-in keys are kept in protected cookies, and only the account owner has access to chats and memory.",
        "Пайвастшавӣ рамзгузорӣ мешавад (HTTPS), калидҳои воридшавӣ дар cookie-ҳои ҳифзшуда нигоҳ дошта мешаванд, ва ба сӯҳбатҳову хотира танҳо соҳиби ҳисоб дастрасӣ дорад."),
    "Вопросы": (
        "Questions",
        "Саволҳо"),
    "Пиши в": (
        "Write to us on",
        "Ба мо навис:"),
    "Условия использования · Viggo": (
        "Terms of use · Viggo",
        "Шартҳои истифода · Viggo"),
    "Правила использования Viggo.": (
        "Rules for using Viggo.",
        "Қоидаҳои истифодаи Viggo."),
    "Обновлено 8 декабря 2026": (
        "Updated 8 December 2026",
        "Навсозӣ: 8 декабри 2026"),
    "Что такое Viggo": (
        "What Viggo is",
        "Viggo чист"),
    "Viggo — AI-наставник для учёбы. Он помогает разобраться в теме, но может ошибаться. Важные ответы, особенно для экзаменов и работы, проверяй по учебнику или у преподавателя.": (
        "Viggo is an AI tutor for studying. It helps you understand a topic but can make mistakes. Check important answers, especially for exams and work, against a textbook or with a teacher.",
        "Viggo — устоди AI барои таҳсил аст. Ӯ барои фаҳмидани мавзӯъ кӯмак мекунад, вале метавонад хато кунад. Ҷавобҳои муҳимро, хусусан барои имтиҳон ва кор, аз рӯи китоби дарсӣ ё бо муаллим санҷ."),
    "Аккаунт": (
        "Account",
        "Ҳисоб"),
    "Используй настоящий email и надёжный пароль и не передавай доступ другим. За действия в аккаунте отвечает его владелец.": (
        "Use a real email and a strong password, and don't share access with others. The account owner is responsible for what happens in the account.",
        "Email-и ҳақиқӣ ва пароли боэътимодро истифода бар ва дастрасиро ба дигарон надеҳ. Барои амалҳо дар ҳисоб соҳиби он масъул аст."),
    "Что нельзя": (
        "What is not allowed",
        "Чӣ мумкин нест"),
    "Пытаться получить доступ к чужим данным или нарушить работу сервиса.": (
        "Trying to access other people's data or disrupt the service.",
        "Кӯшиши дастрасӣ ба маълумоти дигарон ё вайрон кардани кори хидмат."),
    "Использовать Viggo для вреда другим людям.": (
        "Using Viggo to harm other people.",
        "Истифодаи Viggo барои зарар расонидан ба дигарон."),
    "Массово отправлять запросы автоматически.": (
        "Sending bulk automated requests.",
        "Фиристодани худкори дархостҳои оммавӣ."),
    "Сервис": (
        "The service",
        "Хидмат"),
    "Viggo развивается: функции могут меняться, а модель — обновляться. О заметных изменениях этих условий сообщим на сайте.": (
        "Viggo is evolving: features may change and the model may be updated. We will announce noticeable changes to these terms on the site.",
        "Viggo инкишоф меёбад: имкониятҳо метавонанд тағйир ёбанд ва модел нав шавад. Дар бораи тағйироти назарраси ин шартҳо дар сомона хабар медиҳем."),
    "Контакты": (
        "Contacts",
        "Тамос"),
    "Viggo — персональный AI-наставник: подстраивается под твой уровень, объясняет сложные темы и помнит твой прогресс.": (
        "Viggo is a personal AI tutor: it adapts to your level, explains difficult topics and remembers your progress.",
        "Viggo — устоди шахсии AI: ба сатҳи ту мувофиқ мешавад, мавзӯъҳои душворро мефаҳмонад ва пешрафтатро дар хотир дорад."),
    "Интерфейс приложения пока на русском. Отвечать Viggo может и на других языках — язык ответов выбирается в настройках.": (
        "The app's interface is in Russian for now. Viggo can also answer in English — choose the answer language in the settings (Настройки).",
        "Интерфейси барнома ҳоло бо забони русӣ аст. Viggo метавонад бо тоҷикӣ низ ҷавоб диҳад — забони ҷавобҳоро дар танзимот (Настройки) интихоб кун."),
    "Язык сайта": (
        "Site language",
        "Забони сомона"),
    "С нуля до функций и классов": (
        "From zero to functions and classes",
        "Аз сифр то функсияҳо ва классҳо"),
    "Переменные, циклы, функции, разбор ошибок в твоём коде.": (
        "Variables, loops, functions and finding errors in your code.",
        "Тағйирёбандаҳо, сиклҳо, функсияҳо, таҳлили хатоҳо дар коди ту."),
    "От SELECT до оконных функций": (
        "From SELECT to window functions",
        "Аз SELECT то функсияҳои тирезавӣ"),
    "Первый навык модели Viggo: запросы, JOIN, группировка.": (
        "The first skill of the Viggo model: queries, JOIN, grouping.",
        "Маҳорати аввалини модели Viggo: дархостҳо, JOIN, гурӯҳбандӣ."),
    "Школьная программа": (
        "School level",
        "Барномаи мактабӣ"),
    "Алгебра и геометрия с решением по шагам.": (
        "Algebra and geometry solved step by step.",
        "Алгебра ва геометрия бо ҳалли қадам ба қадам."),
    "Английский язык": (
        "English",
        "Забони англисӣ"),
    "Грамматика, слова и практика в диалоге.": (
        "Grammar, vocabulary and practice in conversation.",
        "Грамматика, калимаҳо ва машқ дар сӯҳбат."),
    "Физика": (
        "Physics",
        "Физика"),
    "Законы и задачи на понятных примерах.": (
        "Laws and problems with clear examples.",
        "Қонунҳо ва масъалаҳо бо мисолҳои фаҳмо."),
    "Химия": (
        "Chemistry",
        "Химия"),
    "Реакции, формулы и задачи.": (
        "Reactions, formulas and problems.",
        "Реаксияҳо, формулаҳо ва масъалаҳо."),
    "Другие предметы": (
        "Other subjects",
        "Фанҳои дигар"),
    "Любой уровень": (
        "Any level",
        "Ҳар сатҳ"),
    "История, биология, подготовка к экзаменам — спроси о чём угодно, Viggo попробует помочь.": (
        "History, biology, exam prep — ask about anything and Viggo will try to help.",
        "Таърих, биология, омодагӣ ба имтиҳон — дар бораи ҳар чиз пурс, Viggo кӯшиш мекунад, ки кӯмак расонад."),
    "Такой страницы нет.": (
        "This page doesn't exist.",
        "Чунин саҳифа вуҷуд надорад."),
    "Что-то сломалось. Мы уже разбираемся.": (
        "Something broke. We're already looking into it.",
        "Хатое рӯй дод. Мо аллакай онро ҳал карда истодаем."),
    "На главную": (
        "Go to the home page",
        "Ба саҳифаи асосӣ"),
    "Диалоги видишь только ты": (
        "Only you see your chats",
        "Сӯҳбатҳоро танҳо ту мебинӣ"),
    "Другим пользователям твои диалоги и память недоступны: сервер проверяет владельца при каждом запросе.": (
        "Other users can't get to your chats and memory: the server checks the owner on every request.",
        "Сӯҳбатҳо ва хотираи ту ба корбарони дигар дастнорасанд: сервер ҳангоми ҳар дархост соҳибашро месанҷад."),
    "Как мы обращаемся с данными": (
        "How we handle data",
        "Дар бораи маълумоти ту"),
    "Пароль не знаем даже мы": (
        "Even we don't know your password",
        "Паролро ҳатто мо намедонем"),
    "Вместо пароля хранится зашифрованный отпечаток, из которого его нельзя восстановить.": (
        "Instead of the password we keep a scrambled fingerprint that it can't be recovered from.",
        "Ба ҷойи парол нусхаи рамзии он нигоҳ дошта мешавад, ки аз он паролро барқарор кардан мумкин нест."),
    "Защищённый вход": (
        "Protected sign-in",
        "Воридшавии ҳифзшуда"),
    "Попытки подобрать пароль ограничены. Сменил пароль — остальные устройства вышли.": (
        "Password guessing is limited. Change the password and all other devices are signed out.",
        "Кӯшишҳои ёфтани парол маҳдуданд. Паролро иваз кардӣ — дастгоҳҳои дигар аз ҳисоб баромаданд."),
    "Удалить можно всё": (
        "You can delete everything",
        "Ҳамаашро нест кардан мумкин аст"),
    "Память, диалоги или весь аккаунт — в настройках, без писем в поддержку.": (
        "Memory, chats or the whole account — in the settings, no need to write to support.",
        "Хотира, сӯҳбатҳо ё тамоми ҳисоб — дар танзимот, бе муроҷиат ба дастгирӣ."),
    # Страница после входа через Google
    "Вход через Google — Viggo": (
        "Signing in with Google — Viggo",
        "Воридшавӣ тавассути Google — Viggo"),
    "Готово": (
        "Done",
        "Тайёр"),
    "Ты вошёл через Google. Возвращайся в Viggo и продолжай учиться.": (
        "You are signed in with Google. Go back to Viggo and keep learning.",
        "Ту тавассути Google ворид шудӣ. Ба Viggo баргард ва омӯзишро идома деҳ."),
    "Не получилось войти": (
        "Could not sign in",
        "Ворид шуда нашуд"),
    "Вернуться в Viggo": (
        "Back to Viggo",
        "Бозгашт ба Viggo"),
    "Эту вкладку можно закрыть.": (
        "You can close this tab.",
        "Ин варақаро пӯшидан мумкин аст."),
    "Не открылось? Переключись на окно Viggo сам. Кнопка работает в последней версии приложения.": (
        "Did not open? Switch to the Viggo window yourself. The button works in the latest version of the app.",
        "Кушода нашуд? Худат ба равзанаи Viggo гузар. Тугма дар версияи охирини барнома кор мекунад."),
    "Ссылка устарела. Вернись в Viggo и нажми «Продолжить с Google» ещё раз.": (
        "The link has expired. Go back to Viggo and press the Google button again.",
        "Муҳлати пайванд гузашт. Ба Viggo баргард ва тугмаи Google-ро боз пахш кун."),
    "Вход занял слишком много времени. Вернись в Viggo и попробуй ещё раз.": (
        "Signing in took too long. Go back to Viggo and try again.",
        "Воридшавӣ аз ҳад зиёд вақт гирифт. Ба Viggo баргард ва боз кӯшиш кун."),
    "Вход отменён. Вернись в Viggo, чтобы попробовать снова.": (
        "Sign-in was cancelled. Go back to Viggo to try again.",
        "Воридшавӣ бекор шуд. Барои кӯшиши дубора ба Viggo баргард."),
    "Google не ответил. Вернись в Viggo и попробуй ещё раз.": (
        "Google did not respond. Go back to Viggo and try again.",
        "Google ҷавоб надод. Ба Viggo баргард ва боз кӯшиш кун."),
    "Не получилось войти через Google": (
        "Could not sign in with Google",
        "Тавассути Google ворид шуда нашуд"),
    "У этого аккаунта Google не подтверждена почта": (
        "The email of this Google account is not verified",
        "Почтаи ин аккаунти Google тасдиқ нашудааст"),
    "Этот аккаунт отключён": (
        "This account is disabled",
        "Ин аккаунт ғайрифаъол аст"),
    # О Viggo
    "О Viggo": (
        "About Viggo",
        "Дар бораи Viggo"),
    "О Viggo — AI-репетитор для учёбы": (
        "About Viggo — an AI tutor for studying",
        "Дар бораи Viggo — репетитори AI барои таҳсил"),
    "Что такое Viggo, чему он учит, на каких языках говорит и кто его создал.": (
        "What Viggo is, what it teaches, which languages it speaks and who created it.",
        "Viggo чист, чиро меомӯзонад, бо кадом забонҳо гап мезанад ва онро кӣ сохтааст."),
    "Viggo (ViggoAI) — AI-репетитор из Таджикистана. Он объясняет темы по шагам, подстраивается под уровень ученика и помнит, что тот уже прошёл.": (
        "Viggo (ViggoAI) is an AI tutor from Tajikistan. It explains topics step by step, adapts to the student's level and remembers what they have already covered.",
        "Viggo (ViggoAI) — репетитори AI аз Тоҷикистон аст. Он мавзӯъҳоро қадам ба қадам мефаҳмонад, ба сатҳи хонанда мутобиқ мешавад ва дар ёд дорад, ки ӯ чиро омӯхтааст."),
    "Чем Viggo отличается от обычного чат-бота": (
        "How Viggo differs from an ordinary chatbot",
        "Фарқи Viggo аз чат-боти оддӣ"),
    "Viggo не просто даёт готовый ответ, а помогает разобраться: объясняет по шагам, приводит примеры и проверяет, понял ли ты. Он запоминает трудные темы и ошибки и возвращается к ним позже. Всё, что он запомнил, можно посмотреть и удалить.": (
        "Viggo does not just hand over an answer. It helps you understand: it explains step by step, gives examples and checks whether you got it. It remembers difficult topics and mistakes and returns to them later. You can see and delete everything it remembers.",
        "Viggo танҳо ҷавоби тайёр намедиҳад, балки барои фаҳмидан ёрӣ мерасонад: қадам ба қадам мефаҳмонад, мисол меорад ва месанҷад, ки фаҳмидӣ ё не. Он мавзӯъҳои душвор ва хатоҳоро дар ёд мегирад ва баъдтар ба онҳо бармегардад. Ҳама чизи дарёдмондаро дидан ва нест кардан мумкин аст."),
    "Чему учит Viggo": (
        "What Viggo teaches",
        "Viggo чиро меомӯзонад"),
    "Лучше всего Viggo объясняет Python и SQL. С математикой, английским и другими предметами помогает на базовом уровне.": (
        "Viggo is best at explaining Python and SQL. It helps with maths, English and other subjects at a basic level.",
        "Viggo Python ва SQL-ро беҳтар аз ҳама мефаҳмонад. Дар математика, забони англисӣ ва фанҳои дигар дар сатҳи ибтидоӣ ёрӣ мерасонад."),
    "Языки": (
        "Languages",
        "Забонҳо"),
    "Viggo отвечает на таджикском, русском и английском.": (
        "Viggo answers in Tajik, Russian and English.",
        "Viggo бо забонҳои тоҷикӣ, русӣ ва англисӣ ҷавоб медиҳад."),
    "Где работает и сколько стоит": (
        "Where it works and what it costs",
        "Дар куҷо кор мекунад ва чанд пул аст"),
    "Viggo — отдельное приложение для Android 8 и новее и для Windows 10 и 11. Сейчас оно бесплатное, но количество вопросов за день и неделю ограничено.": (
        "Viggo is a separate app for Android 8 and newer and for Windows 10 and 11. It is currently free, with daily and weekly limits on use.",
        "Viggo барномаи алоҳида барои Android 8 ва навтар ва барои Windows 10 ва 11 аст. Ҳоло он ройгон аст, аммо миқдори саволҳо дар як рӯз ва як ҳафта маҳдуд аст."),
    "На чём работает": (
        "What it runs on",
        "Дар асоси чӣ кор мекунад"),
    "Сейчас Viggo использует открытые языковые модели, настроенные для учёбы. Параллельно мы обучаем собственную модель. Viggo может ошибаться, поэтому важные ответы проверяй по учебнику или у учителя.": (
        "Viggo currently uses open language models set up for studying. Meanwhile, we are training our own model. Viggo can make mistakes, so check important answers in a textbook or with a teacher.",
        "Ҳоло Viggo моделҳои забонии кушодаро истифода мебарад, ки барои таҳсил танзим шудаанд. Ҳамзамон мо модели худамонро таълим медиҳем. Viggo метавонад хато кунад, бинобар ин ҷавобҳои муҳимро аз китоби дарсӣ ё муаллим санҷ."),
    "Кто создал Viggo": (
        "Who created Viggo",
        "Viggo-ро кӣ сохтааст"),
    "Viggo создал Мухаммадамин — разработчик из Таджикистана и основатель проекта.": (
        "Viggo was created by Muhammadamin, a developer from Tajikistan and the founder of the project.",
        "Viggo-ро Муҳаммадамин — барномасоз аз Тоҷикистон ва асосгузори лоиҳа — сохтааст."),
    "Новости и видео": (
        "News and videos",
        "Хабарҳо ва видеоҳо"),
    "Попробовать Viggo": (
        "Try Viggo",
        "Viggo-ро санҷ"),
    "Условия": (
        "Terms",
        "Шартҳо"),
}
