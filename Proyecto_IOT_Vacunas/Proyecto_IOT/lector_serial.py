import re
import time
import serial
import serial.tools.list_ports
import requests

import alerta_puerta as alertas
import config

BAUDIOS = 115200
URL_API = "http://127.0.0.1:5000/lecturas"
INTERVALO_SEGUNDOS = 5  # Guarda en SQL Server cada 5 segundos

def detectar_esp32():
    # Normalmente es automática. Si agarra otro puerto: setx PUERTO_COM COM5
    if config.PUERTO_COM:
        return config.PUERTO_COM
    # se ignora el Bluetooth: en Windows también aparece como puerto "Serial"
    puertos = [p for p in serial.tools.list_ports.comports()
               if "BLUETOOTH" not in p.description.upper()]
    # primero los chips USB del ESP32, después cualquier puerto USB/serial
    for claves in (["CP210", "CH340", "CH910"], ["USB", "SERIAL"]):
        for puerto in puertos:
            if any(chip in puerto.description.upper() for chip in claves):
                return puerto.device
    return None

PUERTO_COM = detectar_esp32()
if not PUERTO_COM:
    raise RuntimeError("No se detectó ningún ESP32 conectado por USB.")

ser = serial.Serial(PUERTO_COM, BAUDIOS, timeout=2)
time.sleep(2)
print(f"ESP32 detectado en {PUERTO_COM}. Guardando cada {INTERVALO_SEGUNDOS} segundos...")

ultimo_envio = 0
ultima_lectura = time.time()   # para la alerta de "sin datos"
puerta_anterior = None         # None = todavía no se sabe

while True:
    try:
        alertas.revisar_datos(time.time() - ultima_lectura)

        linea = ser.readline().decode("utf-8", errors="ignore").strip()
        if not linea:
            continue

        match_temp = re.search(r"Temperatura:\s*([-+]?\d*\.?\d+)", linea)
        match_puerta = re.search(r"Puerta:\s*(abierta|cerrada)", linea, re.IGNORECASE)

        # Alertas de Telegram: se revisan en CADA línea (no cada 5 s) para
        # avisar en menos de 1 segundo
        temp_alerta = float(match_temp.group(1)) if match_temp else None
        if temp_alerta is not None:
            ultima_lectura = time.time()
            alertas.datos_recibidos()
        if match_puerta:
            abierta = match_puerta.group(1).lower() == "abierta"
            if abierta and puerta_anterior is not True:
                alertas.avisar_apertura(temp_alerta)
            alertas.revisar_temperatura(temp_alerta, abierta)
            puerta_anterior = abierta

        # Vacía el puerto mientras no se cumplan los 5 segundos para evitar datos atrasados
        if time.time() - ultimo_envio < INTERVALO_SEGUNDOS:
            continue

        if "sonda no encontrada" in linea or "Temperatura:" not in linea:
            print(f"Omitido: {linea}")
            continue

        if match_temp and match_puerta:
            temperatura = float(match_temp.group(1))
            puerta_abierta = 1 if match_puerta.group(1).lower() == "abierta" else 0

            payload = {
                "dispositivo_id": "ESP32_CONTENEDOR_01",
                "temperatura": temperatura,
                "puerta_abierta": puerta_abierta
            }

            resp = requests.post(URL_API, json=payload, timeout=3)
            ultimo_envio = time.time()
            print(f"Guardado -> Temp: {temperatura}°C | Puerta: {puerta_abierta} (HTTP {resp.status_code})")

    except serial.SerialException as e:
        # se desconectó el USB: se intenta reabrir el puerto cada 2 segundos
        print(f"ESP32 desconectado ({e}). Reintentando...")
        time.sleep(2)
        try:
            ser.close()
            puerto = detectar_esp32()
            if puerto:
                ser = serial.Serial(puerto, BAUDIOS, timeout=2)
                print(f"ESP32 reconectado en {puerto}")
        except Exception:
            pass

    except Exception as e:
        print(f"Error: {e}")
        time.sleep(1)