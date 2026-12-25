"""Render Discord problem messages with lightweight LaTeX text and math support."""
from __future__ import annotations

import io
import re

import matplotlib
matplotlib.use("Agg")
from matplotlib import mathtext
from matplotlib.font_manager import FontProperties
from PIL import Image, ImageDraw, ImageFont

MATH_TOKEN = re.compile(
    r"(\\$\\$.*?\\$\\$|\\\\\\[.*?\\\\\\]|(?<!\\\\)\\$[^$\\n]+?(?<!\\\\)\\$|\\\\\\(.*?\\\\\\))",
    re.DOTALL,
)
TEXT_BOLD = re.compile(r"\\\\textbf\\s*\\{([^{}]*)\\}")

def _font(size: int, bold: bool = False):
    paths = (
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",)
        if bold else
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",)
    )
    for path in paths:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()

def _math_image(source: str, fontsize: int = 25) -> Image.Image:
    source = source.strip()
    if not (source.startswith("$") and source.endswith("$")):
        source = "$" + source + "$"
    output = io.BytesIO()
    mathtext.math_to_image(
        source, output,
        prop=FontProperties(size=fontsize, family="STIXGeneral"),
        dpi=180, format="png", color="black",
    )
    output.seek(0)
    return Image.open(output).convert("RGBA")

def _is_display(token: str) -> bool:
    return token.startswith("$$") or token.startswith(r"\\[")

def _clean_math(token: str) -> str:
    if token.startswith("$$") and token.endswith("$$"):
        return token[2:-2].strip()
    if token.startswith(r"\\[") and token.endswith(r"\\]"):
        return token[2:-2].strip()
    if token.startswith(r"\\(") and token.endswith(r"\\)"):
        return token[2:-2].strip()
    if token.startswith("$") and token.endswith("$"):
        return token[1:-1].strip()
    return token.strip()

def _wrap_text(text: str, font, max_width: int):
    for word in re.findall(r"\\S+\\s*", text):
        while word:
            piece = word
            while piece and font.getlength(piece) > max_width:
                piece = piece[:-1]
            if not piece:
                piece = word[0]
            yield piece
            word = word[len(piece):]

def _preprocess(message: str) -> str:
    # Remove layout-only commands that have no meaning in a PNG text renderer.
    message = re.sub(r"\\\\(?:vspace|hspace|smallskip|medskip|bigskip)\\s*\\{[^{}]*\\}", " ", message)
    message = re.sub(r"\\\\setlength\\s*\\{?\\\\parindent\\}?\\s*\\{[^{}]*\\}", " ", message)
    message = re.sub(r"\\\\setlength\\s*\\\\parindent\\s*\\{[^{}]*\\}", " ", message)
    message = re.sub(r"\\\\(?:noindent|centering)\\b", "", message)
    message = message.replace(r"\\par", "\\n\\n")
    message = message.replace(r"\\\\", "\\n")
    # Discord mention syntax is not useful in the rendered statement.
    message = re.sub(r"<@!?\\d+>", "@user", message)
    message = re.sub(r"<@&\\d+>", "@role", message)
    message = re.sub(r"<#\\d+>", "#channel", message)
    return message.strip()

