"""Alertas por Telegram del refri de vacunas.

Tres alertas independientes (una no depende de la otra):

1. Puerta abierta: calcula en cuánto tiempo la vacuna (sonda en el frasco con
   glicol) pasaría del límite si la puerta se queda abierta, suponiendo el
   cuarto a TEMP_AMBIENTE_C. Ley de enfriamiento de Newton:
       T(t) = T_amb - (T_amb - T0) * e^(-t / tau)
       t    = tau * ln((T_amb - T0) / (T_amb - T_limite))
2. Temperatura fuera de rango: la vacuna pasa del límite, con la puerta
   abierta o cerrada (por ejemplo, si el refri falla). Avisa también cuando
   regresa a rango.
3. Sin datos: el ESP32 deja de mandar lecturas (cable, placa o sonda). Avisa
   también cuando vuelven a llegar.

Los valores (límite, tau, tiempos, token, chats) están en config.py.
Sin token de Telegram, los mensajes solo se imprimen.
Prueba rápida:  python alerta_puerta.py
"""

import math
import sys
import time
from datetime import datetime, timedelta

import requests

import config

# En consolas de Windows sin UTF-8, un emoji en print() truena; así solo se
# ve como "?" y el mensaje a Telegram se manda igual
sys.stdout.reconfigure(errors="replace")

_ultimo_aviso_puerta = 0.0
_fuera_de_rango = False
_sin_datos = False


# ---------------- cálculo ----------------

def minutos_para_limite(t0, t_amb=None, limite=None, tau=None):
    """Minutos hasta pasar el límite. 0 si ya lo pasó; None si nunca llega."""
    t_amb = config.TEMP_AMBIENTE_C if t_amb is None else t_amb
    limite = config.LIMITE_TEMP_C if limite is None else limite
    tau = config.TAU_MIN if tau is None else tau
    if t0 >= limite:
        return 0.0
    if t_amb <= limite:
        return None
    return tau * math.log((t_amb - t0) / (t_amb - limite))


def calcular_tau(t_inicial, t_final, minutos, t_amb=None):
    """Tau a partir de una medición: frasco a t_inicial, al aire del cuarto,
    después de 'minutos' marca t_final."""
    t_amb = config.TEMP_AMBIENTE_C if t_amb is None else t_amb
    return -minutos / math.log((t_amb - t_final) / (t_amb - t_inicial))


def _formato(minutos):
    if minutos < 1:
        return "menos de 1 minuto"
    h, m = divmod(int(round(minutos)), 60)
    return "%d h %02d min" % (h, m) if h else "%d min" % m


# ---------------- mensajes ----------------

def mensaje_apertura(temperatura, ahora=None):
    ahora = ahora or datetime.now()
    lim = config.LIMITE_TEMP_C
    if temperatura is None:
        return ("🚪 Se abrió la puerta del refri. No hay lectura de la sonda, "
                "no se puede calcular el tiempo. Revisar la sonda.")
    minutos = minutos_para_limite(temperatura)
    base = "🚪 Se abrió la puerta del refri. Vacuna a %.1f °C." % temperatura
    if minutos == 0:
        return base + " ⚠️ Ya está fuera de rango (más de %g °C)." % lim
    if minutos is None:
        return base + (" Con el cuarto a %g °C no saldría de rango."
                       % config.TEMP_AMBIENTE_C)
    hora = (ahora + timedelta(minutes=minutos)).strftime("%H:%M")
    return base + (" Si la puerta se queda abierta (cuarto a %g °C), saldrá "
                   "de rango (más de %g °C) en unos %s, a las %s. "
                   "Cierren la puerta."
                   % (config.TEMP_AMBIENTE_C, lim, _formato(minutos), hora))


def mensaje_fuera_de_rango(temperatura, puerta_abierta):
    causa = ("La puerta está abierta." if puerta_abierta else
             "La puerta está cerrada: posible falla del refri o de la luz.")
    return ("🌡️ VACUNA FUERA DE RANGO: %.1f °C (límite %g °C). %s"
            % (temperatura, config.LIMITE_TEMP_C, causa))


# ---------------- envío ----------------

