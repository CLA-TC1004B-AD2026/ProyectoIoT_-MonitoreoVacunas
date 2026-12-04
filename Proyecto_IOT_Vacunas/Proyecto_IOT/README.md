# Monitoreo de cadena de frío de vacunas

Sistema que vigila la temperatura de las vacunas dentro de un refrigerador y avisa por Telegram cuando hay un problema: la puerta se abrió, la vacuna se calentó o el sensor dejó de mandar datos.

---

## ¿Qué hace?

- **Mide** cada segundo la temperatura de la vacuna y si la puerta del refri está abierta o cerrada.
- **Guarda** las lecturas en una base de datos, para tener un historial.
- **Muestra** todo en una página web que se actualiza sola: temperatura actual, gráfica, aperturas de puerta y porcentaje del tiempo fuera de rango.
- **Avisa por Telegram** cuando algo sale mal, y dice qué pasó.

Las vacunas deben estar entre 2 y 8 °C. Si se calientan, pierden su efecto, pero se ven igual. Por eso hace falta vigilarlas todo el tiempo y no solo dos veces al día.

---

## ¿Cómo funciona?

```
 Sonda de temperatura ─┐
 (en frasco con glicol)├──► ESP32 ──USB──► Laptop ──► Base de datos ──► Página web
 Sensor de puerta ─────┘                     │
                                             └──────► Telegram (alertas)
```

1. **Los sensores.** Una sonda de temperatura va dentro de un frasco con glicol, en el centro del refri. El glicol hace que la sonda se caliente y se enfríe despacio, igual que una vacuna; así, abrir la puerta unos segundos no da falsas alarmas. Un sensor magnético en la puerta detecta si está abierta.
2. **El ESP32** es una placa pequeña que lee los dos sensores y le manda a la laptop, por el cable USB, una línea cada segundo, por ejemplo: `Temperatura: 4.50 C | Puerta: cerrada`.
3. **La laptop** recibe esas líneas, guarda una lectura cada 5 segundos en la base de datos (SQL Server) y revisa en cada línea si hay que mandar una alerta.
4. **La página web** consulta la base de datos cada 2 segundos y muestra el estado del refri.
5. **Telegram:** cuando hay un problema, la laptop les manda un mensaje a todos los responsables.

### Las alertas

| Alerta | Cuándo llega | Ejemplo |
|---|---|---|
| 🚪 **Puerta abierta** | En cuanto se abre la puerta | "Vacuna a 4.0 °C. Si la puerta se queda abierta, saldrá de rango en unos 11 min, a las 14:11." |
| 🌡️ **Fuera de rango** | Cuando la vacuna pasa de 8 °C, con la puerta abierta o cerrada | "VACUNA FUERA DE RANGO: 8.2 °C. La puerta está cerrada: posible falla del refri o de la luz." |
| 📡 **Sin datos** | Si en 1 minuto no llegan lecturas (cable, placa o sonda) | "No han llegado lecturas de temperatura en más de 60 s." |

Las alertas de fuera de rango y sin datos avisan también cuando todo regresa a la normalidad. El aviso de puerta no se repite si la abren y cierran varias veces seguidas en menos de un minuto.

### ¿Cómo calcula cuánto tiempo queda?

Cuando se abre la puerta, el sistema estima cuánto tardaría la vacuna en pasar de 8 °C si la puerta se queda abierta.

La idea es simple: un objeto frío en un cuarto caliente **se calienta rápido al principio y cada vez más despacio** conforme se acerca a la temperatura del cuarto (como un refresco que sacas del refri). Con la temperatura actual de la vacuna, la del cuarto (se supone 22 °C) y qué tan rápido se calienta ese frasco en particular, el sistema calcula cuántos minutos faltan para llegar a 8 °C.

Qué tan rápido se calienta el frasco se mide una vez con el frasco real (ver *Configuración*).

---

## Qué se necesita

