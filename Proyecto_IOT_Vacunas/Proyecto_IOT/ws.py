import pymssql
from flask import Flask, request, jsonify, render_template

import config

app = Flask(__name__)

def get_connection():
    # servidor, base y usuario vienen de config.py (se cambian con setx)
    return pymssql.connect(
        server=config.SQL_SERVER,
        database=config.SQL_DATABASE,
        user=config.SQL_USER,
        password=config.SQL_PASSWORD
    )

@app.route("/")
def index():
    return render_template("index.html", limite=config.LIMITE_TEMP_C)

# CREATE (POST)
@app.route("/lecturas", methods=["POST"])
def crear_lectura():
    datos = request.get_json()
    if not datos or "temperatura" not in datos or "puerta_abierta" not in datos:
        return jsonify({"error": "Faltan campos: temperatura y puerta_abierta"}), 400

    dispositivo = datos.get("dispositivo_id", "ESP32_CONTENEDOR_01")
    temp = float(datos["temperatura"])
    puerta = int(datos["puerta_abierta"])

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO LecturasSensores (dispositivo_id, temperatura, puerta_abierta) VALUES (%s, %d, %d)",
        (dispositivo, temp, puerta)
    )
    conn.commit()
    conn.close()

    return jsonify({"mensaje": "Lectura guardada correctamente"}), 201

# READ (GET)
@app.route("/lecturas", methods=["GET"])
def obtener_lecturas():
    conn = get_connection()
    cursor = conn.cursor(as_dict=True)
    cursor.execute("SELECT TOP 20 id, dispositivo_id, temperatura, puerta_abierta, fecha_hora FROM LecturasSensores ORDER BY id DESC")
    filas = cursor.fetchall()
    conn.close()

    for f in filas:
        f["fecha_hora"] = f["fecha_hora"].strftime("%Y-%m-%d %H:%M:%S")
        f["puerta_abierta"] = int(f["puerta_abierta"])

    return jsonify(filas), 200

# UPDATE (PUT)
@app.route("/lecturas/<int:id>", methods=["PUT"])
def actualizar_lectura(id):
    datos = request.get_json()
    if not datos:
        return jsonify({"error": "Cuerpo JSON vacío"}), 400

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM LecturasSensores WHERE id = %d", (id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"error": "Registro no encontrado"}), 404

    if "temperatura" in datos:
        cursor.execute("UPDATE LecturasSensores SET temperatura = %d WHERE id = %d", (float(datos["temperatura"]), id))
    if "puerta_abierta" in datos:
        cursor.execute("UPDATE LecturasSensores SET puerta_abierta = %d WHERE id = %d", (int(datos["puerta_abierta"]), id))

    conn.commit()
    conn.close()
    return jsonify({"mensaje": f"Registro {id} actualizado"}), 200

# DELETE (DELETE)
@app.route("/lecturas/<int:id>", methods=["DELETE"])
def eliminar_lectura(id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM LecturasSensores WHERE id = %d", (id,))
    filas_afectadas = cursor.rowcount
    conn.commit()
    conn.close()

    if filas_afectadas == 0:
        return jsonify({"error": "Registro no encontrado"}), 404
    return jsonify({"mensaje": f"Registro {id} eliminado"}), 200

# 3 INDICADORES ANALÍTICOS EN TIEMPO REAL
@app.route("/indicadores", methods=["GET"])
def obtener_indicadores():
    UMBRAL_MAX_C = config.LIMITE_TEMP_C  # mismo límite que las alertas

    conn = get_connection()
    cursor = conn.cursor(as_dict=True)
    cursor.execute("SELECT TOP 100 temperatura, puerta_abierta FROM LecturasSensores ORDER BY id DESC")
    filas = cursor.fetchall()
    conn.close()

    if not filas:
        return jsonify({
            "promedio_temp": 0,
            "eventos_apertura": 0,
            "porcentaje_fuera_rango": 0
        }), 200

    temps = [float(f["temperatura"]) for f in filas]
    puertas = [int(f["puerta_abierta"]) for f in filas]

    promedio_temp = round(sum(temps) / len(temps), 2)

    puertas_cron = list(reversed(puertas))
    eventos_apertura = sum(
        1 for i in range(1, len(puertas_cron))
        if puertas_cron[i] == 1 and puertas_cron[i - 1] == 0
    )

    fuera_rango = sum(1 for t in temps if t > UMBRAL_MAX_C)
    porcentaje_fuera = round((fuera_rango / len(temps)) * 100, 1)

    return jsonify({
        "promedio_temp": promedio_temp,
        "eventos_apertura": eventos_apertura,
        "porcentaje_fuera_rango": porcentaje_fuera
    }), 200

def comprobar_sql():
    """Revisa la conexión al arrancar, para no descubrir el error hasta que
    el lector empiece a fallar."""
    try:
        get_connection().close()
        print(f"SQL Server: conectado a {config.SQL_SERVER} / {config.SQL_DATABASE}")
    except Exception as e:
        print(f"SQL Server: NO se pudo conectar a {config.SQL_SERVER} / {config.SQL_DATABASE}")
        print(f"  {e}")
        print("  Revisa la guía (Parte 1, paso 9).")

if __name__ == "__main__":
    comprobar_sql()
    app.run(debug=True, port=5000)