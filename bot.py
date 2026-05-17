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


def post_shortcode(url: str) -> str:
    """Instagram post URL'sinden kısa kodu çıkarır (örn. DYCMx3zsNP1)."""
    parts = url.rstrip("/").split("/")
    return parts[-1] if parts[-1] else parts[-2]


def is_on_post(page, url: str) -> bool:
    """Sekme zaten bu post sayfasında mı?"""
    code = post_shortcode(url)
    return code in page.url and "/p/" in page.url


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


async def human_type(locator, text: str) -> None:
    """
    Sekme odaklı yazar — page.keyboard kullanmaz (paralel çalışma için şart).
    """
    await locator.click()
    await asyncio.sleep(random.uniform(config.CLICK_DELAY_MIN, config.CLICK_DELAY_MAX))
    for char in text:
        await locator.press(char, delay=random.randint(
            config.TYPING_DELAY_MIN_MS,
            config.TYPING_DELAY_MAX_MS,
        ))


async def is_textarea_empty(textarea) -> bool:
    """Aynı textarea kutusunun boş olup olmadığını kontrol eder."""
    try:
        value = await textarea.input_value()
        return value.strip() == ""
    except Exception:
        return await textarea.evaluate(
            "el => !el.value || el.value.trim() === ''"
        )


async def wait_textarea_empty(textarea, timeout_ms: int) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000
    while time.monotonic() < deadline:
        if await is_textarea_empty(textarea):
            return True
        await asyncio.sleep(0.25)
    return False


async def wait_submit_button_enabled(page, textarea, timeout_ms: int = 5_000) -> bool:
    """React'ın Paylaş butonunu aktifleştirmesini bekler."""
    try:
        handle = await textarea.element_handle()
        if not handle:
            return False
        await page.wait_for_function(
            """(ta) => {
                if (!ta || !ta.value || !ta.value.trim()) return false;
                const form = ta.closest('form');
                if (!form) return false;
                const btn = form.querySelector('button[type="submit"]');
                return btn && !btn.disabled;
            }""",
            arg=handle,
            timeout=timeout_ms,
        )
        return True
    except PWTimeout:
        return False
    except Exception:
        return False


async def confirm_mentions(textarea, comment: str) -> None:
    """
    @ etiketli yorumlarda Instagram öneri kutusunu kapatır.
    Son etiket için Enter, ardından gönderim ayrı adımda yapılır.
    """
    if "@" not in comment:
        return
    await textarea.press("Escape")
    await asyncio.sleep(0.3)
    # Son etiket önerisini onayla
    await textarea.press("Enter")
    await asyncio.sleep(0.5)


async def try_click_submit(page, textarea) -> bool:
    """Form içindeki aktif Paylaş/Post butonuna tıklar."""
    selectors = [
        "form:has(textarea) button[type='submit']:not([disabled])",
        "form:has(textarea) button[type='submit']",
        "button:has-text('Paylaş')",
        "button:has-text('Post')",
        "motion.button:has-text('Paylaş')",
    ]
    for sel in selectors:
        try:
            btn = page.locator(sel).first
            await btn.wait_for(state="visible", timeout=2_000)
            await btn.click(timeout=3_000)
            return True
        except Exception:
            continue

    # JS ile aynı formdaki butonu bul (doğru textarea'ya bağlı)
    try:
        handle = await textarea.element_handle()
        if not handle:
            return False
        return await page.evaluate(
            """(ta) => {
                const form = ta.closest('form');
                if (!form) return false;
                const btn = form.querySelector('button[type="submit"]')
                         || [...form.querySelectorAll('button')].find(
                              b => /paylaş|post/i.test(b.textContent || '')
                         );
                if (!btn) return false;
                btn.removeAttribute('disabled');
                btn.click();
                return true;
            }""",
            handle,
        )
    except Exception:
        return False


async def submit_comment(page, textarea, comment: str) -> bool:
    """
    Yorumu gönderir ve textarea boşalana kadar doğrular.
    Başarısızsa farklı yöntemlerle tekrar dener.
    """
    await confirm_mentions(textarea, comment)
    await wait_submit_button_enabled(page, textarea)

    methods = [
        ("Paylaş butonu", lambda: try_click_submit(page, textarea)),
        ("Enter", lambda: textarea.press("Enter")),
        ("Ctrl+Enter", lambda: textarea.press("Control+Enter")),
    ]

    for attempt in range(1, config.SUBMIT_RETRY_COUNT + 1):
        for name, action in methods:
            try:
                await action()
            except Exception as exc:
                log.debug(f"Gönderim ({name}) hatası: {exc}")
                continue

            if await wait_textarea_empty(textarea, config.SUBMIT_VERIFY_TIMEOUT_MS):
                log.info(f"Yorum gönderildi ve onaylandı ({name}, deneme {attempt}).")
                return True

            log.debug(f"Gönderim ({name}) sonrası textarea hâlâ dolu, sonraki yöntem…")
            await asyncio.sleep(0.4)

        # @ etiket varsa ek Enter ile gönder (Instagram bazen 2. Enter ister)
        if "@" in comment:
            try:
                await textarea.press("Enter")
                if await wait_textarea_empty(textarea, 5_000):
                    log.info(f"Yorum gönderildi (ek Enter, deneme {attempt}).")
                    return True
            except Exception:
                pass

        if attempt < config.SUBMIT_RETRY_COUNT:
            log.debug(f"Gönderim tekrar deneniyor ({attempt + 1}/{config.SUBMIT_RETRY_COUNT})…")
            await confirm_mentions(textarea, comment)

    return False


