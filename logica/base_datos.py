import sqlite3
import pandas as pd
import os
import sys

DB_NAME = "sistema_laraya.db"

def obtener_ruta_raiz():
    # Si es un .exe, busca al lado del ejecutable. 
    # Si es código, sube un nivel desde la carpeta 'logica/' hacia la raíz.
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def obtener_conexion_db():
    ruta_db = os.path.join(obtener_ruta_raiz(), DB_NAME)
    conn = sqlite3.connect(ruta_db)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS Productos (
                    codigo TEXT PRIMARY KEY, nombre TEXT, grupo TEXT, existencia REAL, 
                    precio_unitario REAL, precio_3_piezas REAL, precio_mayoreo REAL, precio_caja REAL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS Historial_Precios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT, tipo_movimiento TEXT,
                    codigo TEXT, nombre TEXT, precio_anterior REAL, precio_nuevo REAL)''')
    conn.commit()
    return conn

def cargar_datos_desde_db():
    try:
        conn = obtener_conexion_db()
        df = pd.read_sql_query("SELECT * FROM Productos", conn)
        conn.close()
        return df
    except Exception as e:
        print(f"Error al cargar la base de datos: {e}")
        return pd.DataFrame()

def obtener_grupos_unicos():
    df = cargar_datos_desde_db()
    if not df.empty and "grupo" in df.columns:
        return sorted(df["grupo"].dropna().unique().astype(str).tolist())
    return []