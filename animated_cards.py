"""Lightweight animated title cards for text-only Telegram posts."""

from __future__ import annotations

import hashlib
import math
import random
import re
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
CATEGORY_RULES = (
    (
        "СБОРКА",
        (
            r"\bсборк(?:а|и|у|е|ой|ам|ами|ах)\b",
            r"\bmodpacks?\b",
            r"\bмодпак[а-я]*\b",
        ),
        False,
    ),
    (
        "ШЕЙДЕРЫ",
        (r"\bшейдер[а-я]*\b", r"\bshaders?\b"),
        False,
    ),
    (
        "ТЕКСТУРЫ",
        (r"\bтекстур[а-я]*\b", r"\bresource ?packs?\b", r"\bресурспак[а-я]*\b"),
        False,
    ),
    (
        "БОТ",
        (
            r"\bбот(?:ы|ов|ам|ами|ах|а|у|ом|е|ик[а-яё]*)?\b",
            r"\bbots?\b",
            r"\bтелеграм[- ]?бот[а-яё]*\b",
        ),
        False,
    ),
    (
        "СЕРВЕР",
        (r"\bсервер[а-яё]*\b", r"\bservers?\b", r"\bхостинг[а-яё]*\b"),
        False,
    ),
    (
        "GUI",
        (r"\bgui\b", r"\bинтерфейс[а-яё]*\b"),
        False,
    ),
    (
        "ЗВУК",
        (
            r"\bзвук[а-яё]*\b",
            r"\bзвукопак[а-яё]*\b",
            r"\bсаундпак[а-яё]*\b",
            r"\bsound ?packs?\b",
            r"\bsounds?\b",
        ),
        False,
    ),
    (
        "АНИМАЦИЯ",
        (
            r"\bанимаци[а-яё]*\b",
            r"\banimations?\b",
            r"\bэмоци[а-яё]*\b",
            r"\bemotes?\b",
        ),
        False,
    ),
    (
        "КАРТА",
        (
            r"\bкарт(?:а|ы|у|е|ой|ам|ами|ах)\b",
            r"\bmaps?\b",
            r"\bприключени[ея]\b",
        ),
        False,
    ),
    (
        "АДДОН",
        (r"\bаддон[а-я]*\b", r"\baddons?\b"),
        False,
    ),
    (
        "ДАТАПАК",
        (r"\bдатапак[а-я]*\b", r"\bdatapacks?\b"),
        False,
    ),
    (
        "ПЛАГИН",
        (r"\bплагин[а-я]*\b", r"\bplugins?\b"),
        False,
    ),
    (
        "СКИНЫ",
        (r"\bскин(?:ы|ов|ам|ами|ах|пак[а-я]*)?\b", r"\bskins?\b", r"\bskinpacks?\b"),
        False,
    ),
    (
        "СИД",
        (r"\bсид(?:ы|ов|ам|ами|ах)?\b", r"\bseeds?\b"),
        False,
    ),
    (
        "МОД",
        (
            r"\bмод(?:ы|ов|ам|ами|ах|а|у|ом|е|и|ик[а-я]*|ин[а-я]*|ификац[а-я]*)?\b",
            r"\bmods?\b",
            r"\bmodding\b",
        ),
        True,
    ),
    (
        "ОБНОВЛЕНИЕ",
        (r"\bобновлен[а-я]*\b", r"\bupdates?\b"),
        True,
    ),
)
DEFAULT_CATEGORY = "НОВОСТЬ"
TEXT_EFFECTS = ("fire", "neon", "ice", "gold")
EFFECT_STYLES = {
    "fire": {
        "stops": (
            (150, 20, 0),
            (255, 78, 0),
            (255, 152, 16),
            (255, 216, 72),
            (255, 248, 208),
        ),
        "glow": (116, 16, 0),
        "stroke": (255, 92, 0),
        "outline": (255, 96, 0),
        "pill_outline": (150, 42, 8),
    },
    "neon": {
        "stops": (
            (0, 120, 165),
            (0, 225, 255),
            (110, 248, 255),
            (225, 255, 255),
            (255, 255, 255),
        ),
        "glow": (0, 52, 120),
        "stroke": (0, 225, 255),
        "outline": (40, 240, 255),
        "pill_outline": (255, 64, 200),
    },
    "ice": {
        "stops": (
            (25, 100, 165),
            (80, 175, 235),
            (165, 225, 252),
            (225, 248, 255),
            (255, 255, 255),
        ),
        "glow": (12, 56, 105),
        "stroke": (120, 205, 255),
        "outline": (165, 228, 255),
        "pill_outline": (64, 132, 196),
    },
    "gold": {
        "stops": (
            (115, 62, 0),
            (205, 135, 18),
            (255, 210, 65),
            (255, 244, 175),
            (255, 255, 240),
        ),
        "glow": (80, 42, 0),
        "stroke": (255, 188, 40),
        "outline": (255, 206, 72),
        "pill_outline": (150, 98, 18),
    },
}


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


