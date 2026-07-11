from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT_DIR = Path(__file__).resolve().parents[1]
CLIP_DIR = ROOT_DIR / "data" / "clips"
GLOSSES = ["I", "WANT", "GO", "SCHOOL"]
WIDTH = 640
HEIGHT = 360
DURATION_SECONDS = 1
FPS = 24

BACKGROUNDS = {
    "I": (40, 82, 122),
    "WANT": (42, 112, 92),
    "GO": (122, 83, 45),
    "SCHOOL": (92, 64, 130),
}


def import_moviepy_image_clip():
    try:
        from moviepy import ImageClip
    except ImportError:
        from moviepy.editor import ImageClip
    return ImageClip


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "arial.ttf",
        "Arial.ttf",
        "DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_frame(gloss: str) -> np.ndarray:
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUNDS[gloss])
    draw = ImageDraw.Draw(image)

    font = load_font(96 if len(gloss) <= 4 else 76)
    label = gloss
    bbox = draw.textbbox((0, 0), label, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    x = (WIDTH - text_width) / 2
    y = (HEIGHT - text_height) / 2 - 8

    draw.text((x + 3, y + 3), label, font=font, fill=(0, 0, 0))
    draw.text((x, y), label, font=font, fill=(255, 255, 255))

    footer = "Eshara demo avatar clip"
    footer_font = load_font(24)
    footer_bbox = draw.textbbox((0, 0), footer, font=footer_font)
    footer_width = footer_bbox[2] - footer_bbox[0]
    draw.text(
        ((WIDTH - footer_width) / 2, HEIGHT - 52),
        footer,
        font=footer_font,
        fill=(230, 236, 240),
    )

    return np.array(image)


def with_duration(clip, duration_seconds: int):
    if hasattr(clip, "with_duration"):
        return clip.with_duration(duration_seconds)
    return clip.set_duration(duration_seconds)


def create_clip(gloss: str) -> Path:
    ImageClip = import_moviepy_image_clip()
    output_path = CLIP_DIR / f"{gloss}.mp4"
    frame = make_frame(gloss)
    clip = with_duration(ImageClip(frame), DURATION_SECONDS)
    try:
        clip.write_videofile(
            str(output_path),
            fps=FPS,
            codec="libx264",
            audio=False,
            logger=None,
        )
    finally:
        clip.close()
    return output_path


def main() -> None:
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    created = [create_clip(gloss) for gloss in GLOSSES]
    for path in created:
        print(f"created {path}")


if __name__ == "__main__":
    main()
