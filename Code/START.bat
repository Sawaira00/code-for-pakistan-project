@echo off
title Trendify Server
cd /d "%~dp0backend"
echo.
echo  Trendify starting...
echo  Open in browser: http://127.0.0.1:8080
echo.
echo  To stop the server, press Ctrl+C in this window.
echo.
python app.py
pause
