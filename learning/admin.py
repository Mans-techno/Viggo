from django.contrib import admin

from .models import Conversation, MemoryFact, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "updated_at")
    search_fields = ("title", "user__email")


@admin.register(MemoryFact)
class MemoryFactAdmin(admin.ModelAdmin):
    list_display = ("text", "user", "source", "created_at")


admin.site.register(Message)
