"""
Instagram Yorum Botu — Playwright Async (CDP modu)
  • Tüm postlara EŞ ZAMANLI yorum yapar (her post ayrı sekme)
  • Halihazırda açık Chrome'a CDP ile bağlanır
  • Etiket permütasyonlarını sırayla döner
  • Hata olursa o sekmeyi atlar, diğerleri devam eder
  • Ctrl+C ile düzgünce durur

Kullanım:
  1. start_chrome.bat dosyasını çalıştır
  2. Instagram'da oturumunun açık olduğunu doğrula
  3. python bot.py
  4. Durdurmak için: Ctrl+C
"""

import asyncio
import itertools
import json
import logging
import random
import sys
import time
from pathlib import Path

import colorlog
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

import config


# ─── Log Sistemi ─────────────────────────────────────────────────────────────

def setup_logger() -> logging.Logger:
    logger = logging.getLogger("instagram-bot")
    logger.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(colorlog.ColoredFormatter(
        "%(log_color)s%(asctime)s [%(levelname)s]%(reset)s %(message)s",
        datefmt="%H:%M:%S",
        log_colors={
            "DEBUG":    "cyan",
            "INFO":     "green",
            "WARNING":  "yellow",
            "ERROR":    "red",
            "CRITICAL": "bold_red",
        },
    ))

    file_handler = logging.FileHandler(config.LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    return logger


log = setup_logger()


# ─── Yardımcı Fonksiyonlar ────────────────────────────────────────────────────

def load_posts(path: str) -> list[str]:
    posts = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            posts.append(line)
    if not posts:
        log.critical("posts.txt içinde geçerli URL bulunamadı!")
        sys.exit(1)
    log.info(f"{len(posts)} post URL'si yüklendi.")
    return posts


def load_tags(path: str) -> list[str]:
    tags = json.loads(Path(path).read_text(encoding="utf-8"))
    if not tags:
        log.critical("comments.json boş!")
        sys.exit(1)
    log.info(f"{len(tags)} etiket yüklendi.")
    return tags


def build_permutations(tags: list[str], per_comment: int) -> list[str]:
    if per_comment > len(tags):
        per_comment = len(tags)
    perms = [" ".join(p) for p in itertools.permutations(tags, per_comment)]
    random.shuffle(perms)
    log.info(
        f"Permütasyon üretildi: {len(tags)} etiket × {per_comment}'li gruplar "
        f"= {len(perms)} farklı yorum"
    )
    return perms


# ─── Instagram Yorum Gönderme (Async) ────────────────────────────────────────

COMMENT_BOX_SELECTORS = [
    "textarea[placeholder*='yorum']",
    "textarea[placeholder*='Yorum']",
    "textarea[placeholder*='comment']",
    "textarea[placeholder*='Comment']",
    "textarea[aria-label*='yorum']",
    "textarea[aria-label*='comment']",
    "form textarea",
]


async def find_comment_box(page):
    for sel in COMMENT_BOX_SELECTORS:
        try:
            loc = page.locator(sel).first
            await loc.wait_for(state="visible", timeout=5_000)
            return loc
        except PWTimeout:
            continue
    return None


async def human_type(page, locator, text: str) -> None:
    await locator.click()
    await asyncio.sleep(random.uniform(config.CLICK_DELAY_MIN, config.CLICK_DELAY_MAX))
    for char in text:
        await page.keyboard.type(char)
        await asyncio.sleep(
            random.randint(config.TYPING_DELAY_MIN_MS, config.TYPING_DELAY_MAX_MS) / 1000
        )


async def submit_comment(page, textarea_locator) -> bool:
    # React'ın submit butonunu aktifleştirmesini bekle
    try:
        await page.wait_for_function(
            """() => {
                const ta = document.querySelector(
                    "textarea[placeholder*='yorum'], textarea[placeholder*='comment'], form textarea"
                );
                if (!ta || !ta.value) return false;
                const form = ta.closest('form');
                if (!form) return false;
                const btn = form.querySelector('button[type="submit"]');
                return btn && !btn.disabled;
            }""",
            timeout=5_000,
        )
    except PWTimeout:
        pass

    # Yöntem 1: form submit butonu
    try:
        btn = page.locator("form:has(textarea) button[type='submit']").first
        await btn.wait_for(state="visible", timeout=3_000)
        await btn.click(force=True, timeout=3_000)
        log.info("Yorum gönderildi (form submit butonu).")
        return True
    except Exception as exc:
        log.debug(f"Yöntem 1 başarısız: {exc}")

    # Yöntem 2: JS force click
    try:
        clicked = await page.evaluate("""() => {
            const ta = document.querySelector(
                "textarea[placeholder*='yorum'], textarea[placeholder*='comment'], form textarea"
            );
            if (!ta) return false;
            const form = ta.closest('form');
            if (!form) return false;
            const btn = form.querySelector('button[type="submit"]') || form.querySelector('button');
            if (!btn) return false;
            btn.removeAttribute('disabled');
            btn.click();
            return true;
        }""")
        if clicked:
            log.info("Yorum gönderildi (JS force click).")
            return True
    except Exception as exc:
        log.debug(f"Yöntem 2 başarısız: {exc}")

    # Yöntem 3: Escape + Enter
    try:
        await page.keyboard.press("Escape")
        await asyncio.sleep(0.3)
        await textarea_locator.press("Enter")
        log.info("Yorum gönderildi (Escape+Enter).")
        return True
    except Exception as exc:
        log.debug(f"Yöntem 3 başarısız: {exc}")

    # Yöntem 4: Ctrl+Enter
    try:
        await page.keyboard.press("Control+Enter")
        log.info("Yorum gönderildi (Ctrl+Enter).")
        return True
    except Exception as exc:
        log.warning(f"Tüm yöntemler başarısız: {exc}")
        return False


async def comment_on_post(page, url: str, comment: str) -> bool:
    log.info(f"[{url.split('/')[-2]}] Açılıyor…")
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
    except PWTimeout:
        log.warning(f"[{url.split('/')[-2]}] Sayfa zaman aşımı.")
        return False
    except Exception as exc:
        log.warning(f"[{url.split('/')[-2]}] Yükleme hatası: {exc}")
        return False

    await asyncio.sleep(random.uniform(config.PAGE_LOAD_MIN, config.PAGE_LOAD_MAX))

    if "accounts/login" in page.url:
        log.error("Instagram giriş sayfasına yönlendirdi — oturum kapalı!")
        return False

    textarea = await find_comment_box(page)
    if textarea is None:
        log.warning(f"[{url.split('/')[-2]}] Yorum kutusu bulunamadı.")
        return False

    log.info(f"[{url.split('/')[-2]}] Yazılıyor: \"{comment}\"")
    try:
        await human_type(page, textarea, comment)
    except Exception as exc:
        log.warning(f"[{url.split('/')[-2]}] Yazma hatası: {exc}")
        return False

    await asyncio.sleep(random.uniform(config.BEFORE_SUBMIT_MIN, config.BEFORE_SUBMIT_MAX))

    # Dropdown kapat
    await page.keyboard.press("Escape")
    await asyncio.sleep(0.4)

    ok = await submit_comment(page, textarea)
    if not ok:
        return False

    # Onay: textarea boşaldı mı?
    try:
        await page.wait_for_function(
            """() => {
                const ta = document.querySelector(
                    "textarea[placeholder*='yorum'], textarea[placeholder*='comment'], form textarea"
                );
                return !ta || ta.value === '';
            }""",
            timeout=6_000,
        )
        log.info(f"[{url.split('/')[-2]}] Yorum onaylandı ✓")
    except PWTimeout:
        log.warning(f"[{url.split('/')[-2]}] Textarea temizlenmedi.")

    return True


# ─── Paralel Sekme İşleyici ───────────────────────────────────────────────────

async def process_post(semaphore, page, url: str, comment: str) -> bool:
    """Mevcut sekmeyi kullanarak yorumu yapar — sekmeyi kapatmaz."""
    async with semaphore:
        success = False
        for attempt in range(1, config.MAX_RETRIES + 1):
            if attempt > 1:
                log.info(f"[{url.split('/')[-2]}] Yeniden deneme #{attempt}")
                await asyncio.sleep(random.uniform(config.ERROR_WAIT_MIN, config.ERROR_WAIT_MAX))
            try:
                success = await comment_on_post(page, url, comment)
            except Exception as exc:
                log.error(f"[{url.split('/')[-2]}] Hata: {exc}")
            if success:
                break
        return success


# ─── Ana Döngü ────────────────────────────────────────────────────────────────

async def run_bot() -> None:
    posts = load_posts(config.POSTS_FILE)
    tags  = load_tags(config.COMMENTS_FILE)
    perms = build_permutations(tags, config.TAGS_PER_COMMENT)

    stats   = {"success": 0, "error": 0, "rounds": 0}
    perm_idx = 0

    # Aynı anda max kaç sekme açılacak
    semaphore = asyncio.Semaphore(config.MAX_PARALLEL_TABS)

    async with async_playwright() as pw:
        log.info(f"Chrome'a CDP ile bağlanılıyor → {config.CDP_URL}")
        browser = None
        for attempt in range(1, config.CDP_CONNECT_RETRIES + 1):
            try:
                browser = await pw.chromium.connect_over_cdp(
                    config.CDP_URL,
                    timeout=config.CDP_CONNECT_TIMEOUT_MS,
                )
                log.info(f"Bağlandı (deneme {attempt})")
                break
            except Exception as exc:
                log.warning(f"Deneme {attempt}/{config.CDP_CONNECT_RETRIES}: {exc}")
                if attempt < config.CDP_CONNECT_RETRIES:
                    await asyncio.sleep(config.CDP_RETRY_WAIT_S)

        if browser is None:
            log.critical("Chrome'a bağlanılamadı. start_chrome.bat çalıştırdın mı?")
            sys.exit(1)

        context = browser.contexts[0] if browser.contexts else await browser.new_context()

        log.info(f"Bot başlatıldı → {len(posts)} post EŞ ZAMANLI | {len(perms)} permütasyon")
        log.info(f"Paralel sekme limiti: {config.MAX_PARALLEL_TABS}")
        log.info("Durdurmak için Ctrl+C")

        # Her post için bir kez sekme aç — tüm turlarda yeniden kullanılır
        pages = []
        for url in posts:
            p = await context.new_page()
            await p.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
            )
            pages.append(p)
        log.info(f"{len(pages)} sekme açıldı, tüm turlarda yeniden kullanılacak.")
        log.info("─" * 50)

        try:
            while True:
                stats["rounds"] += 1
                log.info(f"━━━ TUR #{stats['rounds']} — {len(posts)} post eş zamanlı başlıyor ━━━")

                try:
                    # Her post için farklı permütasyon ata
                    tasks = []
                    for page, url in zip(pages, posts):
                        comment = perms[perm_idx % len(perms)]
                        perm_idx += 1
                        if perm_idx > 0 and perm_idx % len(perms) == 0:
                            random.shuffle(perms)
                            log.info("♻ Permütasyon listesi yeniden karıştırıldı.")
                        tasks.append(
                            process_post(semaphore, page, url, comment)
                        )

                    results = await asyncio.gather(*tasks, return_exceptions=True)

                    for res in results:
                        if isinstance(res, Exception) or res is False:
                            stats["error"] += 1
                        else:
                            stats["success"] += 1

                    log.info(
                        f"Tur #{stats['rounds']} tamamlandı → "
                        f"Başarılı: {stats['success']} | Hata: {stats['error']}"
                    )

                except Exception as exc:
                    log.error(f"Tur #{stats['rounds']} beklenmedik hata: {exc} — devam ediliyor.")

                log.info("─" * 50)

                # Geri sayım
                for remaining in range(config.COMMENT_INTERVAL_S, 0, -1):
                    print(f"\r  ⏳ Sonraki tur: {remaining} saniye...  ", end="", flush=True)
                    await asyncio.sleep(1)
                print("\r" + " " * 50 + "\r", end="", flush=True)

        except (KeyboardInterrupt, asyncio.CancelledError):
            log.info("\nBot durduruldu (Ctrl+C).")
        finally:
            # CDP modunda disconnect — Chrome açık kalır, sadece bağlantı kesilir
            try:
                await browser.disconnect()
            except Exception:
                pass
            log.info(
                f"Özet → Tur: {stats['rounds']} | "
                f"Başarılı: {stats['success']} | Hata: {stats['error']}"
            )


# ─── Giriş Noktası ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    asyncio.run(run_bot())
