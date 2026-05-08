# Instagram Yorum Botu

Playwright tabanlı Instagram yorum botu. Belirtilen postlara otomatik, insan gibi yorum yazar.

## Gereksinimler

- [Python 3.10+](https://www.python.org/downloads/) — kurulumda **"Add Python to PATH"** seçeneğini işaretle
- Google Chrome (genellikle zaten yüklü)

## Kurulum (tek seferlik)

1. Bu repoyu indir veya klonla
2. `setup.bat` dosyasına çift tıkla — her şeyi otomatik kurar

## Kullanım

### Her kullanımda

**Adım 1:** `start_chrome.bat` dosyasına çift tıkla
- Chrome debug modunda açılır
- İlk kez açıyorsan Instagram'a giriş yap (sonraki açılışlarda oturum kayıtlı gelir)

**Adım 2:** Yeni bir terminalde botu başlat
```
python bot.py
```

**Durdurmak için:** `Ctrl+C`

## Dosyaları Özelleştirme

### `posts.txt` — Yorum yapılacak postlar
Her satıra bir Instagram post URL'si yaz:
```
https://www.instagram.com/p/ABC123/
https://www.instagram.com/p/DEF456/
```

### `comments.json` — Yorum havuzu
Buraya istediğin yorumları ekle. Bot her seferinde rastgele birini seçer:
```json
[
  "Harika bir paylaşım! 🔥",
  "Çok güzel olmuş 👏",
  "Muhteşem! ✨"
]
```

### `config.py` — Hız ve zamanlama ayarları

| Ayar | Açıklama | Varsayılan |
|---|---|---|
| `COMMENT_INTERVAL_S` | Yorumlar arası bekleme (sn) | `10` |
| `TYPING_DELAY_MIN_MS` / `MAX_MS` | Karakter yazma hızı | `60–220 ms` |
| `PAGE_LOAD_MIN` / `MAX` | Sayfa yükleme bekleme | `4–8 sn` |
| `MAX_RETRIES` | Hata durumunda tekrar deneme | `2` |

## Proje Yapısı

```
├── bot.py            ← Ana bot
├── config.py         ← Tüm ayarlar
├── comments.json     ← Yorum havuzu
├── posts.txt         ← Post URL listesi
├── start_chrome.bat  ← Chrome'u debug modunda başlatır
├── setup.bat         ← Kurulum scripti
├── requirements.txt  ← Python bağımlılıkları
└── bot.log           ← Log dosyası (otomatik oluşur)
```
