@echo off
echo [1/4] Tum Chrome surecleri kapatiliyor...
taskkill /F /IM chrome.exe >nul 2>&1
timeout /t 3 >nul

echo [2/4] Chrome baslatiliyor (ayri debug profili, port 9222)...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" ^
  --remote-debugging-port=9222 ^
  --user-data-dir="C:\ChromeDebug" ^
  --no-first-run ^
  --no-default-browser-check ^
  https://www.instagram.com

echo [3/4] Chrome'un tam acilmasi bekleniyor (10 saniye)...
timeout /t 10 >nul

echo [4/4] Debug portu kontrol ediliyor...
curl -s http://localhost:9222/json >nul 2>&1
if %errorlevel% == 0 (
    echo.
    echo ================================================
    echo  BASARILI: Chrome debug modunda calisiyor!
    echo.
    echo  ILK CALISTIRMA: Instagram'a giris yap.
    echo  Sonraki calistirmalarda oturum kayitli gelir.
    echo.
    echo  Hazir oldugunda yeni terminalde calistir:
    echo    python bot.py
    echo ================================================
) else (
    echo.
    echo [HATA] Port hala kapali.
    echo Tarayicide su adresi ac:
    echo   http://localhost:9222/json
    echo JSON gorunuyorsa hazir demektir.
)
echo.
pause
