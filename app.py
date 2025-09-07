from flask import Flask, render_template, jsonify, g
import threading
import time
from datetime import datetime
import socket
import psycopg2
from psycopg2 import sql
import atexit

app = Flask(__name__)

# --- Configuración del radar ---
CAMERA_IP = '192.168.6.152'
CAMERA_PORT = 3000

# --- Variable global para guardar la última velocidad y dirección ---
last_speed_data = {'speed': 'N/A', 'direction': 'N/A'}
radar_thread = None
client_socket = None

# --- Funciones de base de datos ---
def get_db_connection():
    """Establece una conexión a la base de datos PostgreSQL."""
    conn = psycopg2.connect(
        host="db",  # Nombre del servicio en docker-compose.yml
        database="radar_db",
        user="admin",
        password="password"
    )
    return conn

def log_speed_data(speed, direction):
    """Guarda la velocidad y dirección en la base de datos."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            sql.SQL("INSERT INTO records (speed, direction, timestamp) VALUES (%s, %s, %s)"),
            [speed, direction, datetime.now()]
        )
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error al guardar en la base de datos: {e}")

def setup_database():
    """Crea la tabla 'records' si no existe."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS records (
                id SERIAL PRIMARY KEY,
                speed INTEGER NOT NULL,
                direction VARCHAR(50) NOT NULL,
                timestamp TIMESTAMP NOT NULL
            );
        """)
        conn.commit()
        cursor.close()
        conn.close()
        print("Tabla 'records' verificada o creada con éxito.")
    except Exception as e:
        print(f"Error al inicializar la base de datos: {e}")

# --- Hilo de monitoreo del radar ---
def monitor_speed_thread():
    """
    Función que se ejecuta en un hilo separado para monitorear los datos del radar.
    """
    global last_speed_data, client_socket
    tiempo_en_microsegundos = 300000
    tiempo_en_segundos = tiempo_en_microsegundos / 1000000

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_socket.settimeout(5.0)

    try:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Conectando a la cámara en {CAMERA_IP}:{CAMERA_PORT}...")
        client_socket.connect((CAMERA_IP, CAMERA_PORT))
        print("¡Conexión exitosa!")
        
        while True:
            try:
                time.sleep(tiempo_en_segundos)
                data_raw = client_socket.recv(4)
                
                if data_raw and len(data_raw) == 4:
                    if data_raw[0] == 0xFC and data_raw[1] == 0xFA:
                        speed_value = data_raw[2]
                        if 5 <= speed_value <= 255:
                            last_speed_data['speed'] = speed_value
                            last_speed_data['direction'] = 'entrante'
                            print(f"Velocidad (entrante): {speed_value} km/h")
                            log_speed_data(speed_value, 'entrante')
                        else:
                            last_speed_data['speed'] = 'N/A'
                            last_speed_data['direction'] = 'N/A'
                            print("Valor de velocidad fuera de rango. Descartando.")
                    elif data_raw[0] == 0xFB and data_raw[1] == 0xFD:
                        speed_value = data_raw[2]
                        if 5 <= speed_value <= 255:
                            last_speed_data['speed'] = speed_value
                            last_speed_data['direction'] = 'saliente'
                            print(f"Velocidad (saliente): {speed_value} km/h")
                            log_speed_data(speed_value, 'saliente')
                        else:
                            last_speed_data['speed'] = 'N/A'
                            last_speed_data['direction'] = 'N/A'
                            print("Valor de velocidad fuera de rango. Descartando.")
                    else:
                        print(f"Paquete de datos no válido o no reconocido: {data_raw.hex()}")
                else:
                    print("Paquete de datos incompleto o vacío recibido.")

            except (socket.timeout, socket.error) as e:
                print(f"Error de conexión: {e}. Intentando reconectar...")
                client_socket.close()
                client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                client_socket.settimeout(5.0)
                try:
                    client_socket.connect((CAMERA_IP, CAMERA_PORT))
                    print("Reconexión exitosa.")
                except socket.error as e_reconnect:
                    print(f"Fallo al reconectar: {e_reconnect}")
                    time.sleep(5)
    except socket.error as e:
        print(f"No se pudo conectar a la cámara: {e}")
    finally:
        if client_socket:
            client_socket.close()
        print("El hilo del radar se ha cerrado.")

def close_socket():
    """Cierra el socket de forma segura al cerrar la aplicación."""
    global client_socket
    if client_socket:
        client_socket.close()
        print("Socket cerrado al salir de la aplicación.")

# Registrar la función de limpieza
atexit.register(close_socket)

# --- Rutas de Flask ---
@app.before_request
def start_thread():
    """Inicia el hilo de monitoreo solo una vez."""
    global radar_thread
    if radar_thread is None or not radar_thread.is_alive():
        radar_thread = threading.Thread(target=monitor_speed_thread, daemon=True)
        radar_thread.start()
        print("Hilo de monitoreo del radar iniciado.")

@app.route('/')
def index():
    """Renderiza la página web principal."""
    return render_template('index.html')

@app.route('/speed_data')
def get_speed_data():
    """Devuelve los últimos datos de velocidad como un objeto JSON."""
    return jsonify(last_speed_data)

if __name__ == '__main__':
    setup_database()  # Llama a la función para configurar la base de datos al inicio
    app.run(host='0.0.0.0', port=5000)