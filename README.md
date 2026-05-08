# Instagram Yorum Botu (Playwright)

## Kurulum

### 1. Bağımlılıkları yükle
```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Chrome profil yolunu ayarla
`config.py` dosyasını aç ve `CHROME_USER_DATA_DIR` değerini kendi kullanıcı adına göre düzenle:

```python
CHROME_USER_DATA_DIR = r"C:\Users\<SENİN_KULLANICI_ADIN>\AppData\Local\Google\Chrome\User Data"
CHROME_PROFILE_DIR   = "Default"   # veya "Profile 1", "Profile 2" vb.
```

> **Profil adını bulmak için:** Chrome'u aç → `chrome://version/` → "Profil Yolu" satırına bak.

### 3. Post URL'lerini ekle
`posts.txt` dosyasını aç, her satıra bir Instagram post URL'si yaz:
```
https://www.instagram.com/p/ABC123/
https://www.instagram.com/p/DEF456/
```

### 4. Yorumları özelleştir
`comments.json` dosyasındaki yorum listesini dilediğin gibi düzenle.

---

## Çalıştırma

> **Önemli:** Botu çalıştırmadan önce Chrome'u **tamamen kapat**.  
> Playwright mevcut profili açacağından aynı profil iki kez açık olamaz.

```bash
python bot.py
```

Loglar hem terminale (renkli) hem `bot.log` dosyasına yazılır.

---

## Dosya Yapısı

```
social-bot/
├── bot.py           ← Ana bot
├── config.py        ← Tüm ayarlar
├── comments.json    ← Yorum havuzu
├── posts.txt        ← Post URL listesi
├── bot.log          ← Log dosyası (otomatik oluşur)
└── requirements.txt
```

---

## Özelleştirme (config.py)

| Ayar | Açıklama | Varsayılan |
|---|---|---|
| `TYPING_DELAY_MIN_MS / MAX_MS` | Karakter yazma hızı (ms) | 60–220 ms |
| `AFTER_COMMENT_MIN / MAX` | Yorum sonrası bekleme (sn) | 8–20 sn |
| `PAGE_LOAD_MIN / MAX` | Sayfa yükleme bekleme (sn) | 4–8 sn |
| `MAX_RETRIES` | Hata durumunda tekrar deneme | 2 |
| `HEADLESS` | `True` → tarayıcı görünmez | `False` |
