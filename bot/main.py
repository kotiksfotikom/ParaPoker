# цей файл запускається python bot/main.py окремим процесом, поки працює сервер

import os

import discord
import httpx
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_BOT_TOKEN")
BOT_SECRET = os.getenv("DISCORD_BOT_SECRET")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

client = discord.Client(intents=discord.Intents.default())
tree = app_commands.CommandTree(client)


def as_user(discord_id):
    # щоб впізнавати гравця
    return {"X-Bot-Secret": BOT_SECRET, "X-Discord-User-ID": str(discord_id)}


async def call_api(method, path, headers=None, json=None):
    # робить запит до бекенду, якщо бекенд недоступний, повертає None
    try:
        async with httpx.AsyncClient(timeout=10) as http:
            return await http.request(method, f"{API_URL}{path}", headers=headers, json=json)
    except httpx.HTTPError:
        return None


def error_text(response):
    # текст помилки з відповіді бекенду
    try:
        data = response.json()
    except ValueError:
        return f"Помилка сервера ({response.status_code})"
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        parts = []
        for field, errors in data.items():
            if isinstance(errors, list):
                errors = ", ".join(str(e) for e in errors)
            parts.append(f"{field}: {errors}")
        return "; ".join(parts)
    return str(data)


@client.event
async def on_ready():
    await tree.sync()
    print(f"Бот запущено як {client.user}")


@tree.command(name="link", description="Прив'язати Discord до акаунта ParaPoker")
@app_commands.describe(code="6-значний код із сайту")
async def link(interaction: discord.Interaction, code: str):
    await interaction.response.defer(ephemeral=True)
    response = await call_api(
        "POST", "/api/users/discord/connect/",
        headers={"X-Bot-Secret": BOT_SECRET},
        json={"code": code, "discord_id": str(interaction.user.id)},
    )
    if response is None:
        await interaction.followup.send("❌ Сервер недоступний.")
    elif response.status_code == 200:
        await interaction.followup.send(f"✅ Акаунт **{response.json()['username']}** прив'язано.")
    else:
        await interaction.followup.send(f"❌ {error_text(response)}")


@tree.command(name="balance", description="Показати ваш баланс жетонів")
async def balance(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    response = await call_api("GET", "/api/users/me/", headers=as_user(interaction.user.id))
    if response is None:
        await interaction.followup.send("❌ Сервер недоступний.")
    elif response.status_code == 200:
        data = response.json()
        title = data["title"]["name"] if data["title"] else "немає"
        await interaction.followup.send(
            f"💰 Баланс: **{data['balance']}** жетонів\n😎 Титул: {title}"
        )
    else:
        await interaction.followup.send(f"❌ {error_text(response)}")


@tree.command(name="leaderboard", description="Топ-5 гравців")
async def leaderboard(interaction: discord.Interaction):
    await interaction.response.defer()
    # без заголовків бота: лідерборд публічний
    response = await call_api("GET", "/api/seasons/leaderboard/")
    if response is None or response.status_code != 200:
        await interaction.followup.send("❌ Не вдалося отримати лідерборд.")
        return

    lines = []
    for entry in response.json()[:5]:
        lines.append(f"**{entry['rank']}.** {entry['username']} — {entry['balance']} жетонів")

    embed = discord.Embed(
        title="🏆 Топ-5 гравців",
        description="\n".join(lines) or "Поки що нікого немає.",
        color=discord.Color.gold(),
    )
    await interaction.followup.send(embed=embed)


@tree.command(name="bet", description="Зробити ставку на подію")
@app_commands.describe(event_id="ID події", answer="Чи станеться подія", amount="Кількість жетонів")
@app_commands.choices(answer=[
    app_commands.Choice(name="Так, станеться", value="yes"),
    app_commands.Choice(name="Ні, не станеться", value="no"),
])
async def bet(interaction: discord.Interaction, event_id: int, answer: app_commands.Choice[str], amount: int):
    await interaction.response.defer(ephemeral=True)
    response = await call_api(
        "POST", f"/api/events/{event_id}/bets/",
        headers=as_user(interaction.user.id),
        json={"prediction": answer.value == "yes", "bet_amount": amount},
    )
    if response is None:
        await interaction.followup.send("❌ Сервер недоступний.")
    elif response.status_code in (200, 201):
        await interaction.followup.send(f"✅ Ставку прийнято: {amount} жетонів на «{answer.name}».")
    else:
        await interaction.followup.send(f"❌ {error_text(response)}")


client.run(TOKEN)
