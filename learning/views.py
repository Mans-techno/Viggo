import re
import asyncio
import json
import logging

from asgiref.sync import sync_to_async

from django.conf import settings
from django.db import transaction
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle

from accounts.views import SecureAPIView

from . import ai, daily, language, limits, onboarding, past, plugins, recall, subjects, topics
from .models import IMPORTANT_TOPIC, Attachment, Conversation, MemoryFact, Message, TopicProgress
from . import files as filetools

MAX_MESSAGE = 4000
# Задачи, которые Viggo даёт сам (первая задача, задача дня): их не оценивают и не перегенерируют
TASK_MODELS = (onboarding.FIRST_TASK_MODEL, daily.DAILY_TASK_MODEL)
MAX_FILES = 5
log = logging.getLogger("viggo.chat")


class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = ("id", "title", "subject", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ("id", "kind", "name", "mime", "size")


class MessageSerializer(serializers.ModelSerializer):
    attachments = AttachmentSerializer(many=True, read_only=True)
    first_task = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ("id", "role", "content", "created_at", "is_demo", "rating", "attachments", "first_task")

    def get_first_task(self, msg):
        return msg.model in TASK_MODELS


class FactSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemoryFact
        fields = ("id", "text", "source", "created_at")


class SendSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=MAX_MESSAGE, trim_whitespace=True, allow_blank=True, required=False, default="")
    attachments = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=MAX_FILES)

    def validate(self, data):
        if not data.get("content") and not data.get("attachments"):
            raise serializers.ValidationError({"content": "Напиши сообщение или прикрепи файл"})
        return data

    # Случайный id из приложения: повторная отправка того же сообщения не создаёт дубль
    client_id = serializers.RegexField(r"^[A-Za-z0-9-]{8,40}$", required=False, allow_blank=True)


def own_conversation(request, pk):
    # Всегда фильтруем по владельцу: чужой диалог = 404, а не 403
    return get_object_or_404(Conversation, pk=pk, user=request.user)


class ConversationListView(SecureAPIView):
    def get(self, request):
        qs = Conversation.objects.filter(user=request.user)[:200]
        return Response({"conversations": ConversationSerializer(qs, many=True).data})

    def post(self, request):
        s = ConversationSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        conv = s.save(user=request.user)
        return Response({"conversation": ConversationSerializer(conv).data}, status=status.HTTP_201_CREATED)


