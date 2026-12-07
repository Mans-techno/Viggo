from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Нужен email")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Начинающий"
        INTERMEDIATE = "intermediate", "Средний"
        ADVANCED = "advanced", "Продвинутый"

    class Style(models.TextChoices):
        STEPS = "steps", "По шагам"
        SHORT = "short", "Кратко"
        DETAILED = "detailed", "Подробно с примерами"

    class Lang(models.TextChoices):
        RU = "ru", "Русский"
        EN = "en", "English"
        TG = "tg", "Тоҷикӣ"

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=60)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    # Настройки обучения
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.BEGINNER)
    answer_style = models.CharField(max_length=16, choices=Style.choices, default=Style.STEPS)
    language = models.CharField(max_length=4, choices=Lang.choices, default=Lang.RU)
    goals = models.CharField(max_length=300, blank=True)  # что хочет выучить
    auto_memory = models.BooleanField(default=True)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    def __str__(self):
        return self.email
