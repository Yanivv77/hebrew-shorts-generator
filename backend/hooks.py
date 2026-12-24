"""Draws the hook text card shown over the opening seconds of a video."""

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# The subtitle font. Pillow looks it up by file name in the system font folders.
FONT = "DavidCLM-Bold.otf"
PADDING = 32
SHADOW = 20


def is_hebrew(text: str) -> bool:
    return any("א" <= ch <= "ת" for ch in text)


def _wrap(text: str, max_width: float, font: ImageFont.FreeTypeFont, direction: str | None) -> str:
    lines: list[str] = []
    for word in text.split():
        candidate = f"{lines[-1]} {word}" if lines else word
        if lines and font.getlength(candidate, direction=direction) <= max_width:
            lines[-1] = candidate
        else:
            lines.append(word)
    return "\n".join(lines)


def draw_hook_card(text: str, max_width: int, font_size: int, output_path: str) -> str:
    """Write a transparent PNG with black text on a rounded white card.

    Raises OSError when the font is missing and ValueError when there is nothing to draw. Hebrew needs Pillow's Raqm layout engine: naming the
    direction makes Pillow raise KeyError without it, where it would otherwise draw the text backwards.
    """
    # Emoji and symbols start at U+2190. The font has none and would draw empty boxes.
    text = "".join(ch for ch in text if ch < "\u2190").strip()
    if not text:
        raise ValueError("no drawable text")
    font = ImageFont.truetype(FONT, font_size)
    direction = "rtl" if is_hebrew(text) else None
    lines = _wrap(text, max_width - 2 * (PADDING + SHADOW), font, direction)

    measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    left, top, right, bottom = measure.multiline_textbbox((0, 0), lines, font=font, align="center", direction=direction)
    width, height = round(right - left) + 2 * PADDING, round(bottom - top) + 2 * PADDING

    image = Image.new("RGBA", (width + 2 * SHADOW, height + 2 * SHADOW))
    card = (SHADOW, SHADOW, SHADOW + width, SHADOW + height)
    shadow = tuple(edge + 5 for edge in card)
    ImageDraw.Draw(image).rounded_rectangle(shadow, radius=20, fill=(0, 0, 0, 100))
    image = image.filter(ImageFilter.GaussianBlur(5))

    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(card, radius=20, fill=(255, 255, 255, 240))
    origin = (SHADOW + PADDING - left, SHADOW + PADDING - top)
    draw.multiline_text(origin, lines, font=font, fill="black", align="center", direction=direction)
    image.save(output_path)
    return output_path