class ConversationDetailView(SecureAPIView):
    def patch(self, request, pk):
        conv = own_conversation(request, pk)
        s = ConversationSerializer(conv, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response({"conversation": s.data})

    def delete(self, request, pk):
        own_conversation(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MessagesView(SecureAPIView):
    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "chat"
            return [ScopedRateThrottle(), UserRateThrottle()]
        return super().get_throttles()

    def get(self, request, pk):
        conv = own_conversation(request, pk)
        # Последние 500: иначе в очень длинном диалоге новые сообщения не показывались бы
        msgs = list(conv.messages.prefetch_related("attachments").order_by("-created_at", "-id")[:500])[::-1]
        return Response({"conversation": ConversationSerializer(conv).data,
                         "messages": MessageSerializer(msgs, many=True).data})

    def post(self, request, pk):
        conv = own_conversation(request, pk)
        s = SendSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        text = s.validated_data["content"]
        client_id = s.validated_data.get("client_id", "")
        user = request.user
        user._plugins = plugins.from_request(request.data)  # включённые плагины приложения

        if client_id:
            # Повторная отправка (обрыв сети, двойное нажатие): возвращаем уже сохранённое
            prev = conv.messages.filter(role="user", client_id=client_id).first()
            if prev:
                answer = conv.messages.filter(role="assistant", id__gt=prev.id).order_by("id").first()
                if answer:
                    return Response(reply_payload(conv, prev, answer, []), status=status.HTTP_200_OK)
                return Response(reply_payload(conv, prev, answer_for(conv, user), []), status=status.HTTP_201_CREATED)

        stop = limits.blocked(user)
        if stop:  # лимит закончился — вопрос не сохраняем, ученик отправит его позже
            return Response(stop, status=status.HTTP_429_TOO_MANY_REQUESTS)

        att_ids = s.validated_data.get("attachments") or []
        files = list(Attachment.objects.filter(id__in=att_ids, user=user, message__isnull=True))
        if len(files) != len(set(att_ids)):
            return Response({"error": "Вложение не найдено. Прикрепи файл ещё раз."}, status=400)
        with transaction.atomic():
            user_msg = Message.objects.create(conversation=conv, role="user", content=text, client_id=client_id)
            Attachment.objects.filter(id__in=[a.id for a in files]).update(message=user_msg)
            if not conv.title:
                conv.title = (text or ("Фото" if files and files[0].kind == "image" else files[0].name))[:60]
                conv.save(update_fields=["title"])  # сразу: если связь оборвётся, диалог не останется без названия
            if conv.subject in ("", "other"):
                found = subjects.detect(" ".join([text] + [f"{a.name} {a.text[:2000]}" for a in files]))
                if found != conv.subject:
                    conv.subject = found
                    conv.save(update_fields=["subject"])
            learned = remember(user, text) if user.auto_memory else []
        if request.query_params.get("stream") == "1":
            return stream_answer(conv, user, user_msg, learned)
        bot_msg = answer_for(conv, user)
        return Response(reply_payload(conv, user_msg, bot_msg, learned), status=status.HTTP_201_CREATED)


MAX_TOPICS = 200


def context_for(conv, user):
    facts = list(user.memory.values_list("text", flat=True))
    user._topics = list(user.topics.filter(IMPORTANT_TOPIC)[:60])  # только важные темы — для подсказки модели
    user._known = list(user.topics.values_list("name", flat=True)[:80])  # все названия — чтобы не плодить дубли
    recent = recall.window(conv)
    history = [{"role": m.role, "content": with_files(m, full=(i == len(recent) - 1))} for i, m in enumerate(recent)]
    user._recent = recent
    return facts, history


def system_for(conv, user, facts, lang):
    """Подсказка модели: кто ученик, конспект этого диалога и, если ученик о нём спрашивает, прошлое из других диалогов."""
    said = [m.content for m in user._recent if m.role == "user"]
    try:
        before = past.context(user, conv, said, tight=sum(map(recall.size, user._recent)) > 9000)
    except Exception:  # память — дополнение: из-за неё ученик не должен остаться без ответа
        log.exception("Не удалось вспомнить прошлые диалоги")
        before = ""
    return recall.with_summary(ai.build_system_prompt(user, facts, user._topics, lang), conv) + before


def with_files(msg, full):
    """Текст сообщения + содержимое прикреплённых файлов. Старые файлы укорачиваем, чтобы не тратить контекст."""
    parts = [msg.content] if msg.content else []
    for a in msg.attachments.all():
        if a.kind == "image":
            # Само фото модель видит один раз, дальше — его описание (recall.describe_photos)
            parts.append(f"[Фото «{a.name}»]" + (f"\nЧто на фото:\n```\n{a.text}\n```" if a.text else ""))
        elif a.text:
            limit = 12000 if full else 2000
            body = a.text if len(a.text) <= limit else a.text[:limit] + "\n…(дальше файл обрезан)"
            parts.append(f"[Файл «{a.name}»]\n```\n{body}\n```")
        else:
            parts.append(f"[Файл «{a.name}»: текст не найден — возможно, это скан]")
    return "\n\n".join(parts) or "(пустое сообщение)"


def image_urls(msg):
    """Фото последнего сообщения в виде data:URL — для модели со зрением."""
    import base64
    return [f"data:{a.mime};base64,{base64.b64encode(bytes(a.data)).decode()}"
            for a in msg.attachments.all() if a.kind == "image" and a.data]


def stream_answer(conv, user, user_msg, learned):
    """Ответ модели по кусочкам: строки JSON (NDJSON), чтобы текст появлялся сразу, а не через 10 секунд.

    start → delta… → done (с сохранённым сообщением). Если поток где-то буферизуется,
    клиент всё равно получит те же строки разом в конце.
    """
    facts, history = context_for(conv, user)
    lang = language.reply_language(history, user.language)
    system = system_for(conv, user, facts, lang)
    photo_msg = recall.photo_message(user._recent, user_msg)
    images = image_urls(photo_msg) if photo_msg else []
    start = {"type": "start", "user_message": MessageSerializer(user_msg).data, "learned": learned}  # БД — до асинхронной части

    def line(obj):
        return (json.dumps(obj, ensure_ascii=False) + "\n").encode()

    def save(parts, result):
        reply = ai.clean_reply("".join(parts))
        demo = not reply
        if demo and getattr(conv, "_keep_old", False):
            return None  # «Ответить заново» не вышло: прошлый ответ остаётся на месте
        if demo:
            reply = ai.demo_reply(user, facts)
        elif result.get("cut"):
            reply += "\n\n_Ответ оборвался. Нажми «Ответить заново»._"
        msg = Message.objects.create(conversation=conv, role="assistant", content=reply,
                                     is_demo=demo, model=result.get("model", ""))
        drop_replaced(conv)
        conv.save(update_fields=["title", "subject", "updated_at"])
        if not demo:
            limits.record(user, result.get("usage") or limits.estimate(system, *[m["content"] if isinstance(m["content"], str) else "" for m in history], reply))
        return reply_payload(conv, user_msg, msg, learned)

    async def events():
        # Асинхронно: пока модель пишет ответ одному ученику, сервер отвечает другим
        yield line(start)
        parts, result = [], {}
        try:
            async for piece in ai.astream_in_language(system, history, result, lang, images=images, tools=plugins.tools_for(getattr(user, "_plugins", ()))):
                parts.append(piece)
                yield line({"type": "delta", "text": piece})
        except Exception:  # неожиданная ошибка посреди ответа — сохраняем то, что есть
            log.exception("Поток ответа прервался")
        payload = await sync_to_async(save)(parts, result)
        if payload is None:
            yield line({"type": "error", "error": REGENERATE_FAILED})
            return
        yield line({"type": "done", **payload})
        if payload["demo"]:
            return
        # После ответа (ученик уже видит его целиком) одновременно готовим память диалога к следующему вопросу
        # и отмечаем тему в памяти ученика: по очереди они могли бы не уложиться во время работы сервера
        jobs = [asyncio.wait_for(recall.after_answer(conv, photo_msg if images else None), 28)]
        batch = await sync_to_async(topics.claim)(user) if user.auto_memory else None
        if batch:  # накопилось несколько вопросов — разбираем их на темы одним запросом
            jobs.append(asyncio.wait_for(ai.analyze_turns(batch[2], user._known, getattr(user, "language", "ru") or "ru"), 25))
        elif not user.auto_memory:
            await sync_to_async(topics.skip_to_now)(user)
        done = await asyncio.gather(*jobs, return_exceptions=True)
        for what, e in zip(("диалога", "о темах"), done):
            if isinstance(e, Exception):
                log.warning("Не удалось обновить память %s: %s", what, type(e).__name__)
        if not batch:
            return
        found = None if isinstance(done[1], BaseException) else done[1]
        if found is None:
            await sync_to_async(topics.give_back)(user, batch[0], batch[1])
        for item in found or ():
            try:
                topic = await sync_to_async(record_topic)(user, item)
                yield line({"type": "topic", "topic": TopicSerializer(topic).data})
            except Exception:
                log.warning("Не удалось обновить память о темах", exc_info=True)

    resp = StreamingHttpResponse(events(), content_type="application/x-ndjson; charset=utf-8", status=201)
    resp["Cache-Control"] = "no-cache, no-transform"
    resp["X-Accel-Buffering"] = "no"
    return resp


def answer_for(conv, user):
    """Спрашивает модель по истории диалога и сохраняет ответ (или демо, если модель недоступна)."""
    facts, history = context_for(conv, user)
    lang = language.reply_language(history, user.language)
    reply, model_id = ai.ask_in_language(system_for(conv, user, facts, lang), history, lang)
    demo = reply is None
    if demo and getattr(conv, "_keep_old", False):
        return None
    if demo:
        reply = ai.demo_reply(user, facts)
    msg = Message.objects.create(conversation=conv, role="assistant", content=reply, is_demo=demo, model=model_id)
    drop_replaced(conv)
    conv.save(update_fields=["title", "subject", "updated_at"])
    if not demo:
        limits.record(user, limits.estimate(*[m["content"] if isinstance(m["content"], str) else "" for m in history], reply) + 1500)
    return msg


REGENERATE_FAILED = "Viggo сейчас не может ответить заново. Прошлый ответ сохранён, попробуй чуть позже."


def drop_replaced(conv):
    """Новый ответ сохранён — прошлый, который просили заменить, больше не нужен."""
    old = getattr(conv, "_replace_id", None)
    if old:
        conv.messages.filter(pk=old).delete()


def reply_payload(conv, user_msg, bot_msg, learned):
    return {
        "user_message": MessageSerializer(user_msg).data,
        "assistant_message": MessageSerializer(bot_msg).data,
        "learned": learned,
        "demo": bot_msg.is_demo,
        "conversation": ConversationSerializer(conv).data,
    }


class RegenerateView(SecureAPIView):
    """Заново ответить на последний вопрос: последний ответ Viggo заменяется новым."""
    throttle_scope = "chat"

    def get_throttles(self):
        return [ScopedRateThrottle(), UserRateThrottle()]

    def post(self, request, pk):
        conv = own_conversation(request, pk)
        request.user._plugins = plugins.from_request(request.data)
        stop = limits.blocked(request.user)
        if stop:
            return Response(stop, status=status.HTTP_429_TOO_MANY_REQUESTS)
        last = conv.messages.order_by("-created_at", "-id").first()
        if last is None or last.model in TASK_MODELS:  # задачу от Viggo не перегенерируем
            return Response({"error": "В диалоге пока нет вопросов"}, status=400)
        if last.role == "assistant":
            conv._replace_id, conv._keep_old = last.id, not last.is_demo  # удалим, только когда новый ответ готов: иначе при сбое пропал бы и старый
        user_msg = conv.messages.filter(role="user").order_by("-created_at", "-id").first()
        if user_msg is None:
            return Response({"error": "В диалоге пока нет вопросов"}, status=400)
        if request.query_params.get("stream") == "1":
            return stream_answer(conv, request.user, user_msg, [])
        bot_msg = answer_for(conv, request.user)
        if bot_msg is None:
            return Response({"error": REGENERATE_FAILED}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(reply_payload(conv, user_msg, bot_msg, []), status=status.HTTP_201_CREATED)


TASK_RE = re.compile(r"(^|\n)\s*(дана|дано|даны|напиши|напишите|реализуй|реализуйте|найди|найдите|given|write a|return|function|def |class |select |```)", re.I)


def worth_remembering(text):
    """Запоминаем то, что ученик рассказал о себе, а не условия задач и код."""
    t = text.strip()
    if len(t) > 400 or t.count("\n") > 4:
        return False
    if TASK_RE.search(t) or re.search(r"[{};=<>]{2,}|\w+\(.*\)", t):
        return False
    return True


def remember(user, text):
    learned = []
    if not worth_remembering(text):
        return learned
    for key, fact in ai.extract_facts(text):
        if key:
            user.memory.filter(key=key).delete()  # имя или возраст бывают одни: заменяем старое
        elif user.memory.filter(text__iexact=fact).exists():
            continue
        if user.memory.count() >= ai.MAX_FACTS:
            # Сначала забываем самый старый автоматический факт; добавленные вручную не трогаем
            oldest = user.memory.filter(source="auto").order_by("created_at").first()
            if oldest is None:
                break
            oldest.delete()
        MemoryFact.objects.create(user=user, key=key, text=fact, source="auto")
        learned.append(fact)
    return learned


class TopicSerializer(serializers.ModelSerializer):
    status = serializers.CharField(read_only=True)
    subject_name = serializers.SerializerMethodField()

    class Meta:
        model = TopicProgress
        fields = ["id", "name", "subject", "subject_name", "status", "asked", "understood", "mistakes",
                  "last_mistake", "updated_at"]

    def get_subject_name(self, obj):
        return subjects.NAMES.get(obj.subject, "Другое")


def record_topic(user, found):
    """Сохраняет итог разбора вопроса в память ученика о темах."""
    key = found["topic"].lower()
    topic = user.topics.filter(key=key).first()
    if topic is None:
        if user.topics.count() >= MAX_TOPICS:
            # забываем сначала давний разовый вопрос, и только если таких нет — давнюю важную тему
            old = user.topics.exclude(IMPORTANT_TOPIC).order_by("updated_at").first() or user.topics.order_by("updated_at").first()
            old.delete()
        topic = TopicProgress(user=user, key=key, name=found["topic"], subject=found["subject"])
    if found["signal"] == "understood":
        topic.understood += 1
    elif found["signal"] == "mistake":
        topic.mistakes += 1
        topic.last_mistake = found["mistake"] or topic.last_mistake
    else:
        topic.asked += 1
    topic.save()
    return topic


class TopicsView(SecureAPIView):
    def get(self, request):
        return Response({"topics": TopicSerializer(request.user.topics.filter(IMPORTANT_TOPIC), many=True).data})

    def delete(self, request):
        request.user.topics.all().delete()
        topics.skip_to_now(request.user)  # и старые вопросы заново не разбираем
        return Response(status=204)


class TopicItemView(SecureAPIView):
    def delete(self, request, pk):
        get_object_or_404(TopicProgress, pk=pk, user=request.user).delete()
        return Response(status=204)


class MemoryView(SecureAPIView):
    def get(self, request):
        return Response({"facts": FactSerializer(request.user.memory.all(), many=True).data})

    def post(self, request):
        text = str(request.data.get("text", "")).replace("\x00", "").strip()[:200]
        if len(text) < 2:
            return Response({"error": "Напиши факт хотя бы из двух символов"}, status=400)
        if request.user.memory.count() >= ai.MAX_FACTS:
            return Response({"error": f"В памяти не больше {ai.MAX_FACTS} фактов. Удали ненужные."}, status=400)
        fact = MemoryFact.objects.create(user=request.user, text=text, source="manual")
        return Response({"fact": FactSerializer(fact).data}, status=201)

    def delete(self, request):
        # «Очистить память» забывает факты, темы с ошибками и то, что было в прошлых диалогах (сами диалоги остаются в списке)
        type(request.user).objects.filter(pk=request.user.pk).update(forget_before=timezone.now())
        request.user.memory.all().delete()
        request.user.topics.all().delete()
        topics.skip_to_now(request.user)  # и старые вопросы заново не разбираем
        return Response(status=204)


class MemoryItemView(SecureAPIView):
    def delete(self, request, pk):
        get_object_or_404(MemoryFact, pk=pk, user=request.user).delete()
        return Response(status=204)


class ClearHistoryView(SecureAPIView):
    def delete(self, request):
        request.user.conversations.all().delete()
        return Response(status=204)


class ModelStatusView(SecureAPIView):
    def get(self, request):
        return Response({"name": settings.MODEL_NAME, "version": settings.MODEL_VERSION,
                         "online": ai.model_online()})


class ProgressView(SecureAPIView):
    """Прогресс ученика: только настоящие данные из его диалогов, без выдуманных цифр."""

    def get(self, request):
        from datetime import timedelta
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        from django.db.models import Count, Max
        from django.db.models.functions import TruncDate
        from django.utils import timezone

        try:
            tz = ZoneInfo(request.query_params.get("tz") or settings.TIME_ZONE)
        except (ZoneInfoNotFoundError, ValueError):
            tz = ZoneInfo(settings.TIME_ZONE)
        user = request.user
        convs = Conversation.objects.filter(user=user)

        # Старым диалогам без предмета определяем его по названию один раз
        for c in convs.filter(subject=""):
            c.subject = subjects.detect(c.title)
            Conversation.objects.filter(pk=c.pk).update(subject=c.subject)

        questions = Message.objects.filter(conversation__user=user, role="user")
        per_day = dict(questions.annotate(day=TruncDate("created_at", tzinfo=tz))
                       .values_list("day").annotate(n=Count("id")).values_list("day", "n"))
        today = timezone.now().astimezone(tz).date()
        days = [{"date": (today - timedelta(days=i)).isoformat(), "questions": per_day.get(today - timedelta(days=i), 0)}
                for i in range(13, -1, -1)]

        # Серия: дни подряд с вопросами, заканчивая сегодня (или вчера, если сегодня ещё не занимался)
        active = set(per_day)
        current, day = 0, today if today in active else today - timedelta(days=1)
        while day in active:
            current += 1
            day -= timedelta(days=1)
        best, run, prev = 0, 0, None
        for d in sorted(active):
            run = run + 1 if prev and d - prev == timedelta(days=1) else 1
            best, prev = max(best, run), d

        by_subject = (questions.values("conversation__subject")
                      .annotate(n=Count("id"), convs=Count("conversation", distinct=True), last=Max("created_at"))
                      .order_by("-n"))
        subj = [{"key": r["conversation__subject"] or "other", "name": subjects.NAMES.get(r["conversation__subject"] or "other", "Другое"),
                 "questions": r["n"], "conversations": r["convs"], "last": r["last"]} for r in by_subject]

        recent = ConversationSerializer(convs.order_by("-updated_at")[:6], many=True).data
        return Response({
            "totals": {"questions": sum(per_day.values()), "conversations": convs.count(), "active_days": len(active)},
            "streak": {"current": current, "best": best},
            "week": {"questions": sum(d["questions"] for d in days[-7:])},
            "days": days,
            "subjects": subj,
            "recent": recent,
            "subject_names": subjects.NAMES,
            "topics": TopicSerializer(user.topics.filter(IMPORTANT_TOPIC)[:60], many=True).data,
        })



class UploadView(SecureAPIView):
    """Принимает вложение. Фото и файлы ждут отправки сообщения; голосовое сразу становится текстом."""
    parser_classes = [MultiPartParser]

    def get_throttles(self):
        self.throttle_scope = "chat"
        return [ScopedRateThrottle(), UserRateThrottle()]

    def post(self, request):
        f = request.FILES.get("file")
        if not f:
            return Response({"error": "Файл не получен. Попробуй ещё раз."}, status=400)
        if f.size > filetools.MAX_UPLOAD:
            return Response({"error": "Файл больше 4 МБ. Сожми его или пришли часть."}, status=413)
        name = filetools.safe_name(f.name)
        mime = (f.content_type or "application/octet-stream")[:100]
        try:
            raw = f.read()
            if looks_like_image(raw[:16]) and not (mime.startswith("image/") or name.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif"))):
                ext = ".jpg" if raw[:3] == b"\xff\xd8\xff" else ".png" if raw[:4] == b"\x89PNG" else ".gif" if raw[:4] == b"GIF8" else ".webp"
                mime, name = {".jpg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}[ext], (name or "photo") + ext
            if name.lower().endswith((".heic", ".heif")) or mime in ("image/heic", "image/heif"):
                raise filetools.Rejected("Фото в формате HEIC пока не открывается. Сделай скриншот фото или выбери JPG.")
            kind = filetools.kind_of(name, mime)
            if kind == "audio":
                lang = str(request.data.get("language", ""))
                text = ai.transcribe(raw, name, mime, lang if lang in ("ru", "en", "tg", "uz") else None)
                if text is None:
                    return Response({"error": "Не получилось распознать голосовое. Попробуй ещё раз или напиши текстом."}, status=502)
                if not text:
                    return Response({"error": "В записи не слышно слов. Говори чуть громче и ближе к микрофону."}, status=422)
                return Response({"transcript": text[:MAX_MESSAGE]})
            # Неотправленные вложения старше суток — мусор: убираем
            from datetime import timedelta
            from django.utils import timezone
            request.user.attachments.filter(message__isnull=True,
                                            created_at__lt=timezone.now() - timedelta(days=1)).delete()
            if kind == "image":
                if f.size > filetools.MAX_IMAGE:
                    return Response({"error": "Фото слишком большое. Попробуй другое."}, status=413)
                if not looks_like_image(raw):
                    raise filetools.Rejected("Это не похоже на фото. Подойдут JPG, PNG и WebP.")
                att = Attachment.objects.create(user=request.user, kind="image", name=name, mime=mime,
                                                size=len(raw), data=raw)
            else:
                text = filetools.extract_text(name, raw)
                att = Attachment.objects.create(user=request.user, kind="file", name=name, mime=mime,
                                                size=len(raw), text=text)
        except filetools.Rejected as e:
            return Response({"error": str(e)}, status=415)
        data = AttachmentSerializer(att).data
        if att.kind == "file" and not att.text:
            data["warning"] = "В файле не нашлось текста (возможно, это скан). Viggo увидит только название."
        return Response({"attachment": data}, status=201)


def looks_like_image(raw):
    return raw[:3] == b"\xff\xd8\xff" or raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:4] == b"GIF8" or \
        (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP")


class AttachmentView(SecureAPIView):
    """Отдаёт фото только владельцу. Файлы не отдаём обратно — у ученика они и так есть."""

    def get(self, request, pk):
        from django.http import HttpResponse
        att = get_object_or_404(Attachment, pk=pk, user=request.user, kind="image")
        resp = HttpResponse(bytes(att.data), content_type=att.mime)
        resp["Cache-Control"] = "private, max-age=86400"
        resp["X-Content-Type-Options"] = "nosniff"
        return resp

    def delete(self, request, pk):
        get_object_or_404(Attachment, pk=pk, user=request.user, message__isnull=True).delete()
        return Response(status=204)



class AppVersionView(SecureAPIView):
    """Последняя версия приложений: приложение сравнивает со своей и предлагает обновиться."""
    permission_classes = []
    authentication_classes = []

    def get(self, request):
        import re as _re
        from pages.views import latest_release
        rel = latest_release()
        num = _re.search(r"(\d+)$", rel.get("version", "") or "")
        return Response({"version": rel.get("version", ""), "build": int(num.group(1)) if num else None,
                         "android": (rel.get("android") or {}).get("url"), "windows": (rel.get("windows") or {}).get("url"),
                         "page": request.build_absolute_uri("/download/"),
                         "google": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
                         # Идентификатор не секретный: он виден в адресе страницы входа Google
                         "google_android": settings.GOOGLE_CLIENT_ID if settings.GOOGLE_ANDROID else ""})


class RateView(SecureAPIView):
    """👍/👎 под ответом Viggo. Хорошие ответы потом идут в набор данных для обучения своей модели."""

    def post(self, request, pk):
        from django.utils import timezone
        msg = get_object_or_404(Message.objects.exclude(model__in=TASK_MODELS),
                                pk=pk, conversation__user=request.user, role="assistant", is_demo=False)
        try:
            value = int(request.data.get("value", 0))
        except (TypeError, ValueError):
            value = 99
        if value not in (-1, 0, 1):
            return Response({"error": "Оценка должна быть 1, -1 или 0"}, status=400)
        msg.rating = value
        msg.rated_at = timezone.now() if value else None
        msg.save(update_fields=["rating", "rated_at"])
        from . import dataset
        dataset.snapshot(msg)  # копия для обучения переживёт удаление диалога
        return Response({"id": msg.id, "rating": msg.rating})


def is_owner(user):
    return bool(user.is_authenticated and (user.is_staff or (user.email or "").lower() in settings.VIGGO_OWNER_EMAILS))


class OwnerStatsView(SecureAPIView):
    """Сколько людей пользуется Viggo. Только числа и только для владельца."""

    def get(self, request):
        if not is_owner(request.user):
            return Response({"error": "Нет доступа"}, status=403)
        from . import stats
        return Response(stats.summary())


class TrainingStatsView(SecureAPIView):
    """Сколько оценённых ответов набралось. Только для владельца Viggo."""

    def get(self, request):
        if not is_owner(request.user):
            return Response({"error": "Нет доступа"}, status=403)
        from . import dataset
        return Response(dataset.stats())


class TrainingLinkView(SecureAPIView):
    """Одноразовая ссылка на 10 минут: файл скачивается в обычном браузере, а не внутри приложения."""

    def post(self, request):
        if not is_owner(request.user):
            return Response({"error": "Нет доступа"}, status=403)
        from . import dataset
        token = dataset.sign(request.user.id)
        return Response({"url": request.build_absolute_uri("/api/training/export/?t=" + token)})


class TrainingExportView(SecureAPIView):
    """Скачать набор данных в формате JSONL (сообщения как у OpenAI/Unsloth). Вход — по подписанной ссылке."""
    permission_classes = []
    authentication_classes = []

    def get(self, request):
        from django.http import HttpResponse
        from accounts.models import User
        from . import dataset
        uid = dataset.unsign(request.GET.get("t", ""))
        user = User.objects.filter(pk=uid).first() if uid else None
        if not user or not is_owner(user):
            return HttpResponse("Ссылка устарела. Получи новую в приложении: Настройки → Данные для обучения.", status=403,
                                content_type="text/plain; charset=utf-8")
        body = dataset.export_jsonl(include_bad=request.GET.get("bad") == "1")
        resp = HttpResponse(body, content_type="application/x-ndjson; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="viggo-dataset.jsonl"'
        resp["Cache-Control"] = "no-store"
        return resp


class UsageView(SecureAPIView):
    """Сколько лимита израсходовано: проценты за 24 часа и за неделю и когда обновится."""

    def get(self, request):
        return Response(limits.state(request.user))


class OnboardingSerializer(serializers.Serializer):
    subject = serializers.ChoiceField(choices=list(onboarding.SUBJECTS))
    level = serializers.ChoiceField(choices=list(onboarding.LEVELS))
    goal = serializers.ChoiceField(choices=list(onboarding.GOALS))


class OnboardingView(SecureAPIView):
    """Первый запуск: ответы на три вопроса → профиль, память и диалог с первой задачей."""

    def post(self, request):
        s = OnboardingSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if not onboarding.needs_onboarding(request.user):
            return Response({"error": "Первый запуск уже пройден"}, status=409)
        conv = onboarding.complete(request.user, **s.validated_data)
        from accounts.serializers import UserSerializer
        return Response({"conversation": ConversationSerializer(conv).data,
                         "user": UserSerializer(request.user).data}, status=status.HTTP_201_CREATED)


class DailyTaskView(SecureAPIView):
    """Задача дня. GET — текст для уведомления телефона, POST — диалог с задачей (одна в день)."""
    throttle_scope = "chat"

    def get_throttles(self):
        if self.request.method == "POST":  # здесь может отвечать модель
            return [ScopedRateThrottle(), UserRateThrottle()]
        return super().get_throttles()

    def get(self, request):
        return Response(daily.preview(request.user, daily.zone(request.query_params.get("tz"))))

    def post(self, request):
        if onboarding.needs_onboarding(request.user):
            return Response({"error": "Сначала первый запуск"}, status=409)
        conv, created = daily.create(request.user, daily.zone(request.data.get("tz")))
        return Response({"conversation": ConversationSerializer(conv).data, "created": created},
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
