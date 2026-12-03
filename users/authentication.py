from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

User = get_user_model()


class BotAuthentication(BaseAuthentication):
    # Запити від Discord-бота: заголовки X-Bot-Secret + X-Discord-User-ID.
    # якщо секрет вірний, запит виконується від імені користувача з цим discord_id,
    # тож бот ходить у ті самі ендпоінти, що й сайт.

    def authenticate(self, request):
        secret = request.headers.get("X-Bot-Secret")
        if secret is None:
            return None  # це не запит від бота, нехай перевіряє JWT

        if not settings.DISCORD_BOT_SECRET or secret != settings.DISCORD_BOT_SECRET:
            raise AuthenticationFailed("Невірний секрет бота.")

        discord_id = request.headers.get("X-Discord-User-ID")
        if not discord_id:
            raise AuthenticationFailed("Не передано X-Discord-User-ID.")

        user = User.objects.filter(discord_id=discord_id).first()
        if user is None:
            raise AuthenticationFailed("Discord-акаунт не прив'язано. Використайте /link.")

        return (user, None)
