from __future__ import annotations

import logging
import os

import discord
from dotenv import load_dotenv

from renderer import render_to_bytes

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
MODSBOT_ID_RAW = os.getenv("MODSBOT_ID", "").strip()
IMAGE_WIDTH = int(os.getenv("IMAGE_WIDTH", "1400"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("modsbot-latex-renderer")

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing. Copy .env.example to .env and add your bot token.")
if not MODSBOT_ID_RAW.isdigit():
    raise RuntimeError("MODSBOT_ID must be the numeric Discord user ID of your ModsBot.")

MODSBOT_ID = int(MODSBOT_ID_RAW)

intents = discord.Intents.default()
intents.message_content = True
intents.messages = True
intents.guilds = True

client = discord.Client(intents=intents)
processed_message_ids: set[int] = set()


@client.event
async def on_ready():
    log.info("Logged in as %s (%s)", client.user, client.user.id)
    log.info("Watching only ModsBot user ID %s", MODSBOT_ID)


@client.event
async def on_message(message: discord.Message):
    # Ignore this bot and every account except the configured ModsBot.
    if client.user is None or message.author.id == client.user.id:
        return
    if message.author.id != MODSBOT_ID:
        return
    if message.id in processed_message_ids:
        return

    processed_message_ids.add(message.id)
    if len(processed_message_ids) > 5000:
        processed_message_ids.clear()
        processed_message_ids.add(message.id)

    content = message.content or ""
    if not content.strip():
        log.info("Skipping ModsBot message %s because it has no readable text", message.id)
        return

    try:
        image_buffer = render_to_bytes(content, image_width=IMAGE_WIDTH)
        file = discord.File(fp=image_buffer, filename=f"problem-{message.id}.png")
        await message.reply(
            content=f"**Rendered problem** · [original message]({message.jump_url})",
            file=file,
            mention_author=False,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        log.info("Rendered ModsBot message %s", message.id)
    except Exception:
        log.exception("Could not render ModsBot message %s", message.id)
        try:
            await message.reply(
                "I couldn't render this message. Check the bot logs for the MathText error.",
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except discord.HTTPException:
            log.exception("Could not send render error reply")


client.run(TOKEN)
