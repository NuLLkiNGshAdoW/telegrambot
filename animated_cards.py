"""Lightweight animated title cards for text-only Telegram posts."""

from __future__ import annotations

import hashlib
import math
import random
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = (640, 360)
FRAME_COUNT = 12
FRAME_DURATION_MS = 100
PALETTES = (
    ((255, 193, 45), (255, 71, 136), (22, 25, 33)),
    ((41, 226, 232), (71, 117, 255), (13, 24, 42)),
    ((177, 255, 52), (24, 208, 144), (14, 31, 25)),
    ((255, 81, 76), (255, 180, 54), (39, 19, 26)),
    ((202, 125, 255), (58, 214, 255), (26, 18, 43)),
    ((255, 87, 199), (255, 220, 93), (37, 18, 39)),
)
FONT_PATHS = {
    "Noto Sans": "NotoSans-Variable.ttf",
    "Manrope": "Manrope-Variable.ttf",
    "Oswald": "Oswald-Variable.ttf",
    "Playfair Display": "PlayfairDisplay-Variable.ttf",
    "Russo One": "RussoOne-Regular.ttf",
    "Comfortaa": "Comfortaa-Variable.ttf",
    "Unbounded": "Unbounded-Variable.ttf",
    "Bad Script": "BadScript-Regular.ttf",
}
FONT_FAMILIES = tuple(FONT_PATHS)
MOTION_STYLES = ("wave", "bounce", "shimmer")


