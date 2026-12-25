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

BG = (54, 57, 63, 255)
FG = (220, 221, 222, 255)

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

def _math_image(expression: str, fontsize: int = 22) -> Image.Image:
    output = io.BytesIO()
    mathtext.math_to_image(
        "$" + expression.strip().strip("$") + "$",
        output,
        prop=FontProperties(size=fontsize, family="STIXGeneral"),
        dpi=180,
        format="png",
        color="#dcddde",
    )
    output.seek(0)
    return Image.open(output).convert("RGBA")

def _clean_math(token: str) -> str:
    if token.startswith("$$") and token.endswith("$$"):
        return token[2:-2].strip()
    if token.startswith(r"\[") and token.endswith(r"\]"):
        return token[2:-2].strip()
    if token.startswith(r"\(") and token.endswith(r"\)"):
        return token[2:-2].strip()
    return token[1:-1].strip()

def _preprocess(message: str) -> str:
    message = re.sub(r"\\(?:vspace|hspace|smallskip|medskip|bigskip)\s*\{[^{}]*\}", " ", message)
    message = re.sub(r"\\setlength\s*\{?\\parindent\}?\s*\{[^{}]*\}", " ", message)
    message = re.sub(r"\\(?:noindent|centering)\b", "", message)
    message = message.replace(r"\par", "\n\n").replace(r"\\", "\n")
    message = re.sub(r"<@!?\d+>", "", message)
    message = re.sub(r"<@&\d+>", "", message)
    message = re.sub(r"<#\d+>", "", message)
    message = re.sub(r"\\textit\s*\{([^{}]*)\}", r"\1", message)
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

def render_message(message: str, image_width: int = 1400) -> Image.Image:
    image_width = max(700, min(int(image_width), 1800))
    pad_x, pad_y = 14, 9
    body_font, bold_font = _font(25), _font(25, True)
    max_width = image_width - 2 * pad_x
    message = _preprocess(message[:5000] or "(No text content found.)")

    # Parse each line into serif text, bold text, and transparent math images.
    lines = []
    for paragraph in message.splitlines() or [""]:
        tokens = []
        cursor = 0
        for match in MATH_TOKEN.finditer(paragraph):
            plain = paragraph[cursor:match.start()]
            _append_text(tokens, plain, body_font, bold_font)
            token = match.group(0)
            try:
                math_img = _math_image(_clean_math(token))
                tokens.append(("math", math_img))
            except Exception:
                _append_text(tokens, _clean_math(token), body_font, bold_font)
            cursor = match.end()
        _append_text(tokens, paragraph[cursor:], body_font, bold_font)
        lines.extend(_wrap_items(tokens, max_width, body_font, bold_font))

    line_gap = 8
    heights = [_measure(line, body_font, bold_font)[1] for line in lines]
    content_height = sum(heights) + line_gap * max(0, len(lines) - 1)
    width = image_width
    height = content_height + 2 * pad_y
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=11, fill=BG)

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
    # Wrap at word boundaries while retaining inline math as indivisible tokens.
    lines, current, current_width = [], [], 0
    for kind, value in items:
        if kind in ("text", "bold"):
            font = bold_font if kind == "bold" else body_font
            parts = re.findall(r"\S+\s*", value)
            for part in parts:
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

def render_to_bytes(message: str, image_width: int = 1400) -> io.BytesIO:
    buffer = io.BytesIO()
    render_message(message, image_width=image_width).save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    return buffer