def detect_category(title: str, text: str = "") -> str:
    """Detects the post type (mod, map, texture pack, etc.) from its Russian/English text."""
    title_text = _clean_title(re.sub(r"<[^>]+>", " ", title or "")).lower()
    body_text = _clean_title(re.sub(r"<[^>]+>", " ", text or "")).lower()
    body_text = re.sub(r"0x00\s*space", " ", body_text)
    best_label = DEFAULT_CATEGORY
    best_score = 0
    for label, patterns, is_generic in CATEGORY_RULES:
        title_hits = sum(
            len(re.findall(pattern, title_text, flags=re.IGNORECASE)) for pattern in patterns
        )
        body_hits = sum(
            len(re.findall(pattern, body_text, flags=re.IGNORECASE)) for pattern in patterns
        )
        # Specific content types (map, textures, shader) outrank generic "mod"/"update".
        weight = 1 if is_generic else 2
        score = (title_hits * 4 + body_hits) * weight
        if score > best_score:
            best_label, best_score = label, score
    return best_label


def _category_label(category: str | None, title: str, text: str = "") -> str:
    if category:
        label = _clean_title(category).upper()
        if label:
            return label[:14]
    return detect_category(title, text)


def _effect_color(stops: tuple[tuple[int, int, int], ...], position: float) -> tuple[int, int, int]:
    position = max(0.0, min(1.0, position)) * (len(stops) - 1)
    index = min(int(position), len(stops) - 2)
    return _mix(stops[index], stops[index + 1], position - index)


