from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "name", "level", "language", "date_joined", "is_active")
    search_fields = ("email", "name")
    list_filter = ("level", "language", "is_active")
    readonly_fields = ("password", "last_login", "date_joined")
