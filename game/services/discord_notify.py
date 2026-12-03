import requests
from django.conf import settings


def notify_event_resolved(event):
    # надсилає в канал в дс (через вебхук) підсумок завершеної події
    url = settings.DISCORD_WEBHOOK_URL
    if not url:
        return False  # вебхук не налаштовано, нічого не робимо

    if event.status == "happened":
        result = "Сталося ✅"
    elif event.status == "not_happened":
        result = "Не сталося ❌"
    else:
        result = event.status

    total_pool = event.pool_happened + event.pool_not_happened
    text = (
        "🏁 Подію завершено!\n"
        f"**{event.description}**\n"
        f"Результат: {result}\n"
        f"Загальний банк: {total_pool} жетонів"
    )

    try:
        requests.post(url, json={"content": text}, timeout=5)
    except requests.RequestException:
        return False  # щоб збій дс не ламав події
    return True
