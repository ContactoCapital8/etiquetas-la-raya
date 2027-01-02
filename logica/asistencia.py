# -*- coding: utf-8 -*-
"""Registro Electrónico de la Jornada Laboral (marco DOF 5807804) — parte local.

Base de datos aparte: asistencia_laraya.db.
- PIN guardado solo como sal + hash PBKDF2-HMAC-SHA256.
- CURP como llave común con el futuro sistema de RRHH.
- Cada checada y corrección lleva hash SHA-256 encadenado al registro anterior.
- Triggers de SQLite bloquean borrar y editar checadas, correcciones y empleados.
- Columna 'sincronizado' lista para subir después a la nube (Supabase).
"""
import csv
import hashlib
import hmac
import json
import os
import sqlite3
from datetime import datetime, timedelta

from .supervisor import obtener_ruta_datos

DB_ASISTENCIA = "asistencia_laraya.db"
_VUELTAS_PIN = 200_000

TIPOS_CHECADA = [
    ("ENTRADA", "Entrada"),
    ("SALIDA_COMIDA", "Salida a comida"),
    ("REGRESO_COMIDA", "Regreso de comida"),
    ("SALIDA", "Salida"),
]
ETIQUETAS_TIPO = dict(TIPOS_CHECADA)
ORDEN_TIPOS = [t[0] for t in TIPOS_CHECADA]

TIPOS_INCIDENCIA = [
    "Olvido de checada",
    "Falla de luz o PC",
    "Falta justificada",
    "Vacaciones",
    "Incapacidad",
    "Comisión",
]

DIAS_SEMANA = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]

CONFIG_DEFECTO = {
    "razon_social": "",
    "rfc": "",
    "registro_patronal": "",
    "sucursal_pc": "",
    "minutos_gracia": "10",
    "limite_retardo_mayor": "30",
    "falta_despues_de": "60",
    "horas_jornada_ordinaria": "8",
    "minutos_min_extra": "15",
    "regla_horas_extra": "Después de la jornada ordinaria",
}


def ruta_db():
    return os.path.join(obtener_ruta_datos(), DB_ASISTENCIA)


def obtener_conexion():
    conn = sqlite3.connect(ruta_db())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    _inicializar(conn)
    return conn