def enviar(texto):
    print("[TELEGRAM] %s" % texto)
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_IDS:
        print("[TELEGRAM] sin TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_IDS: "
              "solo se imprimió")
        return
    url = "https://api.telegram.org/bot%s/sendMessage" % config.TELEGRAM_BOT_TOKEN
    for chat in config.TELEGRAM_CHAT_IDS:
        try:
            r = requests.post(url, json={"chat_id": chat, "text": texto}, timeout=5)
            if not r.ok:
                print("[TELEGRAM] error %s con chat %s: %s"
                      % (r.status_code, chat, r.text))
        except requests.RequestException as e:
            print("[TELEGRAM] sin conexión: %s" % e)


# ---------------- las tres alertas ----------------

def avisar_apertura(temperatura):
    """1. Llamar cuando la puerta pasa de cerrada a abierta."""
    global _ultimo_aviso_puerta
    if time.time() - _ultimo_aviso_puerta < config.ESPERA_ENTRE_AVISOS_S:
        return
    _ultimo_aviso_puerta = time.time()
    enviar(mensaje_apertura(temperatura))


def revisar_temperatura(temperatura, puerta_abierta):
    """2. Llamar con cada lectura. Avisa al salir y al regresar a rango."""
    global _fuera_de_rango
    if temperatura is None:
        return
    lim = config.LIMITE_TEMP_C
    if not _fuera_de_rango and temperatura > lim:
        _fuera_de_rango = True
        enviar(mensaje_fuera_de_rango(temperatura, puerta_abierta))
    elif _fuera_de_rango and temperatura <= lim - config.HISTERESIS_C:
        _fuera_de_rango = False
        enviar("✅ La vacuna regresó a rango: %.1f °C." % temperatura)


def revisar_datos(segundos_sin_datos):
    """3. Llamar seguido con los segundos desde la última lectura."""
    global _sin_datos
    if not _sin_datos and segundos_sin_datos >= config.SEGUNDOS_SIN_DATOS:
        _sin_datos = True
        enviar("📡 No han llegado lecturas de temperatura en más de %d s. "
               "Revisar el cable USB, la placa y la sonda."
               % config.SEGUNDOS_SIN_DATOS)


def datos_recibidos():
    """3. Llamar cuando llega una lectura."""
    global _sin_datos
    if _sin_datos:
        _sin_datos = False
        enviar("✅ El ESP32 volvió a mandar datos.")


if __name__ == "__main__":
    enviados = []
    enviar = lambda texto: enviados.append(texto)  # noqa: E731 (prueba sin Telegram)

    # cálculo: 4 °C, cuarto a 22, tau 45 -> 45 * ln(18/14) = 11.3 min
    assert abs(minutos_para_limite(4.0) - 11.31) < 0.05
    assert minutos_para_limite(9.0) == 0.0
    assert minutos_para_limite(4.0, t_amb=7.0) is None
    t = 22.0 - (22.0 - 4.0) * math.exp(-10 / 30.0)
    assert abs(calcular_tau(4.0, t, 10) - 30.0) < 1e-9
    m = mensaje_apertura(4.0, datetime(2026, 12, 1, 14, 0))
    assert "11 min" in m and "14:11" in m, m
    assert "fuera de rango" in mensaje_apertura(9.5)
    assert "sonda" in mensaje_apertura(None)

    # 1. puerta: no repite dentro de la espera
    avisar_apertura(4.0); avisar_apertura(4.0)
    assert len(enviados) == 1

    # 2. temperatura: avisa al pasar 8, no repite, regresa solo bajo 7.5
    enviados.clear()
    for temp in (7.9, 8.2, 8.5, 7.8, 7.6, 7.4, 8.1):
        revisar_temperatura(temp, puerta_abierta=False)
    assert len(enviados) == 3, enviados          # sale, regresa, vuelve a salir
    assert "FUERA DE RANGO" in enviados[0] and "cerrada" in enviados[0]
    assert "regresó" in enviados[1]

    # 3. sin datos: avisa una vez y avisa al volver
    enviados.clear()
    revisar_datos(30); revisar_datos(61); revisar_datos(90); datos_recibidos()
    assert len(enviados) == 2 and "No han llegado" in enviados[0], enviados

    print("Pruebas OK. Ejemplo de mensaje:")
    print(m)