async def comment_on_post(page, url: str, comment: str, *, reload: bool = False) -> bool:
    tag = post_shortcode(url)

    if reload or not is_on_post(page, url):
        log.info(f"[{tag}] Açılıyor…")
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        except PWTimeout:
            log.warning(f"[{tag}] Sayfa zaman aşımı.")
            return False
        except Exception as exc:
            if "ERR_HTTP_RESPONSE_CODE_FAILURE" in str(exc):
                log.debug(f"[{tag}] HTTP hata kodu, içerik kontrol ediliyor…")
            else:
                log.warning(f"[{tag}] Yükleme hatası: {exc}")
                return False
        await asyncio.sleep(random.uniform(config.PAGE_LOAD_MIN, config.PAGE_LOAD_MAX))
    else:
        log.info(f"[{tag}] Sayfa zaten açık — yenileme yok.")
        await asyncio.sleep(random.uniform(config.RELOAD_SKIP_WAIT_MIN, config.RELOAD_SKIP_WAIT_MAX))

    if "accounts/login" in page.url:
        log.error(f"[{tag}] Instagram giriş sayfasına yönlendirdi — oturum kapalı!")
        return False

    textarea = await find_comment_box(page)
    if textarea is None:
        log.warning(f"[{tag}] Yorum kutusu bulunamadı.")
        return False

    log.info(f"[{tag}] Yazılıyor: \"{comment}\"")
    try:
        await human_type(textarea, comment)
    except Exception as exc:
        log.warning(f"[{tag}] Yazma hatası: {exc}")
        return False

    await asyncio.sleep(random.uniform(config.BEFORE_SUBMIT_MIN, config.BEFORE_SUBMIT_MAX))

    ok = await submit_comment(page, textarea, comment)
    if not ok:
        log.warning(f"[{tag}] Yorum gönderilemedi — textarea temizlenmedi.")
        return False

    log.info(f"[{tag}] Yorum onaylandı ✓")
    return True


# ─── Paralel Sekme İşleyici ───────────────────────────────────────────────────

async def process_post(page, url: str, comment: str) -> bool:
    """Kendi sekmesinde yorum yapar — diğer sekmelerle paralel çalışır."""
    tag = url.split("/")[-2]
    success = False
    for attempt in range(1, config.MAX_RETRIES + 1):
        if attempt > 1:
            log.info(f"[{tag}] Yeniden deneme #{attempt}")
            await asyncio.sleep(random.uniform(config.ERROR_WAIT_MIN, config.ERROR_WAIT_MAX))
        try:
            # İlk denemede sayfa açıksa yenileme yok; hata olursa yeniden yükle
            success = await comment_on_post(
                page, url, comment, reload=(attempt > 1)
            )
        except Exception as exc:
            log.error(f"[{tag}] Hata: {exc}")
        if success:
            break
    return success


# ─── Ana Döngü ────────────────────────────────────────────────────────────────

async def run_bot() -> None:
    posts = load_posts(config.POSTS_FILE)
    tags  = load_tags(config.COMMENTS_FILE)
    perms = build_permutations(tags, config.TAGS_PER_COMMENT)

    stats    = {"success": 0, "error": 0, "rounds": 0}
    perm_idx = 0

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

        log.info(f"Bot başlatıldı → {len(posts)} post GERÇEK EŞ ZAMANLI | {len(perms)} permütasyon")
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
                    round_comments = []
                    for _ in posts:
                        round_comments.append(perms[perm_idx % len(perms)])
                        perm_idx += 1
                    if perm_idx > 0 and perm_idx % len(perms) == 0:
                        random.shuffle(perms)
                        log.info("♻ Permütasyon listesi yeniden karıştırıldı.")

                    # Tüm postlar aynı anda başlar (asyncio.gather)
                    tasks = [
                        asyncio.create_task(
                            process_post(page, url, comment),
                            name=f"post-{url.split('/')[-2]}",
                        )
                        for page, url, comment in zip(pages, posts, round_comments)
                    ]
                    log.info(f"→ {len(tasks)} sekme aynı anda çalışıyor…")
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
