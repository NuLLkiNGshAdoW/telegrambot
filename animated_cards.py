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
FIRE_STOPS = (
    (150, 20, 0),
    (255, 78, 0),
    (255, 152, 16),
    (255, 216, 72),
    (255, 248, 208),
)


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
    title_text = _clean_title(title).lower()
    body_text = _clean_title(text).lower()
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


def _fire_color(position: float) -> tuple[int, int, int]:
    position = max(0.0, min(1.0, position)) * (len(FIRE_STOPS) - 1)
    index = min(int(position), len(FIRE_STOPS) - 2)
    return _mix(FIRE_STOPS[index], FIRE_STOPS[index + 1], position - index)


def _draw_fire_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    left_x: float,
    baseline_y: float,
    phase: float,
) -> None:
    """Draws letters with flickering flame colors and a hot ember outline."""
    size = max(14, getattr(font, "size", 22))
    widths = [draw.textlength(character, font=font) for character in text]
    denominator = max(1, len(text) - 1)
    x = left_x
    for index, (character, width) in enumerate(zip(text, widths)):
        if character != " ":
            flicker = math.sin(phase * math.tau * 2 + index * 0.9)
            offset_y = size * 0.055 * flicker
            position = index / denominator + 0.16 * math.sin(
                phase * math.tau - index * 0.6
            )
            color = _fire_color(0.22 + 0.66 * max(0.0, min(1.0, position)))
            draw.text(
                (x, baseline_y + offset_y),
                character,
                font=font,
                fill=(116, 16, 0),
                anchor="ls",
                stroke_width=max(3, size // 5),
                stroke_fill=(116, 16, 0),
            )
            draw.text(
                (x, baseline_y + offset_y),
                character,
                font=font,
                fill=color,
                anchor="ls",
                stroke_width=max(2, size // 9),
                stroke_fill=(255, 92, 0),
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
        underline_y = int(height * 0.742)
        draw.rounded_rectangle(
            (underline_x, underline_y, underline_x + underline_width, underline_y + 4),
            radius=2,
            fill=_mix(accent, secondary, 0.5 + 0.5 * math.sin(phase * math.tau)),
        )

        # Animated fire-text post type badge: МОД, КАРТА, ТЕКСТУРЫ, ШЕЙДЕРЫ...
        fire_font = _font(max(16, width // 27), bold=True, family="Russo One")
        fire_size = max(14, getattr(fire_font, "size", 20))
        flame_size = fire_size * 0.95
        flame_width = flame_size * 0.72
        flame_gap = max(6, width // 90)
        category_width = draw.textlength(category_text, font=fire_font)
        content_width = flame_width + flame_gap + category_width
        pad_x = max(12, int(width * 0.028))
        pad_y = max(6, int(height * 0.022))
        badge_center_y = int(height * 0.826)
        badge_left = width / 2 - content_width / 2 - pad_x
        badge_right = width / 2 + content_width / 2 + pad_x
        badge_top = badge_center_y - fire_size / 2 - pad_y
        badge_bottom = badge_center_y + fire_size / 2 + pad_y
        if badge_bottom > height - max(10, height // 24):
            badge_bottom = height - max(10, height // 24) - 1
            badge_top = badge_bottom - fire_size - pad_y * 2
            badge_center_y = (badge_top + badge_bottom) / 2
        draw.rounded_rectangle(
            (badge_left - 2, badge_top - 2, badge_right + 2, badge_bottom + 2),
            radius=max(10, width // 40),
            outline=(255, 96, 0),
            width=max(1, width // 320),
        )
        draw.rounded_rectangle(
            (badge_left, badge_top, badge_right, badge_bottom),
            radius=max(9, width // 44),
            fill=tuple(int(channel * 0.5) for channel in background),
            outline=(150, 42, 8),
            width=1,
        )
        # Rising embers around the fire badge.
        for ember_index in range(5):
            ember_phase = (phase + ember_index * 0.21) % 1.0
            ember_x = (
                width / 2
                + (ember_index - 2) * content_width * 0.22
                + math.sin(phase * math.tau + ember_index * 1.7) * width * 0.012
            )
            ember_y = badge_top - ember_phase * height * 0.05
            ember_color = _mix(
                background,
                _fire_color(0.45 + 0.4 * ember_phase),
                1.0 - ember_phase * 0.75,
            )
            ember_radius = 1 + ember_index % 2
            draw.ellipse(
                (
                    ember_x - ember_radius,
                    ember_y - ember_radius,
                    ember_x + ember_radius,
                    ember_y + ember_radius,
                ),
                fill=ember_color,
            )
        content_left = width / 2 - content_width / 2
        ascent, descent = fire_font.getmetrics()
        fire_baseline = badge_center_y + (ascent - descent) / 2
        _draw_flame_icon(
            draw,
            content_left + flame_width / 2,
            fire_baseline - 1,
            flame_size,
            phase,
        )
        _draw_fire_text(
            draw,
            category_text,
            fire_font,
            content_left + flame_width + flame_gap,
            fire_baseline,
            phase,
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
