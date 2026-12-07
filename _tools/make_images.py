"""Подготовка картинок для сайта-портфолио ONEVISION.

Берёт готовые скриншоты из рабочих папок, сжимает в WebP (до 300 КБ на файл)
и складывает в assets/img. Видео не трогает.

Запуск: python _tools/make_images.py
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
IMG = HERE / "assets" / "img"
MEDIA = HERE / "assets" / "media"

SHOTS = Path(r"C:\Users\user\Documents\Zerocoder\_shots")
DOCS = Path(r"C:\Users\user\Desktop\github-profile-Onevision777\docs")
DEMO = Path(r"C:\Users\user\Documents\Zerocoder\Demo_dublyazh")
FFMPEG = Path(r"C:\ComfyUI\tools\bin\ffmpeg.exe")

# (источник, имя на сайте, максимальная ширина)
JOBS = [
    (IMG / "src-otzvuk-pult.png", "otzvuk-pult.webp", 1400),
    (SHOTS / "otzvuk-report.png", "otzvuk-report.webp", 1200),
    (SHOTS / "otzvuk-output.png", "otzvuk-output.webp", 1300),
    (DOCS / "otzvuk-raschet.png", "raschet.webp", 1300),
    (DOCS / "autoflow-kanban.png", "autoflow.webp", 1500),
    (DOCS / "wbflow-table.png", "wbflow.webp", 1500),
    (DOCS / "nutriflow.png", "nutriflow.webp", 1500),
    (IMG / "src-kira-dialog.png", "kira.webp", 1280),
]

MAX_BYTES = 300 * 1024


def shrink(src: Path, dst: Path, max_w: int) -> None:
    im = Image.open(src)
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA")

    if im.width > max_w:
        h = round(im.height * max_w / im.width)
        im = im.resize((max_w, h), Image.LANCZOS)

    for quality in (84, 80, 74, 68, 60, 50):
        im.save(dst, "WEBP", quality=quality, method=6)
        if dst.stat().st_size <= MAX_BYTES:
            break

    print(f"{dst.name:26} {im.width}x{im.height}  {dst.stat().st_size // 1024} КБ")


def poster(video: Path, dst: Path, seconds: str = "00:00:03") -> None:
    subprocess.run(
        [
            str(FFMPEG), "-v", "error", "-y",
            "-ss", seconds, "-i", str(video),
            "-vframes", "1", "-vf", "scale=1280:-2",
            str(dst.with_suffix(".png")),
        ],
        check=True,
    )
    shrink(dst.with_suffix(".png"), dst, 1280)
    dst.with_suffix(".png").unlink(missing_ok=True)


def copy_video(src: Path, name: str) -> None:
    dst = MEDIA / name
    shutil.copy2(src, dst)
    print(f"{dst.name:26} {dst.stat().st_size / 1024 / 1024:.1f} МБ")


def main() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    MEDIA.mkdir(parents=True, exist_ok=True)

    for src, name, max_w in JOBS:
        if not src.exists():
            raise SystemExit(f"Нет исходника: {src}")
        shrink(src, IMG / name, max_w)

    poster(DEMO / "Дубляж (финал).mp4", IMG / "poster-dub.webp")
    poster(DEMO / "Оригинал (финал).mp4", IMG / "poster-orig.webp")

    copy_video(DEMO / "Оригинал (финал).mp4", "demo-original.mp4")
    copy_video(DEMO / "Дубляж (финал).mp4", "demo-dublyazh.mp4")

    # исходник скриншота Кира больше не нужен
    (IMG / "src-kira-dialog.png").unlink(missing_ok=True)
    (IMG / "src-otzvuk-pult.png").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