def _font(
    size: int,
    bold: bool = True,
    family: str = "Noto Sans",
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    bundled_font = Path(__file__).resolve().parent / "fonts" / FONT_PATHS.get(
        family, FONT_PATHS["Noto Sans"]
    )
    candidates = (
        [
            bundled_font,
            Path("C:/Windows/Fonts/arialbd.ttf"),
            Path("C:/Windows/Fonts/impact.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
            Path("/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
        ]
        if bold
        else [
            bundled_font,
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans.ttf"),
        ]
    )
    for path in candidates:
        try:
            if path.is_file():
                font = ImageFont.truetype(str(path), size=size)
                if path == bundled_font:
                    try:
                        axes = font.get_variation_axes()
                        values = [axis["default"] for axis in axes]
                        for index, axis in enumerate(axes):
                            name = axis["name"].decode("ascii", errors="ignore").lower()
                            if name == "weight":
                                values[index] = min(
                                    axis["maximum"],
                                    max(axis["minimum"], 740 if bold else 430),
                                )
                            elif name == "width":
                                values[index] = min(axis["maximum"], max(axis["minimum"], 96))
                        font.set_variation_by_axes(values)
                    except (AttributeError, OSError):
                        pass
                return font
        except OSError:
            continue
    return ImageFont.load_default()


def _fit_height(font, lines: list[str]) -> int:
    size = getattr(font, "size", 36)
    ascent, descent = font.getmetrics()
    spacing = max(4, int(size * 0.14))
    return (ascent + descent + spacing) * len(lines) - spacing


def _fit_title(
    title: str,
    draw: ImageDraw.ImageDraw,
    max_width: int,
    family: str = "Noto Sans",
    max_height: int | None = None,
) -> tuple[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]:
    text = " ".join(title.split()) or "Новое дополнение"

    def wrap(font) -> list[str]:
        result: list[str] = []
        current = ""
        for word in text.split():
            if draw.textlength(word, font=font) > max_width:
                if current:
                    result.append(current)
                    current = ""
                for character in word:
                    candidate = current + character
                    if current and draw.textlength(candidate, font=font) > max_width:
                        result.append(current)
                        current = character
                    else:
                        current = candidate
                continue
            candidate = f"{current} {word}".strip()
            if current and draw.textlength(candidate, font=font) > max_width:
                result.append(current)
                current = word
            else:
                current = candidate
        if current:
            result.append(current)
        return result

    chosen_font = _font(16, family=family)
    chosen_lines: list[str] = []
    for size in range(48, 15, -2):
        font = _font(size, family=family)
        lines = wrap(font)
        chosen_font, chosen_lines = font, lines
        if len(lines) <= 3 and (
            max_height is None or _fit_height(font, lines) <= max_height
        ):
            return chr(10).join(lines), font

    lines = chosen_lines[:3]
    if len(lines) > 3:
        lines = lines[:3]
    if lines:
        last = lines[-1]
        while last and draw.textlength(last + "…", font=chosen_font) > max_width:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return chr(10).join(lines), chosen_font


def _clean_title(title: str) -> str:
    """Remove emoji and other glyphs that bundled text fonts cannot render."""
    cleaned: list[str] = []
    for character in title:
        if character in "\u200d\ufe0e\ufe0f" or ord(character) >= 0x1F000:
            continue
        if unicodedata.category(character) == "So":
            continue
        cleaned.append(character)
    return " ".join("".join(cleaned).split())


def _mix(first: tuple[int, int, int], second: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    amount = max(0.0, min(1.0, amount))
    return tuple(
        round(a + (b - a) * amount) for a, b in zip(first, second)
    )


def _draw_animated_title(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    center_x: int,
    center_y: int,
    phase: float,
    accent: tuple[int, int, int],
    secondary: tuple[int, int, int],
    motion: str,
) -> None:
    """Draw multiline title character by character with a smooth looping motion."""
    lines = text.splitlines() or [text]
    size = max(24, getattr(font, "size", 36))
    ascent, descent = font.getmetrics()
    spacing = max(4, int(size * 0.14))
    line_height = ascent + descent + spacing
    block_height = line_height * len(lines) - spacing
    top = center_y - block_height / 2
    stroke_width = max(1, size // 26)
    shadow_color = tuple(int(channel * 0.38) for channel in accent)
    glow_color = _mix(accent, secondary, 0.35)

    char_index = 0
    for line_index, line in enumerate(lines):
        widths = [draw.textlength(character, font=font) for character in line]
        cursor_x = center_x - sum(widths) / 2
        baseline = top + line_index * line_height + ascent
        for character, char_width in zip(line, widths):
            if character != " ":
                if motion == "bounce":
                    lift = abs(math.sin(phase * math.tau + char_index * 0.52))
                    offset_y = -size * 0.13 * lift
                    shimmer = 0.5 + 0.5 * math.sin(phase * math.tau + char_index * 0.52)
                elif motion == "shimmer":
                    offset_y = size * 0.03 * math.sin(
                        phase * math.tau + char_index * 0.28
                    )
                    sweep = (phase - char_index * 0.055) % 1.0
                    shimmer = max(0.0, 1.0 - abs(sweep - 0.5) * 3.2)
                else:
                    offset_y = size * 0.09 * math.sin(
                        phase * math.tau + char_index * 0.55
                    )
                    shimmer = 0.5 + 0.5 * math.sin(
                        phase * math.tau - char_index * 0.4 + 0.8
                    )
                shadow_shift = 2 + int(1.6 * (0.5 + 0.5 * math.sin(phase * math.tau)))
                draw.text(
                    (cursor_x + shadow_shift, baseline + offset_y + shadow_shift),
                    character,
                    font=font,
                    fill=shadow_color,
                    anchor="ls",
                )
                fill = _mix((255, 255, 255), glow_color, 0.14 + 0.42 * shimmer)
                draw.text(
                    (cursor_x, baseline + offset_y),
                    character,
                    font=font,
                    fill=fill,
                    anchor="ls",
                    stroke_width=stroke_width,
                    stroke_fill=tuple(int(channel * 0.55) for channel in accent),
                )
            cursor_x += char_width
            char_index += 1


def render_animated_card(
    title: str,
    destination: str | Path,
    variation: int = 0,
    theme: int | None = None,
    width: int = 640,
    height: int = 360,
    frame_count: int = 12,
    frame_duration_ms: int = 100,
) -> Path:
    """Render a compact looping title GIF with a deterministic visual variation."""
    destination = Path(destination)
    width = max(320, min(960, int(width)))
    height = max(180, min(540, int(height)))
    frame_count = max(6, min(24, int(frame_count)))
    frame_duration_ms = max(60, min(250, int(frame_duration_ms)))
    size = (width, height)
    digest = hashlib.sha256(f"{title}:{variation}".encode()).digest()
    seed = int.from_bytes(digest[:8], "big")
    randomizer = random.Random(seed)
    palette_index = seed % len(PALETTES) if theme is None or theme < 0 else theme % len(PALETTES)
    accent, secondary, background = PALETTES[palette_index]
    family = FONT_FAMILIES[(seed >> 8) % len(FONT_FAMILIES)]
    motion = MOTION_STYLES[(seed >> 24) % len(MOTION_STYLES)]
    particles = [
        (
            randomizer.randrange(20, max(21, width - 20)),
            randomizer.randrange(20, max(21, height - 20)),
            randomizer.choice((2, 3, 4)),
        )
        for _ in range(44)
    ]
    frames: list[Image.Image] = []
    for frame_index in range(frame_count):
        phase = frame_index / frame_count
        image = Image.new("RGB", size, background)
        draw = ImageDraw.Draw(image)

        # Soft, moving diagonal light bands.
        sweep_x = int(-width * 0.4 + phase * width * 1.4)
        draw.polygon(
            [
                (sweep_x, 0),
                (sweep_x + width * 0.18, 0),
                (sweep_x + width * 0.66, height),
                (sweep_x + width * 0.48, height),
            ],
            fill=tuple(int(channel * 0.13) for channel in accent),
        )
        for x in range(0, width, max(40, width // 8)):
            draw.line((x, 0, x - width * 0.2, height), fill=(35, 39, 48), width=1)
        margin = max(12, width // 32)
        draw.rounded_rectangle(
            (margin, margin, width - margin, height - margin),
            radius=max(10, width // 32),
            outline=accent,
            width=max(2, width // 220),
        )
        panel_left, panel_top = int(width * 0.075), int(height * 0.285)
        panel_right, panel_bottom = int(width * 0.925), int(height * 0.735)
        panel_color = tuple(int(channel * 0.72) for channel in background)
        draw.rounded_rectangle(
            (panel_left, panel_top, panel_right, panel_bottom),
            radius=max(12, width // 28),
            fill=panel_color,
            outline=tuple(int(channel * 0.68) for channel in accent),
            width=max(1, width // 400),
        )

        # Different motifs across themes: dotted particles and small tech-like marks.
        for index, (x, y, radius) in enumerate(particles):
            drift_x = int(math.sin(phase * math.tau + index) * 7)
            drift_y = int(math.cos(phase * math.tau + index * 0.7) * 8)
            color = accent if index % 3 else secondary
            draw.ellipse(
                (x + drift_x, y + drift_y, x + drift_x + radius, y + drift_y + radius),
                fill=color,
            )
        brand_font = _font(max(14, width // 36), bold=True)
        brand = "0x00 SPACE"
        brand_y = int(height * 0.105)
        dot_x = int(width * 0.105)
        draw.ellipse((dot_x, brand_y + 5, dot_x + 9, brand_y + 14), fill=accent)
        draw.text((dot_x + 18, brand_y), brand, font=brand_font, fill=(245, 247, 250))

        eyebrow = "MINECRAFT  •  MODS"
        eyebrow_font = _font(max(10, width // 64), bold=False)
        eyebrow_width = draw.textlength(eyebrow, font=eyebrow_font)
        draw.text(
            (width - int(width * 0.105) - eyebrow_width, brand_y + 3),
            eyebrow,
            font=eyebrow_font,
            fill=(151, 163, 180),
        )

        title_text, title_font = _fit_title(
            _clean_title(title),
            draw,
            int(width * 0.78),
            family=family,
            max_height=int(height * 0.32),
        )
        _draw_animated_title(
            draw,
            title_text,
            title_font,
            width // 2,
            int(height * 0.515),
            phase,
            accent,
            secondary,
            motion,
        )
        # Moving accent underline below the title panel.
        underline_width = int(width * (0.20 + 0.07 * (0.5 + 0.5 * math.sin(phase * math.tau))))
        underline_x = width // 2 - underline_width // 2
        underline_y = int(height * 0.765)
        draw.rounded_rectangle(
            (underline_x, underline_y, underline_x + underline_width, underline_y + 4),
            radius=2,
            fill=_mix(accent, secondary, 0.5 + 0.5 * math.sin(phase * math.tau)),
        )
        label_font = _font(max(12, width // 42), bold=False)
        label = "MODS  •  MAPS  •  ADD-ONS"
        label_width = draw.textlength(label, font=label_font)
        label_x = (width - label_width) // 2
        label_y = int(height * 0.835)
        pad_x, pad_y = int(width * 0.025), int(height * 0.025)
        draw.rounded_rectangle(
            (
                label_x - pad_x,
                label_y - pad_y,
                label_x + label_width + pad_x,
                label_y + int(height * 0.06) + pad_y,
            ),
            radius=max(8, width // 48),
            fill=tuple(int(channel * 0.62) for channel in background),
            outline=tuple(int(channel * 0.42) for channel in secondary),
            width=1,
        )
        draw.text((label_x, label_y), label, font=label_font, fill=secondary)
        frames.append(image.convert("P", palette=Image.Palette.ADAPTIVE, colors=96))

    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        destination,
        save_all=True,
        append_images=frames[1:],
        duration=frame_duration_ms,
        loop=0,
        optimize=True,
        disposal=2,
    )
    return destination
