"""На каком языке отвечать ученику.

Решает код, а не модель: небольшие модели путаются, когда подсказка на русском, а диалог на разных языках.
Порядок: просьба ученика («отвечай на таджикском») → язык, выбранный в настройках.
Если в настройках «Авто»: язык последнего сообщения → язык прошлых сообщений (если последнее — код или «ок») → русский.
"""
import re

# Код, формулы, ссылки и содержимое файлов о языке ученика ничего не говорят
NOISE = re.compile(r"```.*?(?:```|$)|`[^`\n]*`|\$\$.*?\$\$|\$[^$\n]*\$|https?://\S+|\[(?:Файл|Фото) «[^»]*»[^\]]*\]", re.S)
WORD = re.compile(r"[^\W\d_]+(?:['’ʻ-][^\W\d_]+)*")
TG_LETTERS = re.compile(r"[қғҳҷӯӣ]", re.I)


def _set(s):
    return frozenset(s.split())


RU = _set("что как это почему зачем где когда какой какая какие кто мне меня мой моя мои ты тебя для при если или но "
          "чтобы можно нужно надо есть нет был была было будет объясни объясните расскажи напиши реши помоги покажи скажи "
          "сделай привет здравствуй здравствуйте спасибо пожалуйста понял поняла понятно понимаю хочу могу учу изучаю "
          "такое чем его её их они мы вы вот уже ещё еще тоже только очень работает значит отличается пример и в на с не "
          "по к у из за от до я то же так все всё этот эта эти вопрос первый второй давай дальше продолжай короче почти снова опять сейчас потом тогда правильно неправильно ответ ошибка задача ладно конечно")
RU_LETTERS = re.compile(r"[ыщьц]", re.I)  # в таджикской азбуке этих букв нет
# Таджикский часто набирают на русской клавиатуре: «чи хел», «фахмон», «мефахмам»
TG = _set("ман ту кисти кистӣ хели хелӣ кучо куҷо номат шумо чист чи чӣ кадом чанд чаро чаронки аст нест ҳаст хаст буд ва барои бароям бо ки ин аз дар ба ё агар "
          "лутфан салом ассалом рахмат раҳмат ташаккур фаҳмон фахмон фаҳмондед фахмондед бигӯ бигу гӯй гуй навис нависед деҳ дех "
          "диҳед дихед мехоҳам мехохам метавонам метавонӣ метавони мумкин лозим лозимаст чӣтавр чихел хел тавр кор кун кунам кунед "
          "намефаҳмам намефахмам мефаҳмам мефахмам нафаҳмидам нафахмидам ҳал хал масъала мавзӯъ мавзуъ дарс забон забони мисол "
          "инро онро маро туро мо онҳо онхо ҳама хама ҳам хам боз хуб нағз нагз ҳа кӯмак кумак ёрӣ ёри")
# Разговорный таджикский, как пишут в чатах: «чхел чура», «чии?», «нашид», «майлаш». Русских слов здесь нет
TG_SLANG = _set("чхел чхели чхелай чихели чихелӣ чихелай чихелед чура ҷура ҷӯра чӯра чии чиии чи чикор чиба барои-чи нашид нашиди "
                "нашуд шид мешад мешава намешад намешава намешавад мебошад майлаш майлаш-да нағзай нагзай нагзам нағзам "
                "бачаҳо бачахо ақа додар додарам дӯст дуст дӯстам дустам хубам хубӣ шумоён хамту ҳамту хамин ҳамин хозир ҳозир "
                "фахмидам фаҳмидам фахмиди фаҳмидӣ нафахмиди нафаҳмидӣ намедонам медонӣ медони намедони гуфтам гуфти мегӯй мегуй "
                "мегӯям мегуям канӣ биё инҷо инчо онҷо ончо ростӣ бисёр бисьёр зӯр ростӣ хайрият саломат хестӣ "
                "ассалому алейкум ваалейкум саломалейкум")
TG |= TG_SLANG
TG_VERB = re.compile(r"^(?:на)?ме[а-яёқғҳҷӯӣ]{2,}(?:ад|анд|ам|ӣ|ем|ед)$")
TG_STRONG = _set("ман шумо чист чаро аст нест ҳаст хаст барои бароям лутфан салом рахмат фахмон фахмондед навис мехохам хели кучо "
                 "метавонам метавони намефахмам мефахмам нафахмидам масъала мавзуъ дарс мисол инро онро маро кумак чихел")
TG_STRONG |= TG_SLANG
# Без слов, которые есть в SQL и коде (from, where, and, for, if…)
EN = _set("what how why who when the a an i me my you your we it its this that these those are was were do does did can could "
          "would should will have has please explain help tell show write give need want learn understand don't doesn't "
          "can't i'm it's hello hi hey thanks thank of to but because about there which solve example mean means yes")
UZ = _set("nima nega qanday qanaqa qachon menga mening sizga uchun bilan emas kerak bo'ladi qilish tushuntir tushunmadim "
          "yordam ber bering rahmat iltimos haqida misol degani")