- Laptop con **Windows**, **Python 3.12** y **SQL Server**.
- **ESP32** con la sonda DS18B20 y el sensor magnético, y su **cable USB de datos**.
- Un **bot de Telegram** (su token) y los chats de quienes reciben las alertas.
- Internet, solo para Telegram y para compartir la página; lo demás funciona sin internet.

---

## Instalación (solo la primera vez)

1. Instalar Python 3.12, marcando **"Add python.exe to PATH"**.
2. Doble clic en **`instalar.bat`**: instala lo necesario y al final dice `Pruebas OK`.
3. En SQL Server:
   - Activar **TCP/IP**: SQL Server Configuration Manager → *SQL Server Network Configuration* → *Protocols* → **TCP/IP → Enable**, y reiniciar el servicio de SQL Server.
   - Ejecutar **`base_datos.sql`** (en SQL Server Management Studio, con F5) para crear la base de datos.
   - Si el servicio se llama **SQL Server (SQLEXPRESS)**, además correr `setx SQL_SERVER "localhost\SQLEXPRESS"` y encender el servicio **SQL Server Browser**.
4. Configurar Telegram en una terminal:
   ```bash
   setx TELEGRAM_BOT_TOKEN "TOKEN_DEL_BOT"
   setx TELEGRAM_CHAT_IDS "chat1,chat2,chat3"
   ```
5. Subir al ESP32 el programa **`esp32_sensores/esp32_sensores.ino`** con Arduino IDE (si no lo tiene ya).
6. Cerrar y volver a abrir la terminal.

---

## Cómo usarlo

### Encender

1. Revisar que **SQL Server** esté encendido (`services.msc` → *SQL Server* → En ejecución).
2. En una terminal, dentro de la carpeta del proyecto:
   ```bash
   python ws.py
   ```
   Debe decir `SQL Server: conectado`. Dejar esta ventana abierta.
3. Conectar el **ESP32** por USB y, en otra terminal:
   ```bash
   python lector_serial.py
   ```
   Debe decir `ESP32 detectado en COM…` y luego `Guardado -> Temp: …` cada 5 segundos.
4. Abrir la página en el navegador: **http://127.0.0.1:5000**

### Compartir la página con otros

`http://127.0.0.1:5000` solo se abre en la laptop donde corre el sistema. Para que otros lo vean:

| Opción | Cuándo | Cómo |
|---|---|---|
| **VS Code (Ports)** | En la red de la escuela | Con `ws.py` corriendo: pestaña **Ports** → reenviar el puerto **5000** → clic derecho → *Port Visibility* → **Public**. Da un link `https://…devtunnels.ms` |
| **`iniciar_web.bat`** | Con el hotspot del celular (la escuela bloquea SSH) | Doble clic: arranca `ws.py` y da un link público en la segunda ventana |
| **Cloudflare** | Cualquier red | Instalar con `winget install --id Cloudflare.cloudflared` y, con `ws.py` corriendo: `cloudflared tunnel --url http://127.0.0.1:5000` |

El link funciona mientras la laptop esté prendida y con esas ventanas abiertas, y suele cambiar cada vez que se reinicia.

> **Antes de compartir el link:** cualquiera que lo tenga puede editar o borrar registros desde la página, así que no lo publiquen. Además, cambien la última línea de `ws.py` de `debug=True` a `debug=False`: el modo debug no es seguro con un link público.

### Apagar (en orden inverso)

1. En la terminal de `lector_serial.py`: **Ctrl + C**, y desconectar el ESP32.
2. Cerrar la página y la terminal de `ws.py` (y la del link público, si se usó).
3. Opcional: detener SQL Server en `services.msc`.

---

## Probar sin el ESP32

`simular_esp32.py` se hace pasar por la placa y manda lecturas inventadas, para probar las alertas sin hardware:

```bash
python simular_esp32.py                  # se abre la puerta
python simular_esp32.py --fuera-rango    # la vacuna pasa de 8 °C
python simular_esp32.py --desconexion    # el ESP32 deja de mandar datos
python simular_esp32.py --sin-sonda      # la sonda no responde
```

