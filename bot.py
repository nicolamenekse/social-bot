"""
Instagram Yorum Botu — Playwright (CDP modu)
  • Halihazırda açık Chrome'a CDP ile bağlanır
  • posts.txt içindeki postları sırayla döner — Ctrl+C ile durdurulana kadar
  • Her yorum arasında 10 saniye bekler
  • Yorum havuzundan rastgele seçim yapar, insan gibi yazar
  • Hata olursa o turu atlar, durdurmaz

Kullanım:
  1. start_chrome.bat dosyasını çalıştır
  2. Instagram'da oturumunun açık olduğunu doğrula
  3. python bot.py
  4. Durdurmak için: Ctrl+C
"""

import json
import logging
import random
import sys
import time
from pathlib import Path

import colorlog
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

import config


# ─── Log Sistemi ─────────────────────────────────────────────────────────────

def setup_logger() -> logging.Logger:
    logger = logging.getLogger("instagram-bot")
    logger.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_fmt = colorlog.ColoredFormatter(
        "%(log_color)s%(asctime)s [%(levelname)s]%(reset)s %(message)s",
        datefmt="%H:%M:%S",
        log_colors={
            "DEBUG":    "cyan",
            "INFO":     "green",
            "WARNING":  "yellow",
            "ERROR":    "red",
            "CRITICAL": "bold_red",
        },
    )
    console_handler.setFormatter(console_fmt)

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

def rand_sleep(min_s: float, max_s: float) -> None:
    delay = round(random.uniform(min_s, max_s), 2)
    log.debug(f"Bekleniyor: {delay}s")
    time.sleep(delay)


def countdown(seconds: int, label: str = "Sonraki yorum") -> None:
    """Terminalde geri sayım gösterir."""
    for remaining in range(seconds, 0, -1):
        print(f"\r  ⏳ {label}: {remaining} saniye...  ", end="", flush=True)
        time.sleep(1)
    print("\r" + " " * 50 + "\r", end="", flush=True)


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


def load_comments(path: str) -> list[str]:
    comments = json.loads(Path(path).read_text(encoding="utf-8"))
    if not comments:
        log.critical("comments.json boş!")
        sys.exit(1)
    log.info(f"{len(comments)} yorum yüklendi.")
    return comments


# ─── Instagram Yorum Gönderme ─────────────────────────────────────────────────

COMMENT_BOX_SELECTORS = [
    "textarea[placeholder*='yorum']",
    "textarea[placeholder*='Yorum']",
    "textarea[placeholder*='comment']",
    "textarea[placeholder*='Comment']",
    "textarea[aria-label*='yorum']",
    "textarea[aria-label*='comment']",
    "form textarea",
]


def find_comment_box(page) -> object | None:
    """Yorum textarea'sını bulur ve locator döndürür."""
    for sel in COMMENT_BOX_SELECTORS:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=5_000)
            return loc
        except PWTimeout:
            continue
    return None


def human_type(locator, text: str) -> None:
    """Metni insan gibi karakter-karakter yazar."""
    locator.click()
    rand_sleep(config.CLICK_DELAY_MIN, config.CLICK_DELAY_MAX)
    for char in text:
        locator.type(char, delay=random.randint(
            config.TYPING_DELAY_MIN_MS,
            config.TYPING_DELAY_MAX_MS,
        ))


def submit_comment(page, textarea_locator) -> bool:
    """
    Yorumu gönderir. Üç yöntem sırayla denenir:
      1. form içindeki submit butonu (JavaScript click — en güvenilir)
      2. Enter tuşu
      3. Sayfadaki herhangi bir aktif submit butonu
    """
    # Yöntem 1: formdaki submit butonu — JS ile tıkla
    try:
        clicked = page.evaluate("""() => {
            const textarea = document.querySelector(
                "textarea[placeholder*='yorum'], textarea[placeholder*='comment'], form textarea"
            );
            if (!textarea) return false;
            const form = textarea.closest('form');
            if (!form) return false;
            const btn = form.querySelector('button[type="submit"], button:not([disabled])');
            if (btn) { btn.click(); return true; }
            return false;
        }""")
        if clicked:
            log.info("Yorum gönderildi (JS form butonu).")
            return True
    except Exception as exc:
        log.debug(f"JS submit başarısız: {exc}")

    # Yöntem 2: Enter tuşu
    try:
        textarea_locator.press("Enter")
        log.info("Yorum gönderildi (Enter).")
        return True
    except Exception as exc:
        log.debug(f"Enter başarısız: {exc}")

    # Yöntem 3: Sayfadaki herhangi bir submit butonu
    try:
        btn = page.locator("button[type='submit']").last
        btn.click(timeout=3_000)
        log.info("Yorum gönderildi (genel submit butonu).")
        return True
    except Exception as exc:
        log.warning(f"Tüm submit yöntemleri başarısız: {exc}")
        return False


