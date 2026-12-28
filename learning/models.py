from django.conf import settings
from django.db import models


class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=80, blank=True)
    subject = models.CharField(max_length=40, blank=True)  # тема диалога: программирование, математика...
    # Конспект старой части диалога: модель видит его вместо сообщений, которые уже не помещаются (learning/recall.py).
    # db_default — чтобы предыдущая версия сайта могла создавать диалоги, пока новая ещё выкладывается
    summary = models.TextField(blank=True, default="", db_default="")
    summary_upto = models.BigIntegerField(default=0, db_default=0)  # id последнего сообщения, вошедшего в конспект
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"])]


class Message(models.Model):
    ROLES = (("user", "user"), ("assistant", "assistant"))
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=ROLES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_demo = models.BooleanField(default=False)  # демо-ответ, когда модель не в сети: не уходит в контекст
    model = models.CharField(max_length=100, blank=True)  # какая модель ответила
    client_id = models.CharField(max_length=40, blank=True, db_index=True)  # защита от двойной отправки
    rating = models.SmallIntegerField(default=0)  # оценка ученика: 1 = 👍, -1 = 👎, 0 = нет
    rated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]


class MemoryFact(models.Model):
    """То, что Viggo помнит о пользователе между диалогами."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memory")
    key = models.CharField(max_length=30, blank=True)  # имя, возраст, уровень... пусто = свободный факт
    text = models.CharField(max_length=200)
    source = models.CharField(max_length=10, default="auto")  # auto или manual
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


# Важная тема: в ней ошибались, её уже поняли или спрашивали о ней не меньше трёх раз.
# Разовые вопросы хранятся тихо (чтобы заметить повтор), но не попадают ни в подсказку модели, ни в «Прогресс».
IMPORTANT_TOPIC = models.Q(mistakes__gt=0) | models.Q(understood__gt=0) | models.Q(asked__gte=3)


class TopicProgress(models.Model):
    """Учебная тема в памяти ученика: что он спрашивал, что понял и где ошибается.

    Заполняется автоматически после ответов в чате (если включено «Запоминать факты из чата»).
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="topics")
    key = models.CharField(max_length=80)  # название в нижнем регистре — чтобы не плодить дубли
    name = models.CharField(max_length=80)
    subject = models.CharField(max_length=20, default="other")
    asked = models.PositiveIntegerField(default=0)
    understood = models.PositiveIntegerField(default=0)
    mistakes = models.PositiveIntegerField(default=0)
    last_mistake = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="unique_topic_per_user")]

    @property
    def status(self):
        """weak — ошибки повторяются; strong — понимает; learning — пока просто изучает."""
        if self.mistakes >= 2 and self.mistakes > self.understood:
            return "weak"
        if self.understood >= 1 and self.understood > self.mistakes:
            return "strong"
        if self.mistakes >= 1 and self.understood == 0:
            return "weak"
        return "learning"

    def __str__(self):
        return f"{self.name} ({self.status})"


class Attachment(models.Model):
    """Вложение к сообщению: фото, файл с текстом. Голосовые не храним — только их расшифровку в тексте."""
    KINDS = [("image", "Фото"), ("file", "Файл")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attachments")
    message = models.ForeignKey(Message, null=True, blank=True, on_delete=models.CASCADE, related_name="attachments")
    kind = models.CharField(max_length=10, choices=KINDS)
    name = models.CharField(max_length=160)
    mime = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    data = models.BinaryField(null=True, blank=True)  # только фото (уже сжатое на устройстве)
    text = models.TextField(blank=True)  # текст из файла или описание фото — его видит модель
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class TrainingExample(models.Model):
    """Обезличенная копия оценённого ответа для обучения своей модели.

    Живёт отдельно от диалога: если ученик удалит чат или аккаунт, пример не пропадает.
    Снять оценку — значит удалить и пример.
    """
    message_id = models.IntegerField(unique=True)  # не ForeignKey: сообщение может быть удалено
    rating = models.SmallIntegerField()  # 1 или -1
    messages = models.JSONField()  # [{"role": ..., "content": ...}] уже без личных данных
    model = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]


class Usage(models.Model):
    """Сколько токенов ушло на ответы ученику. По этим записям считаются лимиты на 24 часа и на неделю.

    Отдельно от диалогов: удаление чата не обнуляет лимит.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="usage")
    tokens = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["user", "created_at"])]
