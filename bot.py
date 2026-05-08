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

import itertools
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
    """comments.json'daki etiket listesini okur."""
    tags = json.loads(Path(path).read_text(encoding="utf-8"))
    if not tags:
        log.critical("comments.json boş!")
        sys.exit(1)
    log.info(f"{len(tags)} etiket yüklendi.")
    return tags


def build_permutations(tags: list[str], per_comment: int) -> list[str]:
    """
    Etiketlerin tüm permütasyonlarını oluşturur.
    Her permütasyon tek bir yorum dizisi olur: "@a @b @c"
    """
    if per_comment > len(tags):
        per_comment = len(tags)
        log.warning(
            f"TAGS_PER_COMMENT etiket sayısından büyük, {per_comment}'e düşürüldü."
        )

    perms = [
        " ".join(p)
        for p in itertools.permutations(tags, per_comment)
    ]
    random.shuffle(perms)   # ilk çalıştırmada sıra rastgele başlasın
    log.info(
        f"Permütasyon üretildi: {len(tags)} etiket × {per_comment}'li gruplar "
        f"= {len(perms)} farklı yorum"
    )
    return perms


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


def human_type(page, locator, text: str) -> None:
    """
    Metni insan gibi karakter-karakter yazar.
    page.keyboard.type() kullanır — React synthetic event'lerini tetikler.
    """
    locator.click()
    rand_sleep(config.CLICK_DELAY_MIN, config.CLICK_DELAY_MAX)
    for char in text:
        page.keyboard.type(char)
        time.sleep(random.randint(config.TYPING_DELAY_MIN_MS, config.TYPING_DELAY_MAX_MS) / 1000)


def submit_comment(page, textarea_locator) -> bool:
    """
    Yorumu gönderir. Dört yöntem sırayla denenir.
    Yazma sonrası submit butonu enabled olana kadar beklenir.
    """
    # Yazı sonrası React'ın butonu aktifleştirmesini bekle
    try:
        page.wait_for_function(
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
        log.debug("Submit butonu aktif hale geldi.")
    except PWTimeout:
        log.debug("Buton aktifleşme zaman aşımı, yine de deneniyor.")

    # Yöntem 1: form içindeki enabled submit butonunu Playwright ile tıkla
    try:
        form_btn = page.locator("form:has(textarea) button[type='submit']").first
        form_btn.wait_for(state="visible", timeout=3_000)
        form_btn.click(force=True, timeout=3_000)
        log.info("Yorum gönderildi (form submit butonu).")
        return True
    except Exception as exc:
        log.debug(f"Yöntem 1 başarısız: {exc}")

    # Yöntem 2: JS ile form butonunu tıkla (disabled olsa bile)
    try:
        clicked = page.evaluate("""() => {
            const ta = document.querySelector(
                "textarea[placeholder*='yorum'], textarea[placeholder*='comment'], form textarea"
            );
            if (!ta) return false;
            const form = ta.closest('form');
            if (!form) return false;
            const btn = form.querySelector('button[type="submit"]')
                     || form.querySelector('button');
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

    # Yöntem 3: Escape (dropdown kapat) + Enter (gönder)
    try:
        page.keyboard.press("Escape")
        time.sleep(0.3)
        textarea_locator.press("Enter")
        log.info("Yorum gönderildi (Escape+Enter).")
        return True
    except Exception as exc:
        log.debug(f"Yöntem 3 başarısız: {exc}")

    # Yöntem 4: Ctrl+Enter
    try:
        page.keyboard.press("Control+Enter")
        log.info("Yorum gönderildi (Ctrl+Enter).")
        return True
    except Exception as exc:
        log.warning(f"Tüm yöntemler başarısız: {exc}")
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
        human_type(page, textarea, comment)
    except Exception as exc:
        log.warning(f"Yazma hatası: {exc}")
        return False

    rand_sleep(config.BEFORE_SUBMIT_MIN, config.BEFORE_SUBMIT_MAX)

    # @ etiket önerisi dropdown'ını kapat (varsa Escape ile)
    page.keyboard.press("Escape")
    time.sleep(0.4)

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
    tags     = load_comments(config.COMMENTS_FILE)
    perms    = build_permutations(tags, config.TAGS_PER_COMMENT)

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

        log.info(f"Bot başlatıldı. {len(posts)} post | {len(perms)} permütasyon")
        log.info("Durdurmak için Ctrl+C")
        log.info("─" * 50)

        post_idx = 0
        perm_idx = 0   # permütasyonları sırayla tüket

        try:
            while True:
                url     = posts[post_idx % len(posts)]
                comment = perms[perm_idx % len(perms)]
                stats["total"] += 1

                log.info(
                    f"[Tur #{stats['total']}] "
                    f"Permütasyon {perm_idx % len(perms) + 1}/{len(perms)}"
                )

                log.info(f"Post: {url}")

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
                perm_idx += 1

                # Tüm permütasyonlar bitince listeyi yeniden karıştır
                if perm_idx > 0 and perm_idx % len(perms) == 0:
                    random.shuffle(perms)
                    log.info("♻ Tüm permütasyonlar tamamlandı, liste yeniden karıştırıldı.")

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
