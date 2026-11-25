@echo off
title Stop PoultryGuard
echo Stopping PoultryGuard services...
taskkill /F /IM cloudflared.exe 2>nul
echo Services stopped.
timeout /t 3
