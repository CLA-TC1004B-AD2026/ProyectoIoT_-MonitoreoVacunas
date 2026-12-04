@echo off
echo Instalando librerias de Python...
python -m pip install -r requirements.txt
echo.
echo Probando el calculo del aviso:
python alerta_puerta.py
pause