def _draw_effect_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    left_x: float,
    baseline_y: float,
    phase: float,
    effect: str,
) -> None:
    """Draws letters with a looping animated effect: fire, neon, ice or gold."""
    style = EFFECT_STYLES.get(effect, EFFECT_STYLES["fire"])
    stops = style["stops"]
    glow_color = style["glow"]
    stroke_color = style["stroke"]
    size = max(14, getattr(font, "size", 22))
    widths = [draw.textlength(character, font=font) for character in text]
    denominator = max(1, len(text) - 1)
    x = left_x
    for index, (character, width) in enumerate(zip(text, widths)):
        if character != " ":
            fraction = index / denominator
            offset_y = 0.0
            if effect == "neon":
                offset_y = size * 0.025 * math.sin(phase * math.tau * 2 + index * 0.8)
                pulse = 0.5 + 0.5 * math.sin(phase * math.tau - index * 0.55)
                position = 0.34 + 0.46 * fraction + 0.12 * pulse
            elif effect == "ice":
                offset_y = size * 0.045 * math.sin(phase * math.tau + index * 0.42)
                shimmer = 0.5 + 0.5 * math.sin(phase * math.tau - index * 0.35)
                position = 0.20 + 0.62 * fraction + 0.16 * shimmer
            elif effect == "gold":
                offset_y = size * 0.02 * math.sin(phase * math.tau * 2 + index * 0.5)
                sweep = 0.5 + 0.5 * math.sin(phase * math.tau - index * 0.5)
                position = 0.18 + 0.64 * fraction + 0.28 * sweep
            else:
                offset_y = size * 0.055 * math.sin(phase * math.tau * 2 + index * 0.9)
                position = 0.22 + 0.66 * fraction + 0.16 * math.sin(
                    phase * math.tau - index * 0.6
                )
            color = _effect_color(stops, position)
            draw.text(
                (x, baseline_y + offset_y),
                character,
                font=font,
                fill=glow_color,
                anchor="ls",
                stroke_width=max(3, size // 5),
                stroke_fill=glow_color,
            )
            draw.text(
                (x, baseline_y + offset_y),
                character,
                font=font,
                fill=color,
                anchor="ls",
                stroke_width=max(2, size // 9),
                stroke_fill=stroke_color,
            )
            draw.text(
                (x, baseline_y + offset_y),
                character,
                font=font,
                fill=color,
                anchor="ls",
            )
        x += width


def _draw_flame_icon(
    draw: ImageDraw.ImageDraw,
    center_x: float,
    bottom_y: float,
    size: float,
    phase: float,
) -> None:
    flicker = math.sin(phase * math.tau * 2)
    sway = math.sin(phase * math.tau) * 0.16
    height = size * (1.06 + 0.12 * flicker)
    half = size * 0.36
    outer = [
        (center_x + size * 0.12 * sway, bottom_y - height),
        (center_x + half * 0.85, bottom_y - height * 0.52),
        (center_x + half, bottom_y - height * 0.22),
        (center_x + half * 0.58, bottom_y),
        (center_x - half * 0.58, bottom_y),
        (center_x - half, bottom_y - height * 0.24),
        (center_x - half * 0.68, bottom_y - height * 0.5),
        (center_x - size * 0.05 + size * 0.08 * sway, bottom_y - height * 0.32),
    ]
    draw.polygon(outer, fill=(255, 74, 0))
    inner_height = height * 0.68
    inner_half = half * 0.55
    inner = [
        (center_x + size * 0.06 * sway, bottom_y - inner_height),
        (center_x + inner_half, bottom_y - inner_height * 0.38),
        (center_x + inner_half * 0.6, bottom_y),
        (center_x - inner_half * 0.6, bottom_y),
        (center_x - inner_half, bottom_y - inner_height * 0.34),
    ]
    draw.polygon(inner, fill=(255, 206, 48))
    core_height = inner_height * 0.55
    core_half = inner_half * 0.45
    draw.polygon(
        [
            (center_x, bottom_y - core_height),
            (center_x + core_half, bottom_y - core_height * 0.15),
            (center_x + core_half * 0.5, bottom_y),
            (center_x - core_half * 0.5, bottom_y),
            (center_x - core_half, bottom_y - core_height * 0.15),
        ],
        fill=(255, 248, 200),
    )


def _draw_bolt_icon(
    draw: ImageDraw.ImageDraw,
    center_x: float,
    bottom_y: float,
    size: float,
    phase: float,
) -> None:
    flicker = 0.5 + 0.5 * math.sin(phase * math.tau * 2)
    fill = _mix((0, 220, 255), (255, 255, 255), 0.32 + 0.34 * flicker)
    top = bottom_y - size * 1.02
    points = [
        (center_x + size * 0.12, top),
        (center_x - size * 0.30, bottom_y - size * 0.44),
        (center_x - size * 0.02, bottom_y - size * 0.44),
        (center_x - size * 0.16, bottom_y),
        (center_x + size * 0.32, bottom_y - size * 0.60),
        (center_x + size * 0.04, bottom_y - size * 0.60),
    ]
    draw.polygon(
        points,
        fill=fill,
        outline=(255, 80, 220),
        width=max(1, int(size * 0.07)),
    )


def _draw_snowflake_icon(
    draw: ImageDraw.ImageDraw,
    center_x: float,
    bottom_y: float,
    size: float,
    phase: float,
) -> None:
    center_y = bottom_y - size * 0.5
    radius = size * 0.5
    rotation = phase * math.tau / 6
    line_width = max(1, int(size * 0.085))
    for index in range(6):
        angle = rotation + index * math.tau / 6
        dx, dy = math.cos(angle), math.sin(angle)
        draw.line(
            (center_x, center_y, center_x + dx * radius, center_y + dy * radius),
            fill=(228, 248, 255),
            width=line_width,
        )
        branch_x = center_x + dx * radius * 0.62
        branch_y = center_y + dy * radius * 0.62
        for side in (-1, 1):
            branch_angle = angle + side * math.pi / 3
            draw.line(
                (
                    branch_x,
                    branch_y,
                    branch_x + math.cos(branch_angle) * radius * 0.30,
                    branch_y + math.sin(branch_angle) * radius * 0.30,
                ),
                fill=(136, 214, 255),
                width=max(1, line_width - 1),
            )
    core = size * 0.13
    draw.ellipse(
        (center_x - core, center_y - core, center_x + core, center_y + core),
        fill=(255, 255, 255),
    )


def _draw_star_icon(
    draw: ImageDraw.ImageDraw,
    center_x: float,
    bottom_y: float,
    size: float,
    phase: float,
) -> None:
    center_y = bottom_y - size * 0.5
    pulse = 0.5 + 0.5 * math.sin(phase * math.tau * 2)
    radius = size * (0.48 + 0.09 * pulse)
    inner = radius * 0.30
    rotation = -math.pi / 2 + phase * math.tau / 4
    points = []
    for index in range(8):
        angle = rotation + index * math.pi / 4
        current = radius if index % 2 == 0 else inner
        points.append((center_x + math.cos(angle) * current, center_y + math.sin(angle) * current))
    draw.polygon(points, fill=(255, 212, 66), outline=(255, 246, 196))
    core = radius * 0.34
    draw.ellipse(
        (center_x - core, center_y - core, center_x + core, center_y + core),
        fill=(255, 252, 228),
    )


def _draw_effect_icon(
    draw: ImageDraw.ImageDraw,
    effect: str,
    center_x: float,
    bottom_y: float,
    size: float,
    phase: float,
) -> None:
    if effect == "neon":
        _draw_bolt_icon(draw, center_x, bottom_y, size, phase)
    elif effect == "ice":
        _draw_snowflake_icon(draw, center_x, bottom_y, size, phase)
    elif effect == "gold":
        _draw_star_icon(draw, center_x, bottom_y, size, phase)
    else:
        _draw_flame_icon(draw, center_x, bottom_y, size, phase)


def _draw_effect_particles(
    draw: ImageDraw.ImageDraw,
    effect: str,
    phase: float,
    width: int,
    height: int,
    content_width: float,
    badge_top: float,
    badge_bottom: float,
    background: tuple[int, int, int],
) -> None:
    center_x = width / 2
    badge_middle = (badge_top + badge_bottom) / 2
    if effect == "neon":
        for index in range(6):
            travel = (phase * 2 + index * 0.37) % 1.0
            side = -1 if index % 2 else 1
            ember_x = center_x + side * (
                content_width / 2
                + width * 0.035 * (0.6 + 0.4 * math.sin(index * 2.1 + phase * math.tau))
            )
            ember_y = badge_middle + math.sin(
                index * 1.7 + phase * math.tau * 2
            ) * height * 0.018
            ember_color = _mix(
                background,
                (40, 240, 255) if index % 3 else (255, 80, 220),
                1.0 - travel * 0.65,
            )
            radius = 1 + index % 2
            draw.ellipse(
                (
                    ember_x - radius,
                    ember_y - radius,
                    ember_x + radius,
                    ember_y + radius,
                ),
                fill=ember_color,
            )
    elif effect == "ice":
        for index in range(7):
            travel = (phase + index * 0.16) % 1.0
            ember_x = (
                center_x
                + math.sin(index * 1.3 + phase * math.tau) * content_width * 0.52
                + (index - 3) * width * 0.018
            )
            ember_y = badge_middle + (travel * 1.6 - 0.8) * height * 0.05
            ember_color = _mix(background, (215, 246, 255), 1.0 - travel * 0.45)
            radius = 1 + index % 2
            draw.ellipse(
                (
                    ember_x - radius,
                    ember_y - radius,
                    ember_x + radius,
                    ember_y + radius,
                ),
                fill=ember_color,
            )
    elif effect == "gold":
        for index in range(5):
            ember_x = (
                center_x
                + (index - 2) * content_width * 0.27
                + math.sin(phase * math.tau + index * 1.9) * width * 0.012
            )
            ember_y = badge_top - height * 0.008 + math.sin(
                index * 2.3 + phase * math.tau
            ) * height * 0.022
            pulse = 0.5 + 0.5 * math.sin(phase * math.tau * 2 + index * 1.4)
            radius = 1.5 + 2.2 * pulse
            ember_color = _mix(
                background,
                _mix((255, 215, 90), (255, 255, 240), pulse),
                0.55 + 0.4 * pulse,
            )
            draw.polygon(
                [
                    (ember_x, ember_y - radius),
                    (ember_x + radius * 0.36, ember_y),
                    (ember_x, ember_y + radius),
                    (ember_x - radius * 0.36, ember_y),
                ],
                fill=ember_color,
            )
    else:
        for index in range(5):
            ember_phase = (phase + index * 0.21) % 1.0
            ember_x = (
                center_x
                + (index - 2) * content_width * 0.22
                + math.sin(phase * math.tau + index * 1.7) * width * 0.012
            )
            ember_y = badge_top - ember_phase * height * 0.05
            ember_color = _mix(
                background,
                _effect_color(EFFECT_STYLES["fire"]["stops"], 0.55 + 0.35 * ember_phase),
                1.0 - ember_phase * 0.75,
            )
            radius = 1 + index % 2
            draw.ellipse(
                (
                    ember_x - radius,
                    ember_y - radius,
                    ember_x + radius,
                    ember_y + radius,
                ),
                fill=ember_color,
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
    category: str | None = None,
    effect: str | None = None,
    font_family: str | None = None,
) -> Path:
    """Render a compact looping title GIF with a deterministic visual variation."""
    destination = Path(destination)
    width = max(320, min(960, int(width)))
    height = max(180, min(540, int(height)))
    frame_count = max(6, min(24, int(frame_count)))
    frame_duration_ms = max(60, min(250, int(frame_duration_ms)))
    category_text = _category_label(category, title)
    size = (width, height)
    digest = hashlib.sha256(f"{title}:{variation}".encode()).digest()
    seed = int.from_bytes(digest[:8], "big")
    randomizer = random.Random(seed)
    palette_index = seed % len(PALETTES) if theme is None or theme < 0 else theme % len(PALETTES)
    accent, secondary, background = PALETTES[palette_index]
    requested_family = (font_family or "").strip()
    family = next(
        (name for name in FONT_FAMILIES if name.lower() == requested_family.lower()),
        FONT_FAMILIES[(seed >> 8) % len(FONT_FAMILIES)],
    )
    motion = MOTION_STYLES[(seed >> 24) % len(MOTION_STYLES)]
    requested_effect = (effect or "").lower()
    effect_name = (
        requested_effect
        if requested_effect in EFFECT_STYLES
        else TEXT_EFFECTS[(seed >> 32) % len(TEXT_EFFECTS)]
    )
    effect_style = EFFECT_STYLES[effect_name]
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
        underline_y = int(height * 0.742)
        draw.rounded_rectangle(
            (underline_x, underline_y, underline_x + underline_width, underline_y + 4),
            radius=2,
            fill=_mix(accent, secondary, 0.5 + 0.5 * math.sin(phase * math.tau)),
        )

        # Animated effect badge: МОД, КАРТА, ТЕКСТУРЫ... in fire / neon / ice / gold.
        effect_font = _font(max(16, width // 27), bold=True, family="Russo One")
        effect_size = max(14, getattr(effect_font, "size", 20))
        icon_size = effect_size * 0.95
        icon_width = icon_size * 0.72
        icon_gap = max(6, width // 90)
        category_width = draw.textlength(category_text, font=effect_font)
        content_width = icon_width + icon_gap + category_width
        pad_x = max(12, int(width * 0.028))
        pad_y = max(6, int(height * 0.022))
        badge_center_y = int(height * 0.826)
        badge_left = width / 2 - content_width / 2 - pad_x
        badge_right = width / 2 + content_width / 2 + pad_x
        badge_top = badge_center_y - effect_size / 2 - pad_y
        badge_bottom = badge_center_y + effect_size / 2 + pad_y
        if badge_bottom > height - max(10, height // 24):
            badge_bottom = height - max(10, height // 24) - 1
            badge_top = badge_bottom - effect_size - pad_y * 2
            badge_center_y = (badge_top + badge_bottom) / 2
        draw.rounded_rectangle(
            (badge_left - 2, badge_top - 2, badge_right + 2, badge_bottom + 2),
            radius=max(10, width // 40),
            outline=effect_style["outline"],
            width=max(1, width // 320),
        )
        draw.rounded_rectangle(
            (badge_left, badge_top, badge_right, badge_bottom),
            radius=max(9, width // 44),
            fill=tuple(int(channel * 0.5) for channel in background),
            outline=effect_style["pill_outline"],
            width=1,
        )
        _draw_effect_particles(
            draw,
            effect_name,
            phase,
            width,
            height,
            content_width,
            badge_top,
            badge_bottom,
            background,
        )
        content_left = width / 2 - content_width / 2
        ascent, descent = effect_font.getmetrics()
        effect_baseline = badge_center_y + (ascent - descent) / 2
        _draw_effect_icon(
            draw,
            effect_name,
            content_left + icon_width / 2,
            effect_baseline - 1,
            icon_size,
            phase,
        )
        _draw_effect_text(
            draw,
            category_text,
            effect_font,
            content_left + icon_width + icon_gap,
            effect_baseline,
            phase,
            effect_name,
        )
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
