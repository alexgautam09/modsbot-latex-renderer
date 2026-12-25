# ModsBot LaTeX Renderer

A separate Discord bot that renders a TeXit-style LaTeX PNG only when someone mentions the renderer. It sends the image as a standalone channel message, not as a reply.

## Rendering

The renderer compiles the entire problem statement with a real LaTeX engine (`latex` + `dvipng`). Text and mathematics share the same LaTeX font, baseline, spacing, and line wrapping. The PNG uses white LaTeX text on a solid black background and is rendered at 600 DPI by default for sharp zooming. Set `RENDER_DPI=900` in `.env` for extra-large output. Leading user mentions from ModsBot are removed before rendering.

This is much closer to TeXit's normal rendering approach than drawing ordinary text with Pillow and parsing isolated formulas with Matplotlib. TeXit is a separate bot with additional configuration and correction features; this project reproduces the rendering approach, not every TeXit feature.

## 1. Discord bot setup

1. Create a Discord application and bot in the Discord Developer Portal.
2. Enable **Message Content Intent** under the Bot settings.
3. Invite the renderer bot to the same server as ModsBot. Give it View Channels, Read Message History, Send Messages, and Attach Files.

## 2. Configure

Copy `.env.example` to `.env` and set:

- `DISCORD_TOKEN`: the renderer bot's token (keep it private).
- `MODSBOT_ID`: `1583730640657055786` (the ModsBot user ID configured for this project).

Never commit `.env` or paste the token into chat.

## 3. Install system LaTeX tools

In the Codespace terminal, run:

```bash
sudo apt-get update
sudo apt-get install -y texlive-latex-base texlive-latex-recommended texlive-fonts-recommended dvipng
```

These install the `latex` compiler, standard maths packages/fonts, and `dvipng`.

## 4. Install Python dependencies and run

```bash
pip install -r requirements.txt
python bot.py
```

The bot responds only when someone mentions the renderer. To render a ModsBot problem, reply to that ModsBot message and mention the renderer in your reply; the renderer posts the image as a normal channel message. You can also mention the renderer and include text to render. Keep the Codespace running while testing; it may stop when idle.

## Troubleshooting

- `TeXit-style rendering needs the system programs`: run the system-package installation commands in section 3.
- `LaTeX compilation failed`: check the terminal log. A custom command or package not included in the standard preamble may need to be added.
- Bot does not respond to a mention: enable Message Content Intent in the Discord Developer Portal and confirm the renderer has View Channel, Read Message History, Send Messages, and Attach Files permissions. The mention must be directed at the renderer bot.
- `Missing Access` or `Forbidden`: grant View Channel, Read Message History, Send Messages, and Attach Files.
