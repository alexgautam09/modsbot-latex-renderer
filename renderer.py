"""Render problem statements in a compact TeXit-style Discord card."""
from __future__ import annotations

import io
import re

import matplotlib
matplotlib.use("Agg")
from matplotlib import mathtext
from matplotlib.font_manager import FontProperties
from PIL import Image, ImageDraw, ImageFont

MATH_TOKEN = re.compile(
    r"(\$\$.*?\$\$|\\\[.*?\\\]|(?<!\\)\$[^$\n]+?(?<!\\)\$|\\\(.*?\\\))"
)
BOLD_TOKEN = re.compile(r"\\textbf\s*\{([^{}]*)\}")

BG = (128, 131, 135, 255)
FG = (245, 245, 245, 255)

def _font(size: int, bold: bool = False):
    names = (
        ("DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf")
        if bold else
        ("DejaVuSerif.ttf", "LiberationSerif-Regular.ttf")
    )
    for name in names:
        for root in (
            "/usr/share/fonts/truetype/dejavu/",
            "/usr/share/fonts/truetype/liberation/",
        ):
            try:
                return ImageFont.truetype(root + name, size=size)
            except OSError:
                pass
    return ImageFont.load_default()

def _math_image(expression: str, fontsize: int = 29) -> Image.Image:
    output = io.BytesIO()
    mathtext.math_to_image(
        "$" + expression.strip().strip("$") + "$",
        output,
        prop=FontProperties(size=fontsize, family="STIXGeneral"),
        dpi=120,
        format="png",
        color="#000000",
    )
    output.seek(0)
    image = Image.open(output).convert("RGBA")
    pixels = image.load()
    for y in range(image.height):
        for x in range(image.width):
            red, green, blue, _ = pixels[x, y]
            luminance = (red + green + blue) // 3
            alpha = 255 - luminance
            pixels[x, y] = (FG[0], FG[1], FG[2], alpha)
    bounds = image.getbbox()
    return image.crop(bounds) if bounds else image

def _clean_math(token: str) -> str:
    if token.startswith("$$") and token.endswith("$$"):
        return token[2:-2].strip()
    if token.startswith(r"\[") and token.endswith(r"\]"):
        return token[2:-2].strip()
    if token.startswith(r"\(") and token.endswith(r"\)"):
        return token[2:-2].strip()
    return token[1:-1].strip()

def _preprocess(message: str) -> str:
    fence = chr(96)
    message = re.sub(r"(?m)^\s*" + re.escape(fence) + r"{3,}[^\n]*\n?", "", message)
    message = re.sub(r"(?m)^\s*" + re.escape(fence) + r"{3,}\s*$", "", message)
    message = re.sub(r"\\(?:vspace|hspace|smallskip|medskip|bigskip)\s*\{[^{}]*\}", " ", message)
    message = re.sub(r"\\setlength\s*\{?\\parindent\}?\s*\{[^{}]*\}", " ", message)
    message = re.sub(r"\\(?:noindent|centering)\b", "", message)
    message = message.replace(r"\par", "\n\n").replace(r"\\", "\n")
    message = re.sub(r"<@!?\d+>", "", message)
    message = re.sub(r"<@&\d+>", "", message)
    message = re.sub(r"<#\d+>", "", message)
    message = re.sub(r"\\textit\s*\{([^{}]*)\}", r"\1", message)
    message = re.sub(re.escape(fence) + r"{3,}(?:[A-Za-z]+)?", "", message)
    return message.strip()

def _measure(items, body_font, bold_font):
    width = 0
    height = 0
    for kind, value in items:
        if kind in ("text", "bold"):
            font = bold_font if kind == "bold" else body_font
            width += int(font.getlength(value))
            height = max(height, font.size + 8)
        else:
            width += value.width + 3
            height = max(height, value.height + 4)
    return width, max(height, 30)

def render_message(message: str, image_width: int = 2048) -> Image.Image:
    image_width = max(900, min(int(image_width), 2400))
    pad_x, pad_y = 26, 18
    scale = image_width / 2048
    body_size = max(30, round(58 * scale))
    body_font, bold_font = _font(body_size), _font(body_size, True)
    max_width = image_width - 2 * pad_x
    message = _preprocess(message[:5000] or "(No text content found.)")
    lines = []
    for paragraph in message.splitlines() or [""]:
        tokens = []
        cursor = 0
        for match in MATH_TOKEN.finditer(paragraph):
            before = paragraph[cursor:match.start()]
            if before and before[-1].isalnum():
                before += " "
            _append_text(tokens, before, body_font, bold_font)
            token = match.group(0)
            try:
                tokens.append(("math", _math_image(_clean_math(token))))
            except Exception:
                _append_text(tokens, _clean_math(token), body_font, bold_font)
            cursor = match.end()
            if cursor < len(paragraph) and paragraph[cursor].isalnum():
                _append_text(tokens, " ", body_font, bold_font)
        _append_text(tokens, paragraph[cursor:], body_font, bold_font)
        lines.extend(_wrap_items(tokens, max_width, body_font, bold_font))

    line_gap = max(10, round(12 * scale))
    heights = [_measure(line, body_font, bold_font)[1] for line in lines]
    content_height = sum(heights) + line_gap * max(0, len(lines) - 1)
    canvas = Image.new("RGBA", (image_width, content_height + 2 * pad_y), BG)
    draw = ImageDraw.Draw(canvas)
    y = pad_y
    for line, line_height in zip(lines, heights):
        x = pad_x
        for kind, value in line:
            if kind in ("text", "bold"):
                font = bold_font if kind == "bold" else body_font
                draw.text((x, y + max(0, (line_height - font.size) // 2 - 2)),
                          value, font=font, fill=FG)
                x += int(font.getlength(value))
            else:
                canvas.alpha_composite(value, (x, y + max(0, (line_height - value.height) // 2)))
                x += value.width + 3
        y += line_height + line_gap
    return canvas

def _append_text(items, text, body_font, bold_font):
    cursor = 0
    for match in BOLD_TOKEN.finditer(text):
        if match.start() > cursor:
            items.append(("text", text[cursor:match.start()]))
        items.append(("bold", match.group(1)))
        cursor = match.end()
    if cursor < len(text):
        items.append(("text", text[cursor:]))

def _wrap_items(items, max_width, body_font, bold_font):
    lines, current, current_width = [], [], 0
    for kind, value in items:
        if kind in ("text", "bold"):
            font = bold_font if kind == "bold" else body_font
            for part in re.findall(r"\S+\s*", value):
                part_width = int(font.getlength(part))
                if current and current_width + part_width > max_width:
                    lines.append(current)
                    current, current_width = [], 0
                current.append((kind, part))
                current_width += part_width
        else:
            part_width = value.width + 3
            if current and current_width + part_width > max_width:
                lines.append(current)
                current, current_width = [], 0
            current.append((kind, value))
            current_width += part_width
    if current or not lines:
        lines.append(current)
    return lines

def render_to_bytes(message: str, image_width: int = 2048) -> io.BytesIO:
    buffer = io.BytesIO()
    render_message(message, image_width=image_width).save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    return buffer
