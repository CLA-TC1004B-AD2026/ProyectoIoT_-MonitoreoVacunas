@echo off
start cmd /k "python ws.py"
timeout /t 2 /nobreak > nul
ssh -o ServerAliveInterval=30 -R 80:127.0.0.1:5000 nokey@localhost.run