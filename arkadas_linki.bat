@echo off
title Ponte - arkadas linki
where cloudflared >nul 2>nul
if errorlevel 1 (
  echo cloudflared programi kuruluyor, 1-2 dakika surebilir...
  winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
  echo.
  echo Kurulum bitti. Bu pencereyi kapatin ve dosyaya TEKRAR cift tiklayin.
  pause
  exit /b
)
echo.
echo ============================================================
echo  Once Ponte acik olmali (streamlit run app.py).
echo  Asagida  https://....trycloudflare.com  ile biten adresi
echo  bulun ve arkadaslariniza gonderin.
echo  Bu pencere ACIK kaldikca link calisir. Kapatinca link kapanir.
echo ============================================================
echo.
cloudflared tunnel --url http://localhost:8501
pause