def render_message(message: str, image_width: int = 1400) -> Image.Image:
    image_width = max(900, min(int(image_width), 1800))
    margin = 64
    content_width = image_width - margin * 2
    body_font, bold_font = _font(27), _font(27, bold=True)
    small_font, title_font = _font(19), _font(31, bold=True)
    message = _preprocess(message[:5000] or "(No text content found.)")
    fence = chr(96) * 3
    message = re.sub(re.escape(fence) + r"[^\\n]*\\n?", "", message)
    message = message.replace(fence, "")
    message = re.sub(r"!\\[[^\\]]*\\]\\([^)]+\\)", "[image]", message)

    rows: list[list[tuple[str, object]]] = []
    row_heights: list[int] = []
    current: list[tuple[str, object]] = []
    current_width, current_height = 0, 42

    def finish_row(force: bool = False):
        nonlocal current, current_width, current_height
        if current or force:
            rows.append(current)
            row_heights.append(current_height)
        current, current_width, current_height = [], 0, 42

    def add_text(text: str, bold: bool = False):
        nonlocal current_width, current_height
        font = bold_font if bold else body_font
        for fragment in _wrap_text(text, font, content_width):
            width = int(font.getlength(fragment))
            if current and current_width + width > content_width:
                finish_row()
            current.append(("bold" if bold else "text", fragment))
            current_width += width
            current_height = max(current_height, 42)

    def add_plain_with_bold(text: str):
        cursor = 0
        for match in TEXT_BOLD.finditer(text):
            add_text(text[cursor:match.start()])
            add_text(match.group(1), bold=True)
            cursor = match.end()
        add_text(text[cursor:])

    def add_math(expression: str, display: bool):
        nonlocal current_width, current_height
        try:
            math_img = _math_image(expression)
        except Exception:
            add_text("[math: " + expression + "]")
            return
        if display or math_img.width > content_width:
            finish_row()
            rows.append([("display", math_img)])
            row_heights.append(max(64, math_img.height + 24))
            return
        if current and current_width + math_img.width + 12 > content_width:
            finish_row()
        current.append(("math", math_img))
        current_width += math_img.width + 12
        current_height = max(current_height, math_img.height + 12)

    for paragraph in message.splitlines():
        if not paragraph.strip():
            finish_row()
            rows.append([])
            row_heights.append(24)
            continue
        cursor = 0
        for match in MATH_TOKEN.finditer(paragraph):
            add_plain_with_bold(paragraph[cursor:match.start()])
            token = match.group(0)
            add_math(_clean_math(token), _is_display(token))
            cursor = match.end()
        add_plain_with_bold(paragraph[cursor:])
        finish_row()

    finish_row()
    if not rows:
        rows, row_heights = [[]], [42]

    total_height = min(max(92 + sum(row_heights) + 58 + 2 * margin, 360), 12000)
    canvas = Image.new("RGB", (image_width, total_height), "white")
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        (18, 18, image_width - 18, total_height - 18),
        radius=24, outline=(210, 215, 225), width=2,
    )
    draw.text((margin, margin - 5), "ModsBot problem", font=title_font, fill=(25, 35, 55))
    draw.line((margin, margin + 48, image_width - margin, margin + 48),
              fill=(220, 225, 232), width=2)

    y = margin + 68
    for row, row_height in zip(rows, row_heights):
        x = margin
        if row and row[0][0] == "display":
            item = row[0][1]
            assert isinstance(item, Image.Image)
            x = (image_width - item.width) // 2
            canvas.paste(item, (x, y + max(0, (row_height - item.height) // 2)), item)
        else:
            for kind, value in row:
                if kind in ("text", "bold"):
                    font = bold_font if kind == "bold" else body_font
                    draw.text((x, y + 5), str(value), font=font, fill=(20, 25, 35))
                    x += int(font.getlength(str(value)))
                else:
                    item = value
                    assert isinstance(item, Image.Image)
                    canvas.paste(item, (x, y + max(0, (row_height - item.height) // 2)), item)
                    x += item.width + 12
        y += row_height

    footer_y = total_height - margin - 30
    draw.line((margin, footer_y - 12, image_width - margin, footer_y - 12),
              fill=(230, 232, 236), width=1)
    draw.text((margin, footer_y), "LaTeX rendered by ModsBot LaTeX Renderer",
              font=small_font, fill=(110, 115, 125))
    return canvas

def render_to_bytes(message: str, image_width: int = 1400) -> io.BytesIO:
    buffer = io.BytesIO()
    render_message(message, image_width=image_width).save(
        buffer, format="PNG", optimize=True
    )
    buffer.seek(0)
    return buffer
