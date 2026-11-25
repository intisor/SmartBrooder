@echo off
title PoultryGuard V1 Launcher
echo ===================================================
echo  PoultryGuard V1 - Cloudflare Remote Access
echo ===================================================
echo Starting Flask Server and Cloudflare Tunnel...
echo Public URL: https://poultry.intitech.dev
echo Local URL:  http://localhost:5000
echo.

start "PoultryGuard Flask" /min cmd /c "python -u app.py"
start "PoultryGuard Tunnel" /min cmd /c ""C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --edge-ip-version auto run --token eyJhIjoiMmZiOThkNjZkZDIwZDQ2N2MyODBhMzM5YjQwODFmMTEiLCJ0IjoiMTc5MTRjYjMtOWI5My00YzkxLWIwNDItNTBkNTI4YjMwMTY5IiwicyI6IkJGZlNxelNGNi83ZDg5YmVkRmJxMzA3cG5pcmhYTXQ3UDZiWm92RjNNemI2Nko3ckVFYTNSWk5scUo5SEkxQlZrditRZGNOQ1JGMlVZZWJDSzYvbmN3PT0ifQ==""

echo Both services launched in the background!
echo Access the live dashboard on your phone at:
echo https://poultry.intitech.dev
echo ===================================================
timeout /t 5
