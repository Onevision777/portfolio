"""Компактные SVG логотипа для сайта из официального листа бренда.

Что делает:
  * берёт из листа одну компоновку (её группу) и только те градиенты,
    на которые эта группа ссылается;
  * выбрасывает подложку карточки: в листе каждая компоновка лежит на белой
    (или тёмной) скруглённой плашке, в готовом логотипе она не нужна;
  * ставит viewBox по границам видимого знака плюс небольшое поле,
    чтобы крыло и последняя буква не упирались в край картинки.

Контуры, надпись и градиенты не меняются — только рамка и подложка.
Исходники в папке бренда не изменяются. Запуск: python _tools/make_logo_svg.py
"""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
IMG = HERE / "assets" / "img"
BRAND = Path(r"C:\Users\user\Documents\ДИЗАЙН\Бренд ONEVISION")
SRC = BRAND / "ONEVISION · логотипы для экспорта.svg"

# группа карточки -> имя файла
# видимый знак на листе занимает 40 123 194 40; поля по 3 единицы с каждой стороны
CARDS = {
    "clip2_33_1345": ("logo-light.svg", "37 120 200 46"),   # горизонтальная, светлый фон
    "clip3_33_1345": ("logo-dark.svg", "293 120 200 46"),   # горизонтальная, тёмный фон
}

# подложки карточек: белая у светлых компоновок, тёмная у тёмных
BACKDROPS = re.compile(r'<rect[^>]*fill="(?:white|#FFFFFF|#ffffff|#151B25)"[^>]*/>')


def take_group(sheet: str, clip_id: str) -> str:
    start = sheet.index(f'<g clip-path="url(#{clip_id})">')
    tail = sheet[start:]
    end = re.search(r"</g>\s*(?:<g clip-path=\"url\(#clip[345]_33_1345\)\">|</svg>)", tail)
    if end is None:
        raise SystemExit(f"не найден конец группы {clip_id}")
    group = tail[: end.start() + len("</g>")]

    # обрезать не нужно: группа и так ограничена своей карточкой
    group = group.replace(f'<g clip-path="url(#{clip_id})">', "<g>", 1)
    return BACKDROPS.sub("", group)


def take_defs(sheet: str, body: str) -> str:
    """Только те градиенты, на которые ссылается эта компоновка."""
    used = []
    for ref in re.findall(r"url\(#([^)]+)\)", body):
        if ref not in used:
            used.append(ref)

    parts = []
    for ref in used:
        for tag in ("linearGradient", "radialGradient"):
            match = re.search(rf'(<{tag} id="{ref}".*?</{tag}>)', sheet, re.S)
            if match:
                parts.append(match.group(1))
                break
    return "\n".join(parts)


def build(sheet: str, clip_id: str, view_box: str, name: str) -> Path:
    body = take_group(sheet, clip_id)
    defs = take_defs(sheet, body)

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}" '
        f'role="img" aria-label="ONEVISION" fill="none">\n'
        f"<defs>\n{defs}\n</defs>\n{body}\n</svg>\n"
    )
    out = IMG / name
    out.write_text(svg, encoding="utf-8")
    print(f"{name:18} {out.stat().st_size // 1024} КБ, подложек внутри: {len(BACKDROPS.findall(body))}")
    return out


def main() -> None:
    sheet = SRC.read_text(encoding="utf-8")
    for clip_id, (name, view_box) in CARDS.items():
        build(sheet, clip_id, view_box, name)


if __name__ == "__main__":
    main()
