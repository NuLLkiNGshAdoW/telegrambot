"""Lightweight animated title cards for text-only Telegram posts."""

from __future__ import annotations

import hashlib
import math
import random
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


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    bundled_font = Path(__file__).resolve().parent / "fonts" / "NotoSans-Variable.ttf"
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
                    axes = font.get_variation_axes()
                    values = [axis["default"] for axis in axes]
                    for index, axis in enumerate(axes):
                        name = axis["name"].decode("ascii", errors="ignore").lower()
                        if name == "weight":
                            values[index] = 700 if bold else 400
                        elif name == "width":
                            values[index] = 96
                    font.set_variation_by_axes(values)
                return font
        except OSError:
            continue
    return ImageFont.load_default()


def _fit_title(
    title: str, draw: ImageDraw.ImageDraw, max_width: int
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

    for size in range(48, 29, -2):
        font = _font(size)
        lines = wrap(font)
        if len(lines) <= 3:
            return chr(10).join(lines), font

    font = _font(30)
    lines = wrap(font)[:3]
    if lines:
        last = lines[-1]
        while last and draw.textlength(last + "…", font=font) > max_width:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return chr(10).join(lines), font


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
    digest = hashlib.sha256(f"{title}:{variation}".encode("utf-8")).digest()
    seed = int.from_bytes(digest[:8], "big")
    randomizer = random.Random(seed)
    palette_index = seed % len(PALETTES) if theme is None or theme < 0 else theme % len(PALETTES)
    accent, secondary, background = PALETTES[palette_index]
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

        title_text, title_font = _fit_title(title, draw, int(width * 0.78))
        spacing = max(2, width // 160)
        bounds = draw.multiline_textbbox(
            (0, 0), title_text, font=title_font, spacing=spacing,
            align="center", stroke_width=2,
        )
        text_width = bounds[2] - bounds[0]
        text_height = bounds[3] - bounds[1]
        x = (width - text_width) // 2
        y = int(height * 0.515) - text_height // 2
        shadow_offset = 2 + int((math.sin(phase * math.tau) + 1) * 0.5)
        shadow_color = tuple(int(channel * 0.44) for channel in accent)
        draw.multiline_text(
            (x + shadow_offset, y + shadow_offset),
            title_text,
            font=title_font,
            fill=shadow_color,
            spacing=spacing,
            align="center",
        )
        draw.multiline_text(
            (x, y), title_text, font=title_font, fill=(255, 255, 255),
            spacing=spacing, align="center",
            stroke_width=1, stroke_fill=tuple(int(c * 0.62) for c in accent),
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
