"""Configuración del proyecto en un solo lugar.

- Los valores del proyecto (límite de temperatura, tiempos de las alertas) se
  cambian aquí.
- Lo que cambia de una computadora a otra (SQL Server, Telegram, puerto del
  ESP32) se configura con variables de entorno en Windows, sin tocar código:
      setx NOMBRE "valor"     y luego cerrar y abrir la terminal.
"""

import os


def _env(nombre, defecto=""):
    return os.environ.get(nombre, defecto).strip()


# ---- Temperatura de las vacunas ----
LIMITE_TEMP_C = 8.0      # arriba de esto la vacuna está fuera de rango
HISTERESIS_C = 0.5       # para avisar "regresó a rango" debe bajar a 7.5 °C
TEMP_AMBIENTE_C = 22.0   # temperatura supuesta del cuarto (cálculo del aviso)
# ponytail: tau supuesta para un frasco chico con glicol; medirla con el
# frasco real (ver la guía, Anexo B) y poner aquí el valor.
TAU_MIN = 45.0

# ---- Alertas ----
ESPERA_ENTRE_AVISOS_S = 60   # la puerta no repite el aviso antes de esto
SEGUNDOS_SIN_DATOS = 60      # si el ESP32 no manda nada en este tiempo, avisa

# ---- Telegram (setx TELEGRAM_BOT_TOKEN ... / setx TELEGRAM_CHAT_IDS ...) ----
TELEGRAM_BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_IDS = [c.strip() for c in _env("TELEGRAM_CHAT_IDS").split(",")
                     if c.strip()]

# ---- SQL Server ----
SQL_SERVER = _env("SQL_SERVER", "localhost")   # Express: localhost\SQLEXPRESS
SQL_DATABASE = _env("SQL_DATABASE", "MonitoreoIoT")
SQL_USER = _env("SQL_USER") or None            # solo si no se usa la sesión de Windows
SQL_PASSWORD = _env("SQL_PASSWORD") or None

# ---- ESP32 ----
PUERTO_COM = _env("PUERTO_COM")   # vacío = detección automática; ej. COM5