def comment_on_post(page, url: str, comment: str) -> bool:
    """
    Verilen URL'ye gider, yorumu yazar ve gönderir.
    Başarılı → True, hata → False
    """
    log.info(f"Post açılıyor: {url}")
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
    except PWTimeout:
        log.warning(f"Sayfa yüklenemedi (timeout): {url}")
        return False
    except Exception as exc:
        log.warning(f"Sayfa yükleme hatası: {exc}")
        return False

    rand_sleep(config.PAGE_LOAD_MIN, config.PAGE_LOAD_MAX)

    if "accounts/login" in page.url:
        log.error("Instagram giriş sayfasına yönlendirdi — oturum kapalı!")
        return False

    textarea = find_comment_box(page)
    if textarea is None:
        log.warning("Yorum kutusu bulunamadı.")
        return False

    log.info(f'Yorum yazılıyor: "{comment}"')
    try:
        human_type(textarea, comment)
    except Exception as exc:
        log.warning(f"Yazma hatası: {exc}")
        return False

    rand_sleep(config.BEFORE_SUBMIT_MIN, config.BEFORE_SUBMIT_MAX)

    # Gönder
    ok = submit_comment(page, textarea)
    if not ok:
        return False

    # Yorumun gerçekten gönderildiğini doğrula: textarea boşalmalı
    try:
        page.wait_for_function(
            """() => {
                const ta = document.querySelector(
                    "textarea[placeholder*='yorum'], textarea[placeholder*='comment'], form textarea"
                );
                return !ta || ta.value === '';
            }""",
            timeout=6_000,
        )
        log.info("Yorum onaylandı (textarea temizlendi).")
    except PWTimeout:
        log.warning("Textarea temizlenmedi — yorum gönderilmemiş olabilir.")

    return True


# ─── Sonsuz Döngü ────────────────────────────────────────────────────────────

def run_bot() -> None:
    posts    = load_posts(config.POSTS_FILE)
    comments = load_comments(config.COMMENTS_FILE)

    stats = {"success": 0, "error": 0, "total": 0}

    with sync_playwright() as pw:
        log.info(f"Chrome'a CDP ile bağlanılıyor → {config.CDP_URL}")
        log.info("(Chrome açık değilse önce start_chrome.bat dosyasını çalıştır)")

        browser = None
        for attempt in range(1, config.CDP_CONNECT_RETRIES + 1):
            try:
                browser = pw.chromium.connect_over_cdp(
                    config.CDP_URL,
                    timeout=config.CDP_CONNECT_TIMEOUT_MS,
                )
                log.info(f"Chrome'a başarıyla bağlanıldı (deneme {attempt})")
                break
            except Exception as exc:
                log.warning(f"Bağlantı denemesi {attempt}/{config.CDP_CONNECT_RETRIES} başarısız: {exc}")
                if attempt < config.CDP_CONNECT_RETRIES:
                    log.info(f"{config.CDP_RETRY_WAIT_S} saniye bekleniyor…")
                    time.sleep(config.CDP_RETRY_WAIT_S)

        if browser is None:
            log.critical(
                "Chrome'a bağlanılamadı.\n"
                "  1. start_chrome.bat çalıştırdın mı?\n"
                "  2. http://localhost:9222/json → JSON görmeli\n"
                "  3. Başka Chrome penceresi açık değil mi?"
            )
            sys.exit(1)

        context = browser.contexts[0] if browser.contexts else browser.new_context()
        pages   = context.pages
        page    = pages[0] if pages else context.new_page()

        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
        )

        log.info(f"Bot başlatıldı. {len(posts)} post, {len(comments)} yorum havuzu.")
        log.info("Durdurmak için Ctrl+C")
        log.info("─" * 50)

        post_cycle = list(posts)  # sıradaki post indeksini takip et
        post_idx   = 0

        try:
            while True:
                url     = post_cycle[post_idx % len(post_cycle)]
                comment = random.choice(comments)
                stats["total"] += 1

                log.info(f"[Tur #{stats['total']}] Post: {url}")

                success = False
                for attempt in range(1, config.MAX_RETRIES + 1):
                    if attempt > 1:
                        log.info(f"Yeniden deneme #{attempt}…")
                        rand_sleep(config.ERROR_WAIT_MIN, config.ERROR_WAIT_MAX)
                    try:
                        success = comment_on_post(page, url, comment)
                    except Exception as exc:
                        log.error(f"Beklenmedik hata: {exc}")
                        success = False
                    if success:
                        break

                if success:
                    stats["success"] += 1
                    log.info(f"✓ Başarılı | Toplam: {stats['success']} başarılı / {stats['total']} deneme")
                else:
                    stats["error"] += 1
                    log.warning(f"✗ Atlandı | Hata: {stats['error']} / {stats['total']}")

                post_idx += 1
                log.info("─" * 50)
                countdown(config.COMMENT_INTERVAL_S, "Sonraki yorum")

        except KeyboardInterrupt:
            log.info("\nBot manuel olarak durduruldu (Ctrl+C).")

        finally:
            browser.close()
            log.info(
                f"Özet → Başarılı: {stats['success']} | "
                f"Hata: {stats['error']} | "
                f"Toplam: {stats['total']}"
            )


# ─── Giriş Noktası ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    run_bot()
