"""Фавикон и картинка для соцсетей из официальных файлов бренда.

Знак не перерисовывается: берётся onevision-butterfly.svg и логотип
onevision-horizontal-light.svg, рендерится в Edge и обрезается по полю.

Запуск: python _tools/make_brand_assets.py
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from urllib.parse import quote

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
IMG = HERE / "assets" / "img"
BRAND = Path(r"C:\Users\user\Documents\ДИЗАЙН\Бренд ONEVISION")
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
TMP = Path(os.environ["TEMP"])


def file_url(path: Path) -> str:
    return "file:///" + quote(str(path).replace("\\", "/"))


def shoot(html: str, width: int, height: int, out: Path, transparent: bool = False) -> Image.Image:
    page = TMP / "_brand_tmp.html"
    page.write_text(html, encoding="utf-8")
    args = [
        str(EDGE), "--headless", "--disable-gpu",
        f"--window-size={width},{height}",
        f"--screenshot={out}",
        file_url(page),
    ]
    if transparent:
        args.insert(3, "--default-background-color=00000000")
    subprocess.run(args, check=True, capture_output=True)
    return Image.open(out)


def make_favicons() -> None:
    svg = BRAND / "onevision-butterfly.svg"
    shot = shoot(
        f'<body style="margin:0;background:transparent">'
        f'<img src="{file_url(svg)}" width="512" height="414" style="display:block"></body>',
        512, 414, TMP / "_fly.png", transparent=True,
    ).convert("RGBA")

    canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    canvas.alpha_composite(shot, (0, (512 - shot.height) // 2))
    canvas.resize((180, 180), Image.LANCZOS).save(IMG / "apple-touch-icon.png")
    canvas.resize((64, 64), Image.LANCZOS).save(IMG / "favicon-64.png")
    canvas.resize((32, 32), Image.LANCZOS).save(IMG / "favicon-32.png")
    print("favicon:", (IMG / "favicon-64.png").stat().st_size, "байт")


def make_og() -> None:
    logo = IMG / "logo-light.svg"
    # вставляем SVG текстом: как <img> он получает белую подложку и пачкает градиент
    logo_svg = logo.read_text(encoding="utf-8").replace(
        'viewBox="37 120 200 46"', 'viewBox="37 120 200 46" width="243" height="56"'
    )
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head>
<body style="margin:0;width:1200px;height:630px;background:#F8FAFC;font-family:'Segoe UI',sans-serif">
  <div style="position:absolute;inset:0;background:
      radial-gradient(900px 420px at 88% 8%, rgba(0,220,197,.16), transparent 70%),
      radial-gradient(760px 420px at 8% 100%, rgba(25,102,229,.13), transparent 72%)"></div>
  <div style="position:relative;padding:64px 72px;height:100%;box-sizing:border-box;display:flex;flex-direction:column">
    <div style="align-self:flex-start">{logo_svg}</div>
    <div style="margin-top:auto">
      <div style="font-size:60px;line-height:1.08;font-weight:700;letter-spacing:-.03em;color:#0F172A;max-width:900px">
        Дубляж видео на русский — вашим голосом
      </div>
      <div style="margin-top:26px;font-size:26px;color:#475569">
        100–220 ₽ за минуту · всё считается на моём компьютере
      </div>
    </div>
    <div style="margin-top:36px;padding-top:24px;border-top:1px solid #E2E8F0;display:flex;
                justify-content:space-between;font-size:21px;color:#64748B">
      <span>ONEVISION · Олег Руднев</span>
      <span>onevision.studio777@gmail.com</span>
    </div>
  </div>
</body></html>"""
    im = shoot(html, 1200, 630, TMP / "_og.png").convert("RGB")
    im.save(IMG / "og.jpg", "JPEG", quality=88, optimize=True, progressive=True)
    print("og.jpg:", (IMG / "og.jpg").stat().st_size // 1024, "КБ")


if __name__ == "__main__":
    make_favicons()
    make_og()
