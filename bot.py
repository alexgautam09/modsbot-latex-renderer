from __future__ import annotations

import logging
import os
import re

import discord
from dotenv import load_dotenv

from renderer import render_to_bytes

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
MODSBOT_ID_RAW = os.getenv("MODSBOT_ID", "").strip()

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
    log.info("Rendering only when this bot is mentioned; ModsBot ID is %s", MODSBOT_ID)


async def get_content_to_render(message: discord.Message) -> tuple[str, int | None]:
    """Use a replied-to ModsBot message, or text written alongside the mention."""
    if message.reference and message.reference.message_id:
        referenced = message.reference.resolved
        if not isinstance(referenced, discord.Message):
            try:
                referenced = await message.channel.fetch_message(message.reference.message_id)
            except discord.HTTPException:
                referenced = None

        if isinstance(referenced, discord.Message) and referenced.author.id == MODSBOT_ID:
            return (referenced.content or ""), referenced.id

    content = message.content or ""
    if client.user is not None:
        content = re.sub(rf"<@!?{client.user.id}>", "", content)
    return content.strip(), message.id


@client.event
async def on_message(message: discord.Message):
    if client.user is None or message.author.bot:
        return
    if client.user not in message.mentions:
        return
    if message.id in processed_message_ids:
        return

    processed_message_ids.add(message.id)
    if len(processed_message_ids) > 5000:
        processed_message_ids.clear()
        processed_message_ids.add(message.id)

    content, source_id = await get_content_to_render(message)
    if not content.strip():
        log.info("Mention %s had no renderable text or ModsBot reply", message.id)
        await message.channel.send(
            "Mention me in a reply to a ModsBot message, or include the text you want rendered.",
            allowed_mentions=discord.AllowedMentions.none(),
        )
        return

    try:
        image_buffer = render_to_bytes(content)
        file_id = source_id or message.id
        file = discord.File(fp=image_buffer, filename=f"problem-{file_id}.png")
        # Send a standalone channel message: never reply to or ping the source message.
        await message.channel.send(
            file=file,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        log.info("Rendered on mention %s (source message %s)", message.id, source_id)
    except Exception:
        log.exception("Could not render message triggered by mention %s", message.id)
        try:
            await message.channel.send(
                "I couldn't render this message. Check the bot logs for the LaTeX compiler error.",
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except discord.HTTPException:
            log.exception("Could not send render error message")


client.run(TOKEN)
