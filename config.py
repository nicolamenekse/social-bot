import os

# ─── CDP Bağlantı Ayarları ───────────────────────────────────────────────────
# Chrome'u start_chrome.bat ile açtıktan sonra bot bu adrese bağlanır.
CDP_URL                 = os.environ.get("CDP_URL", "http://localhost:9222")
CDP_CONNECT_TIMEOUT_MS  = 10_000   # Her deneme için bağlantı zaman aşımı (ms)
CDP_CONNECT_RETRIES     = 5        # Kaç kez deneyecek
CDP_RETRY_WAIT_S        = 4        # Denemeler arası bekleme (saniye)

# ─── Dosya Yolları ────────────────────────────────────────────────────────────
POSTS_FILE    = "posts.txt"       # Her satırda bir Instagram post URL'si
COMMENTS_FILE = "comments.json"  # Yorum havuzu
LOG_FILE      = "bot.log"        # Log dosyası

# ─── Zamanlama Ayarları (saniye) ──────────────────────────────────────────────
# Sayfa yüklenmesi bekle
PAGE_LOAD_MIN = 4
PAGE_LOAD_MAX = 8

# Yorum kutusuna tıklama sonrası bekle
CLICK_DELAY_MIN = 1.0
CLICK_DELAY_MAX = 3.0

# Karakter yazma arası gecikme (milisaniye) — insan gibi yazı simülasyonu
TYPING_DELAY_MIN_MS = 60
TYPING_DELAY_MAX_MS = 220

# Yazma sonrası Enter'a basmadan önce bekle
BEFORE_SUBMIT_MIN = 1.5
BEFORE_SUBMIT_MAX = 3.5

# Yorum gönderdikten sonra sonraki posta geçmeden önce bekle
AFTER_COMMENT_MIN = 8
AFTER_COMMENT_MAX = 20

# Hata durumunda bekleme (yeniden deneme öncesi)
ERROR_WAIT_MIN = 5
ERROR_WAIT_MAX = 15

# ─── Bot Davranışı ────────────────────────────────────────────────────────────
MAX_RETRIES          = 2   # Bir post için max deneme sayısı
COMMENT_INTERVAL_S   = 10  # Turlar arası bekleme süresi (saniye)
MAX_PARALLEL_TABS    = 5   # Aynı anda açılacak max sekme sayısı

# ─── Etiket Permütasyon Ayarları ─────────────────────────────────────────────
# comments.json içindeki etiketlerden kaçlı gruplar oluşturulsun?
# Örnek: 10 etiket, TAGS_PER_COMMENT=3 → 720 farklı permütasyon
TAGS_PER_COMMENT     = 3
