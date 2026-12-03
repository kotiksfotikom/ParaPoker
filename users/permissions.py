from django.conf import settings
from rest_framework.permissions import BasePermission


class IsNotBanned(BasePermission):   # перевіряє акк на "незаблокованість", але на анонімів не перевіряє
                                     # треба використовувати разом permission_classes = [IsAuthenticated, IsNotBanned]
    message = "Ваш акаунт заблоковано."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return True
        ban = user.get_active_ban()
        if ban is None:
            return True
        if ban.expires_at:
            self.message = f"Ваш акаунт заблоковано до {ban.expires_at:%d.%m.%Y %H:%M}."
        else:
            self.message = "Ваш акаунт заблоковано назавжди."
        return False


class IsModerator(BasePermission):   # перевірка на модератора
    message = "Потрібні права модератора."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_moderator)


class IsRoundCreator(BasePermission):   # перевірка на створювача раунда для його керування
    message = "Керувати раундом може лише його ведучий."

    def has_object_permission(self, request, view, obj):
        return obj.creator_id == request.user.id

class IsBotSecret(BasePermission):
    # Пускає лише запити з правильним X-Bot-Secret (для /discord/connect/)

    message = "Невірний секрет бота."

    def has_permission(self, request, view):
        secret = request.headers.get("X-Bot-Secret")
        return bool(settings.DISCORD_BOT_SECRET) and secret == settings.DISCORD_BOT_SECRET