NAMES = {
    "ru": r"русск\w*|russian|русӣ|руси",
    "en": r"английск\w*|english|англисӣ|англиси",
    "tg": r"таджикск\w*|tajik|тоҷикӣ|точики|тоҷики|точикӣ",
}
REQUESTS = {
    code: re.compile(
        rf"\b(?:отвечай|отвечайте|ответь|говори|пиши|общайся|общаемся|объясняй|объясни|расскажи|продолжай|продолжим|давай)\b"
        rf"[^.!?\n]{{0,40}}?\b(?:на\s+|по[-\s]?)(?:{names})"
        rf"|\b(?:на\s+|по[-\s]?)(?:{names})(?:\s+языке)?\s+(?:отвечай|ответь|говори|пиши|объясни|объясняй|расскажи)\b"
        rf"|\b(?:answer|reply|respond|speak|talk|explain|continue)\b[^.!?\n]{{0,40}}?\bin\s+(?:{names})"
        rf"|\b(?:ба|бо)\s+(?:забони\s+)?(?:{names})\s+(?:ҷавоб|чавоб|гап|навис|фаҳмон|фахмон|гӯй|гуй|сухан)", re.I)
    for code, names in NAMES.items()
}
# Уроки языка и переводы: ответ законно начинается с чужого языка, перепроверять его нельзя
LESSON = re.compile(r"перев[её]?[дсо]|translat|тарҷума|тарчума|английск|english|англис|русск|russian|таджикск|tajik|тоҷик|точик|"
                    r"язык|language|забон|present|past simple|perfect|grammar|грамматик", re.I)


def words(text):
    return [w.lower().replace("’", "'").replace("ʻ", "'") for w in WORD.findall(NOISE.sub(" ", text or ""))]


def detect(text):
    """'ru' | 'en' | 'tg' | 'uz' | 'other' или None, если по тексту не понять (код, «ок», одно слово)."""
    ws = words(text)
    if not ws:
        return None
    cyr = [w for w in ws if re.search(r"[а-яёқғҳҷӯӣў]", w)]
    if cyr:
        ru = sum(w in RU or bool(RU_LETTERS.search(w)) for w in cyr)
        tg = sum(w in TG or bool(TG_VERB.match(w)) for w in cyr)
        letters = sum(bool(TG_LETTERS.search(w)) for w in cyr)
        en = sum(w in EN for w in ws)
        if en >= 4 and en > 2 * len(cyr) and not ru and not tg:
            return "en"  # английский текст, в котором процитировано русское слово
        if any("ў" in w for w in cyr):
            return "uz"
        if letters and letters + tg > ru:
            return "tg"
        if any(w in TG_SLANG for w in cyr) and tg >= ru:
            return "tg"  # «нашиди короче»: слово из русского не мешает
        if tg > ru and (any(w in TG_STRONG for w in cyr) or (tg >= 2 and not ru)):
            return "tg"
        return "ru" if ru or len(cyr) >= 3 else None
    if any(re.search(r"[^\x00-\u024f]", w) for w in ws):
        return "other"  # арабица и другие письменности
    en, uz = sum(w in EN for w in ws), sum(w in UZ for w in ws)
    if uz and uz >= en:
        return "uz"
    return "en" if en else None


def requested(text):
    """Язык, на котором ученик прямо попросил отвечать."""
    clean = NOISE.sub(" ", text or "")
    return next((code for code, rx in REQUESTS.items() if rx.search(clean)), None)


def reply_language(history, setting="auto"):
    """history: [{'role', 'content'}] от старых к новым. setting — «Язык ответов» из настроек ученика."""
    texts = [m["content"] for m in history if m["role"] == "user" and isinstance(m["content"], str)][::-1]
    langs = [detect(t) for t in texts]
    for i, text in enumerate(texts):
        asked = requested(text)
        if asked:
            # Просьба действует, пока ученик сам не перешёл на третий язык
            if all(lang in (None, asked, langs[i]) for lang in langs[:i]):
                return asked
            break
    if setting in ("ru", "en", "tg"):
        return setting  # ученик выбрал язык сам: отвечаем на нём, на каком бы языке он ни писал
    known = next((lang for lang in langs if lang), None)
    if known:
        return known
    # Одни незнакомые слова (сленг, сокращения): пусть язык поймёт сама модель
    return "auto-ru" if texts and re.search(r"[а-яё]{3}", " ".join(words(texts[0]))) else "ru"


