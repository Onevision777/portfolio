"""Проверка вёрстки: скриншоты на нужных ширинах и поиск горизонтальной прокрутки.

Запускает Edge в headless-режиме на файле index.html, для каждой ширины
снимает скриншот и измеряет ширину документа, чтобы поймать горизонтальную
прокрутку (требование ТЗ: 360, 390, 768, 1024, 1440 px — без прокрутки).

Запуск: python _tools/check_layout.py
"""

from __future__ import annotations

import html
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SRC = HERE / "index.html"
OUT = HERE / "_shots"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
TMP = Path(os.environ["TEMP"])

WIDTHS = [360, 390, 768, 1024, 1440]
HEIGHTS = {360: 900, 390: 900, 768: 1000, 1024: 1000, 1440: 1000}

PROBE = """
<script>
window.addEventListener('load', function () {
  var d = document.documentElement;
  var wide = [];
  document.querySelectorAll('body *').forEach(function (el) {
    var r = el.getBoundingClientRect();
    if (r.width > 0 && (r.right > d.clientWidth + 1 || r.left < -1)) {
      wide.push(el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : '') +
        ' [' + Math.round(r.left) + '..' + Math.round(r.right) + ']');
    }
  });
  var res = {
    scrollWidth: d.scrollWidth,
    clientWidth: d.clientWidth,
    bodyScroll: document.body.scrollWidth,
    overflow: d.scrollWidth - d.clientWidth,
    wide: wide.slice(0, 12)
  };
  document.title = 'PROBE:' + JSON.stringify(res);
  var box = document.createElement('pre');
  box.id = 'probe';
  box.textContent = JSON.stringify(res);
  document.body.appendChild(box);
});
</script>
"""


def probe(width: int) -> dict:
    page = TMP / f"_probe_{width}.html"
    src = SRC.read_text(encoding="utf-8")
    src = src.replace("</body>", PROBE + "</body>")
    page.write_text(src, encoding="utf-8")

    out = OUT / f"layout-{width}.png"
    subprocess.run(
        [
            str(EDGE), "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
            f"--window-size={width},{HEIGHTS[width]}",
            f"--screenshot={out}",
            page.as_uri(),
        ],
        check=True, capture_output=True,
    )

    dom = subprocess.run(
        [str(EDGE), "--headless", "--disable-gpu", "--force-device-scale-factor=1", f"--window-size={width},{HEIGHTS[width]}",
         "--virtual-time-budget=2500", "--dump-dom", page.as_uri()],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout

    match = re.search(r'<pre id="probe">(.*?)</pre>', dom, re.S)
    if not match:
        return {"error": "проба не сработала"}
    raw = html.unescape(match.group(1))
    import json
    return json.loads(raw)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    bad = 0
    for w in WIDTHS:
        data = probe(w)
        if "error" in data:
            print(f"{w:>5} px  ОШИБКА: {data['error']}")
            bad += 1
            continue
        overflow = data["overflow"]
        mark = "OK" if overflow <= 0 else f"ПРОКРУТКА {overflow} px"
        print(f"{w:>5} px  документ {data['scrollWidth']} / окно {data['clientWidth']}  {mark}")
        if overflow > 0:
            bad += 1
            for item in data.get("wide", []):
                print("        выход за край:", item)
    print("\nСкриншоты:", OUT)


if __name__ == "__main__":
    main()
