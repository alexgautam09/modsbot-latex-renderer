# ModsBot LaTeX Renderer

A separate Discord bot that watches messages from your ModsBot account and replies with a PNG rendering of the problem, including common LaTeX notation.

## What it does

- Watches only the Discord user ID configured as MODSBOT_ID.
- Reads messages posted by ModsBot and renders ordinary text plus math.
- Recognizes inline math such as $a^2+b^2=c^2$ and \\(a^2+b^2=c^2\\).
- Recognizes display math such as $$\\frac{a+b}{c}$$ and \\[\\sum_{i=1}^n i\\].
- Replies in the same channel with a PNG and a link to the original message.
- Ignores all other users, including its own messages, to prevent loops.

## Rendering limitation

This first version uses Matplotlib MathText. It handles many common olympiad expressions (fractions, roots, Greek letters, subscripts, superscripts, sums, products, and common symbols), but it is not a complete LaTeX installation. Some packages and commands such as custom macros, TikZ, and arbitrary LaTeX environments are not supported. Unsupported expressions are shown as readable [math: ...] text rather than silently disappearing.

## 1. Create the Discord application and bot

1. Open the Discord Developer Portal: https://discord.com/developers/applications
2. Create a new application, then open its Bot page and add a bot.
3. Under Privileged Gateway Intents, enable Message Content Intent.
4. Copy the bot token. Keep it private; never commit it to GitHub.
5. Use OAuth2 / URL Generator to invite this new bot to the same server as ModsBot. Grant View Channels, Read Message History, Send Messages, and Attach Files in the channel where problems appear.

## 2. Get ModsBot's user ID

In Discord, enable User Settings → Advanced → Developer Mode. Then right-click ModsBot's name or avatar and choose Copy User ID.

## 3. Configure the bot

In the Codespace terminal, run:

    cp .env.example .env

Edit .env and set:

- DISCORD_TOKEN: the token of the new renderer bot, not the ModsBot token.
- MODSBOT_ID: the numeric user ID copied from ModsBot.

## 4. Install and run

Python 3.10 or newer is recommended.

    pip install -r requirements.txt
    python bot.py

Keep the process running for the bot to stay online. A Codespace may stop when it is idle, so it is useful for testing but is not guaranteed 24/7 hosting.

## 5. Test

Post a problem using ModsBot that includes, for example:

    Find all positive integers n such that $n!+1$ is a square.
    Evaluate $$\sum_{k=1}^{n} k^2.$$

The renderer should reply with an image in the same channel.

## Troubleshooting

- Bot connects but sees no ModsBot messages: enable Message Content Intent in both the Developer Portal and code; confirm the bot has access to the channel; verify MODSBOT_ID.
- Missing Access / Forbidden: grant View Channel, Read Message History, Send Messages, and Attach Files.
- LaTeX command not supported: this version uses MathText rather than a full TeX engine.
- Token error: check .env; do not paste your token into chat or commit it.
