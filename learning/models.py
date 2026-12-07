from django.conf import settings
from django.db import models


class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=80, blank=True)
    subject = models.CharField(max_length=40, blank=True)  # тема диалога: программирование, математика...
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
