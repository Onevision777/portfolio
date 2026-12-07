"""Проверка сайта перед публикацией.

Что делает:
  * открывает index.html в браузере на ширинах из ТЗ (360, 390, 768, 1024, 1440);
  * ловит горизонтальную прокрутку и элементы, вылезшие за край;
  * собирает ошибки консоли и битые картинки;
  * проверяет, что все ссылки на месте и не ведут на пустой якорь;
  * проверяет калькулятор и форму заявки (без реальной отправки);
  * делает скриншоты первого экрана и страницы целиком.

Запуск: python _tools/qa.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent.parent
PAGE = HERE / "index.html"
OUT = HERE / "_shots"
WIDTHS = [360, 390, 768, 1024, 1440]
HEIGHT = 1000

problems: list[str] = []


def note(msg: str) -> None:
    problems.append(msg)
    print("  !", msg)


def check_widths(browser) -> None:
    print("\n== ширины и прокрутка ==")
    for w in WIDTHS:
        page = browser.new_page(viewport={"width": w, "height": HEIGHT})
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(PAGE.as_uri(), wait_until="load")
        page.wait_for_timeout(300)

        # грузим все картинки принудительно (loading="lazy" иначе не проверить)
        page.evaluate(
            """() => {
                document.querySelectorAll('img').forEach(img => {
                    img.loading = 'eager';
                    const src = img.getAttribute('src');
                    img.removeAttribute('src');
                    img.setAttribute('src', src);
                });
            }"""
        )
        try:
            page.wait_for_function(
                "() => [...document.images].every(i => i.complete && i.naturalWidth > 0)",
                timeout=15000,
            )
        except Exception:
            pass

        metrics = page.evaluate(
            """() => {
                const d = document.documentElement;
                const wide = [];
                document.querySelectorAll('body *').forEach(el => {
                    const r = el.getBoundingClientRect();
                    if (r.width > 0 && (r.right > d.clientWidth + 1 || r.left < -1)) {
                        wide.push(el.tagName.toLowerCase() +
                            (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '') +
                            ' [' + Math.round(r.left) + '..' + Math.round(r.right) + ']');
                    }
                });
                return {
                    scrollWidth: d.scrollWidth,
                    clientWidth: d.clientWidth,
                    wide: wide.slice(0, 10),
                    title: document.title,
                    h1: document.querySelectorAll('h1').length,
                    imgs: [...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.currentSrc || i.src)
                };
            }"""
        )

        overflow = metrics["scrollWidth"] - metrics["clientWidth"]
        status = "OK" if overflow <= 0 else f"ПРОКРУТКА {overflow} px"
        print(f"{w:>5} px  {metrics['scrollWidth']}/{metrics['clientWidth']}  {status}")
        if overflow > 0:
            note(f"{w} px: горизонтальная прокрутка {overflow} px")
            for item in metrics["wide"]:
                print("        ", item)
        if metrics["h1"] != 1:
            note(f"{w} px: заголовков h1 — {metrics['h1']}, должен быть один")
        if metrics["imgs"]:
            note(f"{w} px: не загрузились картинки: {metrics['imgs']}")
        if errors:
            note(f"{w} px: ошибки консоли: {errors[:3]}")

        page.screenshot(path=str(OUT / f"layout-{w}.png"))
        if w in (390, 1440):
            page.screenshot(path=str(OUT / f"full-{w}.png"), full_page=True)
        page.close()


def check_links(browser) -> None:
    print("\n== ссылки ==")
    page = browser.new_page(viewport={"width": 1440, "height": HEIGHT})
    page.goto(PAGE.as_uri(), wait_until="load")

    links = page.evaluate(
        """() => [...document.querySelectorAll('a[href]')].map(a => ({
            href: a.getAttribute('href'),
            text: (a.textContent || '').trim().slice(0, 40)
        }))"""
    )
    external = [l for l in links if l["href"].startswith("http")]
    anchors = [l for l in links if l["href"].startswith("#")]
    mailto = [l for l in links if l["href"].startswith("mailto:")]
    local = [l for l in links if not l["href"].startswith(("http", "#", "mailto:"))]

    print(f"внешних: {len(external)}, якорей: {len(anchors)}, почта: {len(mailto)}, файлов: {len(local)}")

    ids = set(page.evaluate("() => [...document.querySelectorAll('[id]')].map(e => e.id)"))
    for a in anchors:
        if a["href"] != "#" and a["href"][1:] not in ids:
            note(f"якорь {a['href']} не находит элемент (ссылка «{a['text']}»)")

    for a in local:
        target = (HERE / a["href"]).resolve()
        if not target.exists():
            note(f"нет файла по ссылке {a['href']}")

    for a in external:
        if "t.me" in a["href"] or "github" in a["href"]:
            continue
        note(f"непроверенная внешняя ссылка: {a['href']}")

    print("внешние ссылки:")
    for a in sorted({l["href"] for l in external}):
        print("   ", a)
    page.close()


def check_calc(browser) -> None:
    print("\n== калькулятор ==")
    page = browser.new_page(viewport={"width": 1440, "height": HEIGHT})
    page.goto(PAGE.as_uri(), wait_until="load")

    def total() -> str:
        return page.inner_text("#calcTotal").replace("\u00a0", " ").strip()

    cases = [
        ("титры, 30 мин", 30, "60", [], "1 800 ₽"),
        ("автопрогон, 30 мин", 30, "100", [], "3 000 ₽"),
        ("с вычиткой, 60 мин", 60, "220", [], "13 200 ₽"),
        ("автопрогон 30 + голос", 30, "100", ["voice"], "3 800 ₽"),
        ("автопрогон 30 + голос + срочно", 30, "100", ["voice", "urgent"], "4 940 ₽"),
    ]

    for label, minutes, rate, opts, expected in cases:
        page.fill("#calcMinutes", str(minutes))
        page.check(f'input[name="tariff"][value="{rate}"]')
        for value in ["voice", "glossary", "urgent"]:
            box = page.locator(f'input[name="opt"][value="{value}"]')
            if value in opts:
                box.check()
            else:
                box.uncheck()
        page.wait_for_timeout(120)
        got = total()
        ok = got == expected
        print(f"{label:38} {got:>10}  {'OK' if ok else 'ЖДАЛИ ' + expected}")
        if not ok:
            note(f"калькулятор «{label}»: получилось {got}, ждали {expected}")

    # ссылка «Обсудить расчёт» должна содержать сумму
    href = page.get_attribute("#calcToTelegram", "href") or ""
    if "t.me/Onevision777" not in href or "text=" not in href:
        note("кнопка «Обсудить расчёт» не ведёт в Telegram с текстом")
    page.close()


def check_form(browser) -> None:
    print("\n== форма заявки ==")
    page = browser.new_page(viewport={"width": 1440, "height": HEIGHT})
    page.goto(PAGE.as_uri(), wait_until="load")

    page.click("#leadForm button[type=submit]")
    page.wait_for_timeout(150)
    msg = page.inner_text("#leadStatus")
    print("пустая форма:", msg or "— нет сообщения")
    if "как к вам обращаться" not in msg.lower():
        note("форма не просит имя при пустом вводе")

    page.fill("#leadName", "Олег")
    page.click("#leadForm button[type=submit]")
    page.wait_for_timeout(150)
    msg = page.inner_text("#leadStatus")
    print("без контакта:", msg or "— нет сообщения")
    if "контакт" not in msg.lower():
        note("форма не просит контакт")

    # перехватываем открытие нового окна вместо реального перехода
    opened: list[str] = []
    page.expose_function("__capture", lambda url: opened.append(url))
    page.evaluate(
        """() => { window.open = (url) => { window.__capture(url); return {}; }; }"""
    )
    page.fill("#leadContact", "@oleg_test")
    page.click("#leadForm button[type=submit]")
    page.wait_for_timeout(200)

    if not opened:
        note("форма не открыла ссылку Telegram")
    else:
        url = opened[0]
        print("ссылка:", url[:110], "…")
        if not url.startswith("https://t.me/Onevision777?text="):
            note(f"форма открыла не ту ссылку: {url[:80]}")
        if "%D0%9E%D0%BB%D0%B5%D0%B3" not in url:
            note("в тексте сообщения нет имени")

    page.close()


def check_text(browser) -> None:
    print("\n== текст и метаданные ==")
    page = browser.new_page(viewport={"width": 1440, "height": HEIGHT})
    page.goto(PAGE.as_uri(), wait_until="load")

    meta = page.evaluate(
        """() => ({
            title: document.title,
            desc: (document.querySelector('meta[name=description]') || {}).content || '',
            og: [...document.querySelectorAll('meta[property^="og:"]')].map(m => m.getAttribute('property')),
            lang: document.documentElement.lang,
            h: [...document.querySelectorAll('h1,h2,h3')].map(h => h.tagName + ': ' + h.textContent.trim().slice(0, 60))
        })"""
    )
    print("title:", meta["title"])
    print("description:", meta["desc"][:90], "…")
    print("og:", ", ".join(meta["og"]))
    print("язык:", meta["lang"], "| заголовков:", len(meta["h"]))

    if not meta["title"] or len(meta["title"]) > 70:
        note(f"длина title {len(meta['title'])} символов (норма до 70)")
    if not meta["desc"] or not (80 <= len(meta["desc"]) <= 200):
        note(f"длина description {len(meta['desc'])} (норма 80–200)")
    if meta["lang"] != "ru":
        note("не указан язык ru")

    body = page.inner_text("body")
    for junk in ("Lorem", "lorem", "TODO", "undefined", "null ₽", "NaN"):
        if junk in body:
            note(f"в тексте осталось «{junk}»")

    if "…" in body:
        print("  (многоточие в тексте — проверьте, это по смыслу или обрезка)")

    # контраст: считаем для всех текстовых блоков
    low = page.evaluate(
        """() => {
            const lum = (c) => {
                const nums = String(c).match(/[0-9.]+/g);
                if (!nums || nums.length < 3) return 0;
                const [r,g,b] = nums.slice(0,3).map(v => {
                    v = parseFloat(v)/255;
                    return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4);
                });
                return 0.2126*r + 0.7152*g + 0.0722*b;
            };
            const parse = (c) => {
                const n = String(c).match(/[0-9.]+/g);
                if (!n) return null;
                return { r: +n[0], g: +n[1], b: +n[2], a: n.length > 3 ? +n[3] : 1 };
            };
            const bgOf = (el) => {
                // собираем фон снизу вверх и смешиваем с учётом прозрачности
                const stack = [];
                let node = el;
                while (node && node !== document.documentElement) {
                    const c = parse(getComputedStyle(node).backgroundColor);
                    if (c && c.a > 0) stack.push(c);
                    node = node.parentElement;
                }
                stack.push({ r: 255, g: 255, b: 255, a: 1 });
                let out = stack[stack.length - 1];
                for (let i = stack.length - 2; i >= 0; i--) {
                    const t = stack[i];
                    out = {
                        r: t.r * t.a + out.r * (1 - t.a),
                        g: t.g * t.a + out.g * (1 - t.a),
                        b: t.b * t.a + out.b * (1 - t.a),
                        a: 1
                    };
                }
                return out;
            };
            const out = [];
            document.querySelectorAll('p, li, h1, h2, h3, h4, span, a, b, small, dt, dd, figcaption, label').forEach(el => {
                if (!el.textContent.trim() || el.children.length > 2) return;
                if (el.closest('video')) return; // запасной текст внутри плеера не отображается
                const st = getComputedStyle(el);
                if (st.visibility === 'hidden' || st.display === 'none' || parseFloat(st.opacity) < 0.5) return;
                const size = parseFloat(st.fontSize);
                const weight = parseInt(st.fontWeight) || 400;
                const large = size >= 24 || (size >= 18.66 && weight >= 700);
                const bgc = bgOf(el);
                const r = (lum(st.color) + 0.05) / (lum(`rgb(${bgc.r},${bgc.g},${bgc.b})`) + 0.05);
                const ratio = r < 1 ? 1/r : r;
                const need = large ? 3 : 4.5;
                if (ratio < need) out.push(Math.round(ratio*100)/100 + ' : ' + el.tagName + ' "' + el.textContent.trim().slice(0,28) + '" ' + st.color + ' на rgb(' + Math.round(bgc.r) + ',' + Math.round(bgc.g) + ',' + Math.round(bgc.b) + ')');
            });
            return out.slice(0, 12);
        }"""
    )
    if low:
        print("низкий контраст:")
        for item in low:
            print("   ", item)
            problems.append("контраст: " + item)
    else:
        print("контраст: все проверенные блоки проходят")

    page.close()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        check_widths(browser)
        check_links(browser)
        check_calc(browser)
        check_form(browser)
        check_text(browser)
        browser.close()

    print("\n== итог ==")
    if problems:
        print(f"замечаний: {len(problems)}")
        for p in problems:
            print(" -", p)
        return 1
    print("замечаний нет")
    return 0


if __name__ == "__main__":
    sys.exit(main())
