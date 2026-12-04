"""Simulador del ESP32: prueba lector_serial.py sin sensores ni cable USB.

Se hace pasar por el ESP32 y le manda a lector_serial.py las mismas líneas que
manda la placa ("Temperatura: 4.00 C   |   Puerta: cerrada"), una por segundo.
Hay un caso para cada alerta:

  python simular_esp32.py                  puerta abierta, vacuna a 4 °C
  python simular_esp32.py --temp 9.5       puerta abierta, ya fuera de rango
  python simular_esp32.py --fuera-rango    puerta cerrada, la vacuna pasa de 8 °C y regresa
  python simular_esp32.py --desconexion    el ESP32 deja de mandar datos y vuelve
  python simular_esp32.py --sin-sonda      la sonda no responde

- El aviso de Telegram es REAL si TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_IDS están
  configurados; si no, solo se imprime.
- El guardado en SQL Server se simula: no hace falta ws.py ni la base de datos.
  Con --con-servidor sí se manda a ws.py (tiene que estar corriendo).
"""

import argparse
import runpy
import sys
import time
import types
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
SILENCIO = None  # marca: 2 s sin datos (como el timeout del puerto real)


def linea(temp, abierta, sin_sonda=False):
    t = "sonda no encontrada" if sin_sonda else "%.2f C" % temp
    return "Temperatura: %s   |   Puerta: %s" % (t, "abierta" if abierta else "cerrada")


def escenario(args):
    if args.fuera_rango:  # puerta cerrada, sube de 7 a 9.4 °C y regresa a 7
        subida = [linea(7.0 + 0.3 * i, False) for i in range(9)]
        return subida + [linea(9.4 - 0.4 * i, False) for i in range(7)]
    if args.desconexion:  # 3 lecturas, ~14 s sin datos, 3 lecturas
        normal = [linea(4.5, False)] * 3
        return normal + [SILENCIO] * 7 + normal
    s = args.sin_sonda
    t = args.temp
    return ([linea(t, False, s)] * 4
            + [linea(t + 0.1 * i, True, s) for i in range(8)]
            + [linea(t + 0.8, False, s)] * 3)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--temp", type=float, default=4.0,
                    help="temperatura de la vacuna al abrir (defecto 4.0)")
    ap.add_argument("--fuera-rango", action="store_true")
    ap.add_argument("--desconexion", action="store_true")
    ap.add_argument("--sin-sonda", action="store_true")
    ap.add_argument("--con-servidor", action="store_true",
                    help="manda las lecturas a ws.py de verdad")
    args = ap.parse_args()

    sys.path.insert(0, str(AQUI))
    import config
    if args.desconexion:
        config.SEGUNDOS_SIN_DATOS = 10  # en la simulación, para no esperar 60 s
        print("(simulación: la alerta de sin datos se manda a los 10 s, no a los 60)")

    lineas = ["Sondas encontradas: %d" % (0 if args.sin_sonda else 1)] + escenario(args)

    class ESP32Falso:
        def __init__(self, *a, **k):
            pass

        def readline(self):
            if not lineas:
                raise KeyboardInterrupt  # fin de la simulación
            l = lineas.pop(0)
            if l is SILENCIO:
                time.sleep(2)
                print("  ESP32 > (sin datos)")
                return b""
            time.sleep(1)  # el ESP32 manda una línea por segundo
            print("  ESP32 > %s" % l)
            return (l + "\n").encode()

        def close(self):
            pass

    # módulo "serial" falso, para que lector_serial.py crea que hay un ESP32
    serial = types.ModuleType("serial")
    tools = types.ModuleType("serial.tools")
    list_ports = types.ModuleType("serial.tools.list_ports")
    serial.Serial = ESP32Falso
    serial.SerialException = type("SerialException", (OSError,), {})
    serial.tools, tools.list_ports = tools, list_ports
    list_ports.comports = lambda: [types.SimpleNamespace(
        device="COM-SIMULADO", description="CP2102 USB (simulado)")]
    sys.modules.update({"serial": serial, "serial.tools": tools,
                        "serial.tools.list_ports": list_ports})

    # Telegram pasa de verdad; el guardado en ws.py se simula
    post_real = requests.post

    def post(url, *a, **k):
        if "api.telegram.org" in url or args.con_servidor:
            return post_real(url, *a, **k)
        return types.SimpleNamespace(status_code=201, ok=True)

    requests.post = post

    print("=== Simulación del ESP32 ===\n")
    try:
        runpy.run_path(str(AQUI / "lector_serial.py"), run_name="__main__")
    except KeyboardInterrupt:
        pass
    print("\n=== Fin de la simulación ===")


if __name__ == "__main__":
    main()