Los mensajes de Telegram llegan de verdad. Agregar `--con-servidor` (con `ws.py` corriendo) para que también se guarde en la base de datos y se vea en la página.

---

## Configuración

**Valores del proyecto** — en **`config.py`** (abrirlo con el Bloc de notas, cambiar el número y reiniciar los programas):

| Valor | Qué es | Viene en |
|---|---|---|
| `LIMITE_TEMP_C` | Límite de la vacuna (alertas y página) | 8 °C |
| `TEMP_AMBIENTE_C` | Temperatura supuesta del cuarto | 22 °C |
| `TAU_MIN` | Qué tan rápido se calienta el frasco | 45 min (hay que medirlo) |
| `SEGUNDOS_SIN_DATOS` | Tiempo sin lecturas antes de avisar | 60 s |

Para medir `TAU_MIN`: sacar el frasco frío del refri, anotar su temperatura, esperar 10 minutos, anotarla otra vez y correr (con esos números):

```bash
python -c "from alerta_puerta import calcular_tau; print(calcular_tau(4.0, 9.5, 10))"
```

**Lo que cambia de una computadora a otra** — con `setx` en una terminal (y luego cerrarla y abrirla):

| Variable | Para qué |
|---|---|
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_IDS` | Bot y chats que reciben las alertas |
| `SQL_SERVER` | Solo con SQL Server Express: `localhost\SQLEXPRESS` |
| `SQL_USER` / `SQL_PASSWORD` | Solo si no entra con la sesión de Windows |
| `PUERTO_COM` | Solo si no encuentra solo el ESP32, ej. `COM5` |

---

## Archivos

| Archivo | Qué es |
|---|---|
| `esp32_sensores/esp32_sensores.ino` | Programa del ESP32: lee la sonda y la puerta |
| `lector_serial.py` | Recibe los datos del ESP32, los guarda y revisa las alertas |
| `alerta_puerta.py` | Las tres alertas y el cálculo del tiempo |
| `ws.py` | Servidor web: guarda y entrega los datos, y sirve la página |
| `templates/index.html` | La página web (tablero) |
| `config.py` | Todos los valores configurables |
| `base_datos.sql` | Crea la base de datos y la tabla |
| `simular_esp32.py` | Simulador para probar sin hardware |
| `instalar.bat`, `requirements.txt` | Instalación en Windows |
| `iniciar_web.bat` | Arranca el servidor y un link público |

---

## Problemas comunes

| Problema | Qué hacer |
|---|---|
| `ws.py` dice "NO se pudo conectar" | SQL Server apagado, TCP/IP sin activar o falta crear la base de datos (`base_datos.sql`). Con SQL Server Express, revisar `SQL_SERVER` y el servicio SQL Server Browser |
| `ws.py` dice "Login failed" | No entra con la sesión de Windows: crear un usuario de SQL Server con acceso a `MonitoreoIoT` y configurarlo con `setx SQL_USER` y `setx SQL_PASSWORD` |
| "No se detectó ningún ESP32" | Usar un cable de datos y revisar el driver CP210x en el Administrador de dispositivos |
| No lee nada del ESP32 | Cerrar el Monitor Serie de Arduino; si sigue, `setx PUERTO_COM COMx` con el puerto correcto |
| "sonda no encontrada" | Revisar los cables de la sonda y la resistencia de 4.7 kΩ |
| No llegan mensajes de Telegram | Revisar el `setx`, reabrir la terminal y que cada persona le haya escrito antes al bot |

---

## Limitaciones

- Las alertas las manda la laptop: si se apaga o se cierra `lector_serial.py`, nadie avisa.
- El cálculo del tiempo es una estimación; mejora al medir `TAU_MIN` con el frasco real.
- Sin internet no salen los mensajes de Telegram (las lecturas se siguen guardando).