RULES = {
    "ru": "ЯЗЫК ОТВЕТА — РУССКИЙ. Весь ответ, включая заголовки, пояснения и вопрос в конце, пиши только по-русски, даже если "
          "раньше в диалоге были другие языки.",
    "en": "REPLY LANGUAGE — ENGLISH. Write the whole reply, including headings, explanations and the final question, only in "
          "English, even though these instructions are in Russian and earlier messages may be in other languages. Translate "
          "any ready-made phrases from the instructions into English.",
    "tg": "ЗАБОНИ ҶАВОБ — ТОҶИКӢ. Тамоми ҷавобро, аз ҷумла сарлавҳаҳо, шарҳ ва саволи охирро, танҳо бо забони тоҷикӣ бо алифбои "
          "кириллӣ (бо ҳарфҳои қ, ғ, ҳ, ҷ, ӯ, ӣ) навис, ҳарчанд ин дастурҳо бо русӣ навишта шудаанд. Ба хонанда «ту» гӯй.\n"
          "(Отвечай целиком на таджикском языке кириллицей. Не переходи на русский, узбекский или персидский арабским письмом; "
          "готовые фразы из инструкций переведи на таджикский.)",
    "uz": "JAVOB TILI — O‘ZBEKCHA. Butun javobni faqat o‘zbek tilida, o‘quvchi yozgan alifboda yoz. "
          "(Отвечай целиком на узбекском, тем же алфавитом, что и ученик.)",
    "other": "REPLY LANGUAGE: exactly the language and script of the student's last message, for the whole reply. "
             "(Отвечай на том же языке, на котором написано последнее сообщение ученика.)",
}
COMMON = ("Код, команды и общепринятые термины (JOIN, map, Present Perfect) не переводи. Если ученик просит перевод или текст на "
          "другом языке, сам этот текст дай на нужном языке, а пояснения — на языке ответа.")
NOTES = {
    "ru": "(Ответь на русском языке.)", "en": "(Reply in English.)", "tg": "(Бо забони тоҷикӣ ҷавоб деҳ.)",
    "uz": "(O‘zbek tilida javob ber.)", "other": "(Reply in the language of this message.)",
}


# Как ученики пишут в чатах: без этого небольшая модель не понимает сленг и отвечает невпопад
TG_CHAT = ("Ученики часто пишут по-таджикски разговорно, русскими буквами и с сокращениями: «чхел», «чи хел», «чихели чура» — «как дела, "
           "друг?»; «чии?», «чи?» — «что?», человек не понял или переспрашивает; «нашид», «нашуд» — «не получилось»; «мешад» — «можно, "
           "получится»; «майлаш» — «ладно»; «нағз» — «хорошо»; «рахмат» — «спасибо»; «короче» — просто вставное слово. Пойми смысл и "
           "ответь на него правильным, простым таджикским.\n"
           "Примеры: «Чхел чура» → «Нағз, раҳмат! Худат чӣ хел? Имрӯз чиро меомӯзем?»; «Чии?» → «Бубахш, нофаҳмо гуфтам. Чиро аниқ кунам?»; "
           "«Нашиди» → «Ҳеҷ гап не, якҷоя ҳал мекунем. Чӣ нашуд?»")
AUTO = ("ЯЗЫК ОТВЕТА: тот, на котором написано последнее сообщение ученика. Обычные русские слова и термины — отвечай по-русски. "
        "Если слова не русские, это, скорее всего, разговорный таджикский русскими буквами — отвечай по-таджикски. "
        "Если понять нельзя, отвечай на {name} языке.")
IN_LANG = {"ru": "русском", "en": "английском", "tg": "таджикском"}


def rule(lang):
    if lang.startswith("auto-"):
        return AUTO.format(name=IN_LANG[lang[5:]]) + "\n" + TG_CHAT + "\n" + COMMON
    if lang == "tg":
        return RULES["tg"] + "\n" + TG_CHAT + "\n" + COMMON
    return RULES.get(lang, RULES["ru"]) + "\n" + COMMON


def with_note(history, lang, strict=False):
    """Напоминание о языке в последнем сообщении: его модель читает прямо перед ответом. В базу не сохраняется."""
    if not history or history[-1]["role"] != "user" or not isinstance(history[-1]["content"], str):
        return history
    if lang.startswith("auto-"):
        lang = "other"
    note = NOTES.get(lang, NOTES["ru"]) + ("\n" + RULES.get(lang, RULES["ru"]) if strict else "")
    return history[:-1] + [{**history[-1], "content": history[-1]["content"] + "\n\n" + note}]


def can_check(history, lang):
    """Проверять ли язык ответа: не на уроках языка и только для языков, которые надёжно различаем."""
    last = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    return lang in ("ru", "en", "tg") and isinstance(last, str) and not LESSON.search(NOISE.sub(" ", last))


def is_wrong(text, lang):
    """Начало ответа явно не на том языке. Сомневаемся — считаем, что всё в порядке."""
    ws = words(text)
    if len(ws) < 6:
        return False
    cyr = sum(bool(re.search(r"[а-яёқғҳҷӯӣў]", w)) for w in ws)
    arabic = sum(bool(re.search(r"[\u0600-\u06ff]", w)) for w in ws)
    if arabic > len(ws) / 2:
        return True
    en, ru = sum(w in EN for w in ws), sum(w in RU for w in ws)
    tajik = sum(bool(TG_LETTERS.search(w)) or w in TG_STRONG for w in ws)
    if lang == "en":
        return cyr > len(ws) * 0.6
    if cyr < len(ws) * 0.3 and en >= 4:
        return True
    if lang == "ru":
        return tajik >= 3 and tajik > ru
    return tajik == 0 and ru >= 3
