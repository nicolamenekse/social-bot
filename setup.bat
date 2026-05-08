@echo off
chcp 65001 >nul
echo ================================================
echo   Instagram Yorum Botu - Kurulum
echo ================================================
echo.

:: Python kontrol
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [HATA] Python bulunamadi!
    echo.
    echo Lutfen once Python yukleyin:
    echo   https://www.python.org/downloads/
    echo.
    echo ONEMLI: Kurulum sirasinda
    echo   "Add Python to PATH" secenegini isaretleyin!
    echo.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo [OK] %PYVER% bulundu.

:: pip güncelle
echo.
echo [1/3] pip guncelleniyor...
python -m pip install --upgrade pip --quiet

:: Bağımlılıklar
echo [2/3] Bagimliliklar yukleniyor...
python -m pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo [HATA] Bagimliliklar yuklenemedi!
    pause
    exit /b 1
)
echo [OK] Bagimliliklar yuklendi.

:: Playwright tarayıcı
echo [3/3] Playwright Chromium yukleniyor...
python -m playwright install chromium
if %errorlevel% neq 0 (
    echo [HATA] Playwright yuklenemedi!
    pause
    exit /b 1
)
echo [OK] Playwright yuklendi.

echo.
echo ================================================
echo   KURULUM TAMAMLANDI!
echo.
echo   Siradaki adimlar:
echo   1. posts.txt dosyasina Instagram post URL ekle
echo   2. comments.json dosyasini duzenle (istege bagli)
echo   3. start_chrome.bat calistir ve Instagram'a giris yap
echo   4. python bot.py komutuyla botu baslat
echo ================================================
echo.
pause
