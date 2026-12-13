from django.contrib.auth import password_validation
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "name", "level", "answer_style", "language", "goals", "auto_memory", "date_joined", "is_owner", "has_password",
                  "needs_onboarding")
        read_only_fields = ("id", "email", "date_joined", "is_owner", "has_password", "needs_onboarding")

    has_password = serializers.SerializerMethodField()

    def get_has_password(self, user):
        return user.has_usable_password()

    is_owner = serializers.SerializerMethodField()
    needs_onboarding = serializers.SerializerMethodField()

    def get_needs_onboarding(self, user):
        from learning.onboarding import needs_onboarding
        return needs_onboarding(user)

    def get_is_owner(self, user):
        from django.conf import settings
        return bool(user.is_staff or (user.email or "").lower() in settings.VIGGO_OWNER_EMAILS)

    def validate_name(self, v):
        v = v.strip()
        if len(v) < 2:
            raise serializers.ValidationError("Имя слишком короткое")
        return v


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128)

    def validate_email(self, v):
        v = v.strip().lower()
        if User.objects.filter(email=v).exists():
            raise serializers.ValidationError("Этот email уже зарегистрирован")
        return v

    def validate_name(self, v):
        v = v.strip()
        if len(v) < 2:
            raise serializers.ValidationError("Имя слишком короткое")
        return v

    def validate(self, attrs):
        tmp = User(email=attrs["email"], name=attrs["name"])
        try:
            password_validation.validate_password(attrs["password"], tmp)
        except Exception as e:
            raise serializers.ValidationError({"password": list(getattr(e, "messages", [str(e)]))})
        return attrs

    def create(self, data):
        return User.objects.create_user(email=data["email"], password=data["password"], name=data["name"])


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, required=False, allow_blank=True)
    new_password = serializers.CharField(max_length=128)

    def validate(self, attrs):
        user = self.context["request"].user
        # Вошёл через Google и пароля ещё нет — можно задать без текущего
        if user.has_usable_password() and not user.check_password(attrs.get("current_password", "")):
            raise serializers.ValidationError({"current_password": "Неверный текущий пароль"})
        try:
            password_validation.validate_password(attrs["new_password"], user)
        except Exception as e:
            raise serializers.ValidationError({"new_password": list(getattr(e, "messages", [str(e)]))})
        return attrs


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(max_length=254)  # без пароля (вход через Google) — сюда вводят свою почту