def _inicializar(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS config_asistencia (
        clave TEXT PRIMARY KEY,
        valor TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sucursales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        tipo TEXT NOT NULL DEFAULT 'Tienda' CHECK(tipo IN ('Tienda', 'Bodega')),
        activa INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS turnos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        hora_entrada TEXT NOT NULL,
        hora_salida TEXT NOT NULL,
        minutos_comida INTEGER NOT NULL DEFAULT 60,
        dias TEXT NOT NULL DEFAULT 'Lun,Mar,Mie,Jue,Vie,Sab',
        activo INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS empleados (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        numero_empleado TEXT NOT NULL UNIQUE,
        nombre TEXT NOT NULL,
        curp TEXT NOT NULL UNIQUE,
        puesto TEXT NOT NULL DEFAULT '',
        sucursal TEXT NOT NULL DEFAULT '',
        turno_id INTEGER REFERENCES turnos(id),
        pin_sal TEXT NOT NULL,
        pin_hash TEXT NOT NULL,
        pin_vueltas INTEGER NOT NULL DEFAULT 200000,
        activo INTEGER NOT NULL DEFAULT 1,
        fecha_alta TEXT NOT NULL,
        fecha_baja TEXT,
        sincronizado INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS checadas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        numero_empleado TEXT NOT NULL,
        curp TEXT NOT NULL,
        nombre_empleado TEXT NOT NULL,
        fecha TEXT NOT NULL,
        hora TEXT NOT NULL,
        fecha_hora TEXT NOT NULL,
        tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SALIDA_COMIDA', 'REGRESO_COMIDA', 'SALIDA')),
        sucursal TEXT NOT NULL,
        metodo TEXT NOT NULL DEFAULT 'PIN',
        es_alternativo INTEGER NOT NULL DEFAULT 0,
        motivo_alternativo TEXT,
        registrado_por TEXT,
        hash_anterior TEXT NOT NULL,
        hash_registro TEXT NOT NULL,
        sincronizado INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS correcciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha_hora TEXT NOT NULL,
        checada_id INTEGER REFERENCES checadas(id),
        numero_empleado TEXT NOT NULL,
        curp TEXT NOT NULL,
        fecha_afectada TEXT NOT NULL,
        tipo_incidencia TEXT NOT NULL,
        quien TEXT NOT NULL,
        motivo TEXT NOT NULL,
        valor_ajustado TEXT,
        hash_anterior TEXT NOT NULL,
        hash_registro TEXT NOT NULL,
        sincronizado INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS aclaraciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha_hora TEXT NOT NULL,
        numero_empleado TEXT NOT NULL,
        curp TEXT NOT NULL,
        nombre_empleado TEXT NOT NULL,
        fecha_afectada TEXT NOT NULL,
        checada_id INTEGER REFERENCES checadas(id),
        mensaje TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'Pendiente' CHECK(estado IN ('Pendiente', 'Respondida')),
        respuesta TEXT,
        respondido_por TEXT,
        respondido_en TEXT,
        sincronizado INTEGER NOT NULL DEFAULT 0
    );

    CREATE TRIGGER IF NOT EXISTS trg_emp_no_delete
    BEFORE DELETE ON empleados
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden eliminar empleados; dalo de baja');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_chec_no_delete
    BEFORE DELETE ON checadas
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden eliminar checadas');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_chec_no_update
    BEFORE UPDATE ON checadas
    WHEN NOT (
        OLD.id IS NEW.id
        AND OLD.numero_empleado IS NEW.numero_empleado
        AND OLD.curp IS NEW.curp
        AND OLD.nombre_empleado IS NEW.nombre_empleado
        AND OLD.fecha IS NEW.fecha
        AND OLD.hora IS NEW.hora
        AND OLD.fecha_hora IS NEW.fecha_hora
        AND OLD.tipo IS NEW.tipo
        AND OLD.sucursal IS NEW.sucursal
        AND OLD.metodo IS NEW.metodo
        AND OLD.es_alternativo IS NEW.es_alternativo
        AND OLD.motivo_alternativo IS NEW.motivo_alternativo
        AND OLD.registrado_por IS NEW.registrado_por
        AND OLD.hash_anterior IS NEW.hash_anterior
        AND OLD.hash_registro IS NEW.hash_registro
        AND OLD.sincronizado != NEW.sincronizado
    )
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden editar checadas; registra una corrección aparte');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_corr_no_delete
    BEFORE DELETE ON correcciones
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden eliminar correcciones');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_corr_no_update
    BEFORE UPDATE ON correcciones
    WHEN NOT (
        OLD.id IS NEW.id
        AND OLD.fecha_hora IS NEW.fecha_hora
        AND OLD.checada_id IS NEW.checada_id
        AND OLD.numero_empleado IS NEW.numero_empleado
        AND OLD.curp IS NEW.curp
        AND OLD.fecha_afectada IS NEW.fecha_afectada
        AND OLD.tipo_incidencia IS NEW.tipo_incidencia
        AND OLD.quien IS NEW.quien
        AND OLD.motivo IS NEW.motivo
        AND OLD.valor_ajustado IS NEW.valor_ajustado
        AND OLD.hash_anterior IS NEW.hash_anterior
        AND OLD.hash_registro IS NEW.hash_registro
        AND OLD.sincronizado != NEW.sincronizado
    )
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden editar correcciones');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_acl_no_delete
    BEFORE DELETE ON aclaraciones
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden eliminar aclaraciones');
    END;
    """)
    for k, v in CONFIG_DEFECTO.items():
        conn.execute("INSERT OR IGNORE INTO config_asistencia (clave, valor) VALUES (?, ?)", (k, v))
    conn.commit()
    _migrar_nube(conn)


# ----------------------------------------------------------- hashing & PIN
def _hash_pin(pin):
    pin = str(pin or "").strip()
    if len(pin) < 6 or not pin.isdigit():
        raise ValueError("El PIN debe tener al menos 6 dígitos.")
    sal = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), sal, _VUELTAS_PIN)
    return sal.hex(), h.hex(), _VUELTAS_PIN


def _verificar_pin_row(row, pin):
    sal = bytes.fromhex(row["pin_sal"])
    h_ok = bytes.fromhex(row["pin_hash"])
    vueltas = int(row["pin_vueltas"])
    h = hashlib.pbkdf2_hmac("sha256", str(pin or "").strip().encode("utf-8"), sal, vueltas)
    return hmac.compare_digest(h, h_ok)


def _hash_checada(campos, hash_anterior):
    payload = json.dumps({
        "numero_empleado": campos["numero_empleado"],
        "curp": campos["curp"],
        "nombre_empleado": campos["nombre_empleado"],
        "fecha": campos["fecha"],
        "hora": campos["hora"],
        "fecha_hora": campos["fecha_hora"],
        "tipo": campos["tipo"],
        "sucursal": campos["sucursal"],
        "metodo": campos["metodo"],
        "es_alternativo": int(campos["es_alternativo"]),
        "motivo_alternativo": campos.get("motivo_alternativo") or "",
        "registrado_por": campos.get("registrado_por") or "",
        "hash_anterior": hash_anterior,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _hash_correccion(campos, hash_anterior):
    payload = json.dumps({
        "fecha_hora": campos["fecha_hora"],
        "checada_id": campos.get("checada_id"),
        "numero_empleado": campos["numero_empleado"],
        "curp": campos["curp"],
        "fecha_afectada": campos["fecha_afectada"],
        "tipo_incidencia": campos["tipo_incidencia"],
        "quien": campos["quien"],
        "motivo": campos["motivo"],
        "valor_ajustado": campos.get("valor_ajustado") or "",
        "hash_anterior": hash_anterior,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ----------------------------------------------------------- configuración
def obtener_config():
    conn = obtener_conexion()
    try:
        cfg = dict(CONFIG_DEFECTO)
        for r in conn.execute("SELECT clave, valor FROM config_asistencia").fetchall():
            cfg[r["clave"]] = r["valor"]
        return cfg
    finally:
        conn.close()


def guardar_config(datos):
    conn = obtener_conexion()
    try:
        for k, v in datos.items():
            conn.execute(
                "INSERT INTO config_asistencia (clave, valor) VALUES (?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
                (str(k), str(v).strip()),
            )
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------- sucursales
def listar_sucursales(solo_activas=False):
    conn = obtener_conexion()
    try:
        q = "SELECT * FROM sucursales" + (" WHERE activa = 1" if solo_activas else "") + " ORDER BY nombre ASC"
        return [dict(r) for r in conn.execute(q).fetchall()]
    finally:
        conn.close()


def guardar_sucursal(nombre, tipo="Tienda", activa=1):
    nombre = str(nombre or "").strip()
    if not nombre:
        raise ValueError("Escribe el nombre de la sucursal.")
    if tipo not in ("Tienda", "Bodega"):
        tipo = "Tienda"
    conn = obtener_conexion()
    try:
        conn.execute(
            "INSERT INTO sucursales (nombre, tipo, activa) VALUES (?, ?, ?) "
            "ON CONFLICT(nombre) DO UPDATE SET tipo = excluded.tipo, activa = excluded.activa",
            (nombre, tipo, int(bool(activa))),
        )
        conn.commit()
    finally:
        conn.close()


def cambiar_estado_sucursal(sucursal_id, activa):
    conn = obtener_conexion()
    try:
        conn.execute("UPDATE sucursales SET activa = ? WHERE id = ?", (int(bool(activa)), int(sucursal_id)))
        conn.commit()
    finally:
        conn.close()


# ------------------------------------------------------------------- turnos
def listar_turnos(solo_activos=False):
    conn = obtener_conexion()
    try:
        q = "SELECT * FROM turnos" + (" WHERE activo = 1" if solo_activos else "") + " ORDER BY nombre ASC"
        return [dict(r) for r in conn.execute(q).fetchall()]
    finally:
        conn.close()


def _validar_hora(hhmm):
    hhmm = str(hhmm or "").strip()
    datetime.strptime(hhmm, "%H:%M")
    return hhmm


def guardar_turno(nombre, hora_entrada, hora_salida, minutos_comida=60, dias="Lun,Mar,Mie,Jue,Vie,Sab", activo=1):
    nombre = str(nombre or "").strip()
    if not nombre:
        raise ValueError("Escribe el nombre del turno.")
    try:
        he = _validar_hora(hora_entrada)
        hs = _validar_hora(hora_salida)
    except Exception:
        raise ValueError("Las horas del turno deben ir en formato HH:MM (ej. 08:00).")
    try:
        mc = int(minutos_comida)
        if mc < 0 or mc > 240:
            raise ValueError
    except Exception:
        raise ValueError("Los minutos de comida deben ser un número entre 0 y 240.")
    dias_limpio = ",".join(d.strip() for d in str(dias).split(",") if d.strip())
    if not dias_limpio:
        raise ValueError("Indica los días del turno (ej. Lun,Mar,Mie,Jue,Vie,Sab).")
    conn = obtener_conexion()
    try:
        conn.execute(
            "INSERT INTO turnos (nombre, hora_entrada, hora_salida, minutos_comida, dias, activo) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(nombre) DO UPDATE SET hora_entrada=excluded.hora_entrada, "
            "hora_salida=excluded.hora_salida, minutos_comida=excluded.minutos_comida, "
            "dias=excluded.dias, activo=excluded.activo",
            (nombre, he, hs, mc, dias_limpio, int(bool(activo))),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------- empleados
def listar_empleados(solo_activos=False):
    conn = obtener_conexion()
    try:
        q = """
        SELECT e.id, e.numero_empleado, e.nombre, e.curp, e.puesto, e.sucursal,
               e.turno_id, COALESCE(t.nombre, '') AS turno_nombre,
               e.activo, e.fecha_alta, e.fecha_baja, e.sincronizado
        FROM empleados e
        LEFT JOIN turnos t ON t.id = e.turno_id
        """ + (" WHERE e.activo = 1" if solo_activos else "") + " ORDER BY e.activo DESC, e.nombre ASC"
        return [dict(r) for r in conn.execute(q).fetchall()]
    finally:
        conn.close()


def guardar_empleado(numero_empleado, nombre, curp, puesto="", sucursal="", turno_id=None, pin=None, activo=1):
    num = str(numero_empleado or "").strip()
    nom = str(nombre or "").strip()
    curp_u = str(curp or "").strip().upper()
    if not num:
        raise ValueError("Escribe el número de empleado.")
    if not nom:
        raise ValueError("Escribe el nombre completo.")
    if len(curp_u) < 10:
        raise ValueError("Escribe una CURP válida (18 caracteres recomendados).")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = obtener_conexion()
    try:
        ex = conn.execute("SELECT id, activo FROM empleados WHERE numero_empleado = ?", (num,)).fetchone()
        if ex is None:
            if not pin:
                raise ValueError("Escribe un PIN inicial de al menos 6 dígitos.")
            sal, h, v = _hash_pin(pin)
            conn.execute(
                """INSERT INTO empleados
                   (numero_empleado, nombre, curp, puesto, sucursal, turno_id, pin_sal, pin_hash, pin_vueltas, activo, fecha_alta, pin_pendiente)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (num, nom, curp_u, str(puesto or "").strip(), str(sucursal or "").strip(),
                 int(turno_id) if turno_id else None, sal, h, v, int(bool(activo)), ahora),
            )
        else:
            baja = None if activo else ahora
            if pin and str(pin).strip():
                sal, h, v = _hash_pin(pin)
                conn.execute(
                    """UPDATE empleados SET nombre=?, curp=?, puesto=?, sucursal=?, turno_id=?,
                       pin_sal=?, pin_hash=?, pin_vueltas=?, activo=?, fecha_baja=COALESCE(fecha_baja, ?), sincronizado=0, pin_pendiente=1
                       WHERE numero_empleado=?""",
                    (nom, curp_u, str(puesto or "").strip(), str(sucursal or "").strip(),
                     int(turno_id) if turno_id else None, sal, h, v, int(bool(activo)), baja, num),
                )
            else:
                conn.execute(
                    """UPDATE empleados SET nombre=?, curp=?, puesto=?, sucursal=?, turno_id=?,
                       activo=?, fecha_baja=CASE WHEN ?=1 THEN NULL ELSE COALESCE(fecha_baja, ?) END, sincronizado=0
                       WHERE numero_empleado=?""",
                    (nom, curp_u, str(puesto or "").strip(), str(sucursal or "").strip(),
                     int(turno_id) if turno_id else None, int(bool(activo)), int(bool(activo)), baja, num),
                )
        conn.commit()
    except sqlite3.IntegrityError as ex:
        raise ValueError("Ya existe otro empleado con ese número o esa CURP.") from ex
    finally:
        conn.close()


def dar_de_baja_empleado(numero_empleado):
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = obtener_conexion()
    try:
        conn.execute(
            "UPDATE empleados SET activo = 0, fecha_baja = ?, sincronizado = 0 WHERE numero_empleado = ?",
            (ahora, str(numero_empleado).strip()),
        )
        conn.commit()
    finally:
        conn.close()


# ----------------------------------------------------------------- checadas
def sugerir_siguiente_checada(numero_empleado, fecha=None):
    """Sugiere el siguiente tipo de checada según la última registrada hoy."""
    num = str(numero_empleado or "").strip()
    if not num:
        return "ENTRADA"
    hoy = fecha or datetime.now().strftime("%Y-%m-%d")
    conn = obtener_conexion()
    try:
        row = conn.execute(
            "SELECT tipo FROM checadas WHERE numero_empleado = ? AND fecha = ? ORDER BY id DESC LIMIT 1",
            (num, hoy),
        ).fetchone()
        if not row:
            return "ENTRADA"
        idx = ORDEN_TIPOS.index(row["tipo"])
        return ORDEN_TIPOS[(idx + 1) % len(ORDEN_TIPOS)]
    finally:
        conn.close()


def autenticar_empleado(numero_empleado, pin):
    num = str(numero_empleado or "").strip()
    conn = obtener_conexion()
    try:
        row = conn.execute("SELECT * FROM empleados WHERE numero_empleado = ?", (num,)).fetchone()
        if row is None:
            raise ValueError("Número de empleado no encontrado.")
        if not row["activo"]:
            raise ValueError("Este empleado está dado de baja.")
        if not _verificar_pin_row(row, pin):
            raise ValueError("PIN incorrecto.")
        return dict(row)
    finally:
        conn.close()


def empleado_por_pin(pin):
    """Encuentra al colaborador activo cuyo PIN coincide."""
    pin = str(pin or "").strip()
    if not pin:
        raise ValueError("Escribe tu PIN.")
    conn = obtener_conexion()
    try:
        filas = conn.execute("SELECT * FROM empleados").fetchall()
    finally:
        conn.close()
    coinciden = [dict(f) for f in filas if _verificar_pin_row(f, pin)]
    activos = [f for f in coinciden if f["activo"]]
    if len(activos) == 1:
        return activos[0]
    if len(activos) > 1:
        raise ValueError("Este PIN coincide con más de un colaborador. Pide ayuda a tu supervisor.")
    if coinciden:
        raise ValueError("Este empleado está dado de baja.")
    raise ValueError("PIN incorrecto.")


def registrar_checada(numero_empleado, pin, tipo, metodo="PIN", sucursal=None):
    if tipo not in ETIQUETAS_TIPO:
        raise ValueError("Tipo de checada no válido.")
    emp = autenticar_empleado(numero_empleado, pin)
    ahora = datetime.now()
    fecha = ahora.strftime("%Y-%m-%d")
    hora = ahora.strftime("%H:%M:%S")
    fecha_hora = ahora.strftime("%Y-%m-%d %H:%M:%S")
    cfg = obtener_config()
    suc = (sucursal or cfg.get("sucursal_pc") or emp.get("sucursal") or "Sin sucursal").strip()
    return _insertar_checada({
        "numero_empleado": emp["numero_empleado"],
        "curp": emp["curp"],
        "nombre_empleado": emp["nombre"],
        "fecha": fecha,
        "hora": hora,
        "fecha_hora": fecha_hora,
        "tipo": tipo,
        "sucursal": suc,
        "metodo": metodo or "PIN",
        "es_alternativo": 0,
        "motivo_alternativo": "",
        "registrado_por": "",
    })


def registrar_checada_alternativa(numero_empleado, fecha, hora, tipo, motivo, registrado_por, sucursal=None):
    """Registro posterior por falla de luz o PC; queda marcado como alternativo y encadenado."""
    if tipo not in ETIQUETAS_TIPO:
        raise ValueError("Tipo de checada no válido.")
    motivo = str(motivo or "").strip()
    registrado_por = str(registrado_por or "").strip()
    if not motivo:
        raise ValueError("Escribe el motivo del registro alternativo.")
    if not registrado_por:
        raise ValueError("Falta quién registra.")
    try:
        datetime.strptime(str(fecha).strip(), "%Y-%m-%d")
    except Exception:
        raise ValueError("La fecha debe ir en formato AAAA-MM-DD.")
    h_txt = str(hora).strip()
    if len(h_txt) == 5:
        h_txt += ":00"
    try:
        datetime.strptime(h_txt, "%H:%M:%S")
    except Exception:
        raise ValueError("La hora debe ir en formato HH:MM o HH:MM:SS.")

    conn = obtener_conexion()
    try:
        emp = conn.execute("SELECT * FROM empleados WHERE numero_empleado = ?", (str(numero_empleado).strip(),)).fetchone()
        if emp is None:
            raise ValueError("Empleado no encontrado.")
        emp = dict(emp)
    finally:
        conn.close()

    cfg = obtener_config()
    suc = (sucursal or cfg.get("sucursal_pc") or emp.get("sucursal") or "Sin sucursal").strip()
    return _insertar_checada({
        "numero_empleado": emp["numero_empleado"],
        "curp": emp["curp"],
        "nombre_empleado": emp["nombre"],
        "fecha": str(fecha).strip(),
        "hora": h_txt,
        "fecha_hora": f"{str(fecha).strip()} {h_txt}",
        "tipo": tipo,
        "sucursal": suc,
        "metodo": "ALTERNATIVO",
        "es_alternativo": 1,
        "motivo_alternativo": motivo,
        "registrado_por": registrado_por,
    })


def _insertar_checada(campos):
    conn = obtener_conexion()
    try:
        ult = conn.execute("SELECT hash_registro FROM checadas ORDER BY id DESC LIMIT 1").fetchone()
        hash_ant = ult["hash_registro"] if ult else "GENESIS"
        hash_reg = _hash_checada(campos, hash_ant)
        cur = conn.execute(
            """INSERT INTO checadas
               (numero_empleado, curp, nombre_empleado, fecha, hora, fecha_hora, tipo, sucursal,
                metodo, es_alternativo, motivo_alternativo, registrado_por, hash_anterior, hash_registro)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                campos["numero_empleado"], campos["curp"], campos["nombre_empleado"],
                campos["fecha"], campos["hora"], campos["fecha_hora"], campos["tipo"],
                campos["sucursal"], campos["metodo"], int(campos["es_alternativo"]),
                campos.get("motivo_alternativo") or "", campos.get("registrado_por") or "",
                hash_ant, hash_reg,
            ),
        )
        cid = cur.lastrowid
        conn.commit()
        campos["id"] = cid
        campos["hash_anterior"] = hash_ant
        campos["hash_registro"] = hash_reg
        return campos
    finally:
        conn.close()


def listar_checadas(numero_empleado=None, fecha_desde="", fecha_hasta="", sucursal="", limite=500):
    conn = obtener_conexion()
    try:
        sql = "SELECT * FROM checadas WHERE 1=1"
        params = []
        if numero_empleado:
            sql += " AND numero_empleado = ?"
            params.append(str(numero_empleado).strip())
        if fecha_desde:
            sql += " AND fecha >= ?"
            params.append(str(fecha_desde).strip())
        if fecha_hasta:
            sql += " AND fecha <= ?"
            params.append(str(fecha_hasta).strip())
        if sucursal and sucursal != "Todas":
            sql += " AND sucursal = ?"
            params.append(str(sucursal).strip())
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(int(limite))
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


# -------------------------------------------- incidencias / correcciones
def registrar_incidencia(numero_empleado, fecha_afectada, tipo_incidencia, quien, motivo, checada_id=None, valor_ajustado=""):
    motivo = str(motivo or "").strip()
    quien = str(quien or "").strip()
    if not motivo:
        raise ValueError("Escribe el motivo de la incidencia.")
    if not quien:
        raise ValueError("Falta quién registra la incidencia.")
    try:
        datetime.strptime(str(fecha_afectada).strip(), "%Y-%m-%d")
    except Exception:
        raise ValueError("La fecha afectada debe ir en formato AAAA-MM-DD.")
    conn = obtener_conexion()
    try:
        emp = conn.execute("SELECT * FROM empleados WHERE numero_empleado = ?", (str(numero_empleado).strip(),)).fetchone()
        if emp is None:
            raise ValueError("Empleado no encontrado.")
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ult = conn.execute("SELECT hash_registro FROM correcciones ORDER BY id DESC LIMIT 1").fetchone()
        hash_ant = ult["hash_registro"] if ult else "GENESIS"
        campos = {
            "fecha_hora": ahora,
            "checada_id": int(checada_id) if checada_id else None,
            "numero_empleado": emp["numero_empleado"],
            "curp": emp["curp"],
            "fecha_afectada": str(fecha_afectada).strip(),
            "tipo_incidencia": str(tipo_incidencia).strip(),
            "quien": quien,
            "motivo": motivo,
            "valor_ajustado": str(valor_ajustado or "").strip(),
        }
        hash_reg = _hash_correccion(campos, hash_ant)
        cur = conn.execute(
            """INSERT INTO correcciones
               (fecha_hora, checada_id, numero_empleado, curp, fecha_afectada, tipo_incidencia,
                quien, motivo, valor_ajustado, hash_anterior, hash_registro)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                campos["fecha_hora"], campos["checada_id"], campos["numero_empleado"], campos["curp"],
                campos["fecha_afectada"], campos["tipo_incidencia"], campos["quien"], campos["motivo"],
                campos["valor_ajustado"], hash_ant, hash_reg,
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def listar_correcciones(numero_empleado=None, fecha_desde="", fecha_hasta=""):
    conn = obtener_conexion()
    try:
        sql = "SELECT * FROM correcciones WHERE 1=1"
        params = []
        if numero_empleado:
            sql += " AND numero_empleado = ?"
            params.append(str(numero_empleado).strip())
        if fecha_desde:
            sql += " AND fecha_afectada >= ?"
            params.append(str(fecha_desde).strip())
        if fecha_hasta:
            sql += " AND fecha_afectada <= ?"
            params.append(str(fecha_hasta).strip())
        sql += " ORDER BY id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


# ------------------------------------------------------------ aclaraciones
def crear_aclaracion(numero_empleado, pin, fecha_afectada, mensaje, checada_id=None):
    emp = autenticar_empleado(numero_empleado, pin)
    mensaje = str(mensaje or "").strip()
    if not mensaje:
        raise ValueError("Escribe tu aclaración.")
    fecha_afectada = str(fecha_afectada or datetime.now().strftime("%Y-%m-%d")).strip()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = obtener_conexion()
    try:
        cur = conn.execute(
            """INSERT INTO aclaraciones
               (fecha_hora, numero_empleado, curp, nombre_empleado, fecha_afectada, checada_id, mensaje)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (ahora, emp["numero_empleado"], emp["curp"], emp["nombre"],
             fecha_afectada, int(checada_id) if checada_id else None, mensaje),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def listar_aclaraciones(numero_empleado=None, estado="Todas"):
    conn = obtener_conexion()
    try:
        sql = "SELECT * FROM aclaraciones WHERE 1=1"
        params = []
        if numero_empleado:
            sql += " AND numero_empleado = ?"
            params.append(str(numero_empleado).strip())
        if estado and estado != "Todas":
            sql += " AND estado = ?"
            params.append(estado)
        sql += " ORDER BY id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def responder_aclaracion(aclaracion_id, respuesta, respondido_por):
    respuesta = str(respuesta or "").strip()
    respondido_por = str(respondido_por or "").strip()
    if not respuesta:
        raise ValueError("Escribe la respuesta.")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = obtener_conexion()
    try:
        conn.execute(
            "UPDATE aclaraciones SET estado='Respondida', respuesta=?, respondido_por=?, respondido_en=?, sincronizado=0 WHERE id=?",
            (respuesta, respondido_por, ahora, int(aclaracion_id)),
        )
        conn.commit()
    finally:
        conn.close()


# -------------------------------------------------------------- integridad
def verificar_integridad():
    """Verifica toda la cadena SHA-256 de checadas y correcciones."""
    conn = obtener_conexion()
    errores = []
    try:
        checadas = conn.execute("SELECT * FROM checadas ORDER BY id ASC").fetchall()
        prev = "GENESIS"
        for r in checadas:
            d = dict(r)
            if d["hash_anterior"] != prev:
                errores.append(f"Checada #{d['id']}: hash anterior no coincide.")
            esperado = _hash_checada(d, d["hash_anterior"])
            if d["hash_registro"] != esperado:
                errores.append(f"Checada #{d['id']} ({d['numero_empleado']} {d['fecha_hora']}): registro alterado.")
            prev = d["hash_registro"]

        corrs = conn.execute("SELECT * FROM correcciones ORDER BY id ASC").fetchall()
        prev_c = "GENESIS"
        for r in corrs:
            d = dict(r)
            if d["hash_anterior"] != prev_c:
                errores.append(f"Corrección #{d['id']}: hash anterior no coincide.")
            esperado = _hash_correccion(d, d["hash_anterior"])
            if d["hash_registro"] != esperado:
                errores.append(f"Corrección #{d['id']} ({d['numero_empleado']} {d['fecha_afectada']}): registro alterado.")
            prev_c = d["hash_registro"]

        return {
            "ok": len(errores) == 0,
            "total_checadas": len(checadas),
            "total_correcciones": len(corrs),
            "errores": errores,
        }
    finally:
        conn.close()


# --------------------------------------------------- reporte y exportación
def _parse_hhmm(txt):
    partes = str(txt).split(":")
    return int(partes[0]) * 60 + int(partes[1])


def generar_reporte(fecha_ini, fecha_fin, numero_empleado=None, sucursal=None):
    """Calcula horas ordinarias, extras, retardos y faltas usando turnos y tolerancias."""
    d_ini = datetime.strptime(str(fecha_ini).strip(), "%Y-%m-%d").date()
    d_fin = datetime.strptime(str(fecha_fin).strip(), "%Y-%m-%d").date()
    if d_fin < d_ini:
        raise ValueError("La fecha final debe ser igual o posterior a la inicial.")

    cfg = obtener_config()
    gracia = int(cfg.get("minutos_gracia", 10) or 10)
    ret_mayor = int(cfg.get("limite_retardo_mayor", 30) or 30)
    falta_min = int(cfg.get("falta_despues_de", 60) or 60)
    jornada_ord = float(cfg.get("horas_jornada_ordinaria", 8) or 8)
    min_extra = int(cfg.get("minutos_min_extra", 15) or 15)

    conn = obtener_conexion()
    try:
        turnos = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM turnos").fetchall()}
        q_emp = "SELECT * FROM empleados WHERE 1=1"
        p_emp = []
        if numero_empleado and numero_empleado != "Todos":
            q_emp += " AND numero_empleado = ?"
            p_emp.append(str(numero_empleado).strip())
        if sucursal and sucursal != "Todas":
            q_emp += " AND sucursal = ?"
            p_emp.append(str(sucursal).strip())
        q_emp += " ORDER BY nombre ASC"
        empleados = [dict(r) for r in conn.execute(q_emp, p_emp).fetchall()]

        chec_rows = conn.execute(
            "SELECT * FROM checadas WHERE fecha >= ? AND fecha <= ? ORDER BY fecha ASC, hora ASC, id ASC",
            (d_ini.isoformat(), d_fin.isoformat()),
        ).fetchall()
        corr_rows = conn.execute(
            "SELECT * FROM correcciones WHERE fecha_afectada >= ? AND fecha_afectada <= ? ORDER BY id ASC",
            (d_ini.isoformat(), d_fin.isoformat()),
        ).fetchall()
    finally:
        conn.close()

    por_emp_dia = {}
    for r in chec_rows:
        por_emp_dia.setdefault((r["numero_empleado"], r["fecha"]), []).append(dict(r))
    corr_emp_dia = {}
    for r in corr_rows:
        corr_emp_dia.setdefault((r["numero_empleado"], r["fecha_afectada"]), []).append(dict(r))

    detalle = []
    resumen = []

    for emp in empleados:
        turno = turnos.get(emp["turno_id"]) if emp.get("turno_id") else None
        dias_turno = set(d.strip() for d in (turno["dias"] if turno else "Lun,Mar,Mie,Jue,Vie,Sab").split(",") if d.strip())
        h_ent_turno = _parse_hhmm(turno["hora_entrada"]) if turno else _parse_hhmm("08:00")
        comida_turno = int(turno["minutos_comida"]) if turno else 60

        tot_ord = 0.0
        tot_ext = 0.0
        tot_ret = 0
        tot_fal = 0
        tot_inc = 0

        dia = d_ini
        while dia <= d_fin:
            f_str = dia.isoformat()
            dia_nom = DIAS_SEMANA[dia.weekday()]
            ch = por_emp_dia.get((emp["numero_empleado"], f_str), [])
            co = corr_emp_dia.get((emp["numero_empleado"], f_str), [])

            entrada = next((x["hora"] for x in ch if x["tipo"] == "ENTRADA"), "")
            sal_com = next((x["hora"] for x in ch if x["tipo"] == "SALIDA_COMIDA"), "")
            reg_com = next((x["hora"] for x in ch if x["tipo"] == "REGRESO_COMIDA"), "")
            salida = next((x["hora"] for x in reversed(ch) if x["tipo"] == "SALIDA"), "")
            inc_txt = "; ".join(x["tipo_incidencia"] for x in co)
            justifica = any(x["tipo_incidencia"] in ("Vacaciones", "Incapacidad", "Falta justificada", "Comisión") for x in co)

            estado = "Descanso"
            h_ord = 0.0
            h_ext = 0.0
            retardo_min = 0

            if justifica:
                estado = co[0]["tipo_incidencia"]
                tot_inc += 1
            elif not entrada:
                if dia_nom in dias_turno:
                    estado = "Falta"
                    tot_fal += 1
            else:
                m_ent = _parse_hhmm(entrada)
                dif = m_ent - h_ent_turno
                if dif <= gracia:
                    estado = "A tiempo"
                elif dif <= ret_mayor:
                    estado = "Retardo menor"
                    retardo_min = dif
                    tot_ret += 1
                elif dif <= falta_min:
                    estado = "Retardo mayor"
                    retardo_min = dif
                    tot_ret += 1
                else:
                    estado = "Falta por retardo"
                    retardo_min = dif
                    tot_fal += 1

                if salida:
                    m_sal = _parse_hhmm(salida)
                    trab = max(0, m_sal - m_ent)
                    if sal_com and reg_com:
                        trab = max(0, trab - max(0, _parse_hhmm(reg_com) - _parse_hhmm(sal_com)))
                    elif trab > 300:
                        trab = max(0, trab - comida_turno)
                    horas = round(trab / 60.0, 2)
                    if horas <= jornada_ord:
                        h_ord = horas
                    else:
                        h_ord = jornada_ord
                        extra_min = (horas - jornada_ord) * 60.0
                        h_ext = round(horas - jornada_ord, 2) if extra_min >= min_extra else 0.0
                    tot_ord += h_ord
                    tot_ext += h_ext

            if entrada or co or dia_nom in dias_turno:
                detalle.append({
                    "fecha": f_str,
                    "numero_empleado": emp["numero_empleado"],
                    "curp": emp["curp"],
                    "nombre": emp["nombre"],
                    "sucursal": emp["sucursal"],
                    "entrada": entrada[:5] if entrada else "",
                    "salida_comida": sal_com[:5] if sal_com else "",
                    "regreso_comida": reg_com[:5] if reg_com else "",
                    "salida": salida[:5] if salida else "",
                    "horas_ordinarias": round(h_ord, 2),
                    "horas_extra": round(h_ext, 2),
                    "retardo_min": retardo_min,
                    "estado": estado,
                    "incidencias": inc_txt,
                })
            dia += timedelta(days=1)

        resumen.append({
            "numero_empleado": emp["numero_empleado"],
            "curp": emp["curp"],
            "nombre": emp["nombre"],
            "sucursal": emp["sucursal"],
            "horas_ordinarias": round(tot_ord, 2),
            "horas_extra": round(tot_ext, 2),
            "retardos": tot_ret,
            "faltas": tot_fal,
            "incidencias": tot_inc,
        })

    return {
        "generado_en": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "empresa": {
            "razon_social": cfg.get("razon_social", ""),
            "rfc": cfg.get("rfc", ""),
            "registro_patronal": cfg.get("registro_patronal", ""),
        },
        "filtros": {
            "fecha_ini": d_ini.isoformat(),
            "fecha_fin": d_fin.isoformat(),
            "numero_empleado": numero_empleado or "Todos",
            "sucursal": sucursal or "Todas",
        },
        "tolerancias": {
            "minutos_gracia": gracia,
            "limite_retardo_mayor": ret_mayor,
            "falta_despues_de": falta_min,
            "horas_jornada_ordinaria": jornada_ord,
            "minutos_min_extra": min_extra,
            "regla_horas_extra": cfg.get("regla_horas_extra", ""),
        },
        "resumen": resumen,
        "detalle": detalle,
    }


def exportar_reporte_csv(ruta_archivo, reporte):
    campos = [
        "fecha", "numero_empleado", "curp", "nombre", "sucursal",
        "entrada", "salida_comida", "regreso_comida", "salida",
        "horas_ordinarias", "horas_extra", "retardo_min", "estado", "incidencias",
    ]
    with open(ruta_archivo, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        for r in reporte["detalle"]:
            w.writerow(r)


def exportar_reporte_json(ruta_archivo, reporte):
    with open(ruta_archivo, "w", encoding="utf-8") as f:
        json.dump(reporte, f, indent=2, ensure_ascii=False)


# ------------------------------------------------ migración para la nube
def _columnas(conn, tabla):
    return {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})").fetchall()}


def _migrar_nube(conn):
    """Agrega uuid y dispositivo_id a checadas, correcciones y aclaraciones (sincronización).

    Los triggers de solo inserción se conservan; solo se amplían para permitir
    llenar uuid/dispositivo_id cuando están vacíos (filas anteriores) y para
    proteger también esas columnas nuevas.
    """
    import uuid as _uuid
    nuevas = {
        "checadas": [("uuid", "TEXT"), ("dispositivo_id", "TEXT")],
        "correcciones": [("uuid", "TEXT"), ("dispositivo_id", "TEXT")],
        "aclaraciones": [("uuid", "TEXT"), ("dispositivo_id", "TEXT")],
        "empleados": [("pin_pendiente", "INTEGER NOT NULL DEFAULT 0"), ("desde_nube", "INTEGER NOT NULL DEFAULT 0"),
                      ("pin_temporal", "INTEGER NOT NULL DEFAULT 0")],
        "turnos": [("id_nube", "INTEGER")],
    }
    for tabla, cols in nuevas.items():
        existentes = _columnas(conn, tabla)
        for nombre, tipo in cols:
            if nombre not in existentes:
                conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}")
    for tabla in ("checadas", "correcciones", "aclaraciones"):
        conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS idx_{tabla}_uuid ON {tabla}(uuid)")

    # Triggers: se recrean solo si todavía no incluyen la protección de uuid.
    fila = conn.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='trg_chec_no_update'").fetchone()
    if fila and "uuid" not in (fila[0] or ""):
        conn.executescript("""
        DROP TRIGGER IF EXISTS trg_chec_no_update;
        DROP TRIGGER IF EXISTS trg_corr_no_update;
        """)
    conn.executescript("""
    CREATE TRIGGER IF NOT EXISTS trg_chec_no_update
    BEFORE UPDATE ON checadas
    WHEN NOT (
        OLD.id IS NEW.id
        AND OLD.numero_empleado IS NEW.numero_empleado
        AND OLD.curp IS NEW.curp
        AND OLD.nombre_empleado IS NEW.nombre_empleado
        AND OLD.fecha IS NEW.fecha
        AND OLD.hora IS NEW.hora
        AND OLD.fecha_hora IS NEW.fecha_hora
        AND OLD.tipo IS NEW.tipo
        AND OLD.sucursal IS NEW.sucursal
        AND OLD.metodo IS NEW.metodo
        AND OLD.es_alternativo IS NEW.es_alternativo
        AND OLD.motivo_alternativo IS NEW.motivo_alternativo
        AND OLD.registrado_por IS NEW.registrado_por
        AND OLD.hash_anterior IS NEW.hash_anterior
        AND OLD.hash_registro IS NEW.hash_registro
        AND (OLD.uuid IS NEW.uuid OR OLD.uuid IS NULL OR OLD.uuid = '')
        AND (OLD.dispositivo_id IS NEW.dispositivo_id OR OLD.dispositivo_id IS NULL OR OLD.dispositivo_id = '')
        AND (OLD.sincronizado != NEW.sincronizado
             OR ((OLD.uuid IS NULL OR OLD.uuid = '') AND NEW.uuid IS NOT NULL)
             OR ((OLD.dispositivo_id IS NULL OR OLD.dispositivo_id = '') AND NEW.dispositivo_id IS NOT NULL))
    )
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden editar checadas; registra una corrección aparte');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_corr_no_update
    BEFORE UPDATE ON correcciones
    WHEN NOT (
        OLD.id IS NEW.id
        AND OLD.fecha_hora IS NEW.fecha_hora
        AND OLD.checada_id IS NEW.checada_id
        AND OLD.numero_empleado IS NEW.numero_empleado
        AND OLD.curp IS NEW.curp
        AND OLD.fecha_afectada IS NEW.fecha_afectada
        AND OLD.tipo_incidencia IS NEW.tipo_incidencia
        AND OLD.quien IS NEW.quien
        AND OLD.motivo IS NEW.motivo
        AND OLD.valor_ajustado IS NEW.valor_ajustado
        AND OLD.hash_anterior IS NEW.hash_anterior
        AND OLD.hash_registro IS NEW.hash_registro
        AND (OLD.uuid IS NEW.uuid OR OLD.uuid IS NULL OR OLD.uuid = '')
        AND (OLD.dispositivo_id IS NEW.dispositivo_id OR OLD.dispositivo_id IS NULL OR OLD.dispositivo_id = '')
        AND (OLD.sincronizado != NEW.sincronizado
             OR ((OLD.uuid IS NULL OR OLD.uuid = '') AND NEW.uuid IS NOT NULL)
             OR ((OLD.dispositivo_id IS NULL OR OLD.dispositivo_id = '') AND NEW.dispositivo_id IS NOT NULL))
    )
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden editar correcciones');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_chec_uuid
    AFTER INSERT ON checadas
    WHEN NEW.uuid IS NULL OR NEW.uuid = ''
    BEGIN
        UPDATE checadas SET uuid = lower(hex(randomblob(4))) || '-' || lower(hex(randomblob(2))) || '-4'
            || substr(lower(hex(randomblob(2))), 2) || '-a' || substr(lower(hex(randomblob(2))), 2) || '-'
            || lower(hex(randomblob(6)))
        WHERE id = NEW.id;
    END;

    CREATE TRIGGER IF NOT EXISTS trg_corr_uuid
    AFTER INSERT ON correcciones
    WHEN NEW.uuid IS NULL OR NEW.uuid = ''
    BEGIN
        UPDATE correcciones SET uuid = lower(hex(randomblob(4))) || '-' || lower(hex(randomblob(2))) || '-4'
            || substr(lower(hex(randomblob(2))), 2) || '-a' || substr(lower(hex(randomblob(2))), 2) || '-'
            || lower(hex(randomblob(6)))
        WHERE id = NEW.id;
    END;

    CREATE TRIGGER IF NOT EXISTS trg_acl_uuid
    AFTER INSERT ON aclaraciones
    WHEN NEW.uuid IS NULL OR NEW.uuid = ''
    BEGIN
        UPDATE aclaraciones SET uuid = lower(hex(randomblob(4))) || '-' || lower(hex(randomblob(2))) || '-4'
            || substr(lower(hex(randomblob(2))), 2) || '-a' || substr(lower(hex(randomblob(2))), 2) || '-'
            || lower(hex(randomblob(6)))
        WHERE id = NEW.id;
    END;
    """)
    # Filas anteriores a esta versión: se les asigna uuid (ya con los triggers nuevos).
    for tabla in ("checadas", "correcciones", "aclaraciones"):
        for r in conn.execute(f"SELECT id FROM {tabla} WHERE uuid IS NULL OR uuid = ''").fetchall():
            conn.execute(f"UPDATE {tabla} SET uuid = ? WHERE id = ?", (str(_uuid.uuid4()), r[0]))
    conn.commit()


def cambiar_pin_empleado(numero_empleado, pin):
    """Cambia solo el PIN de un empleado (datos maestros vienen de RRHH). Queda pendiente de subir a la nube."""
    num = str(numero_empleado or "").strip()
    conn = obtener_conexion()
    try:
        ex = conn.execute("SELECT id FROM empleados WHERE numero_empleado = ?", (num,)).fetchone()
        if ex is None:
            raise ValueError("Empleado no encontrado.")
        sal, h, v = _hash_pin(pin)
        conn.execute(
            "UPDATE empleados SET pin_sal=?, pin_hash=?, pin_vueltas=?, pin_pendiente=1 WHERE numero_empleado=?",
            (sal, h, v, num),
        )
        conn.commit()
    finally:
        conn.close()
