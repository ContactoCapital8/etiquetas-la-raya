# -*- coding: utf-8 -*-
"""Base de datos y lógica de Mermas y Uso interno.

Se guarda en movimientos_laraya.db (aparte de sistema_laraya.db para que
actualizar el catálogo de productos nunca borre los registros).
Triggers de SQLite bloquean borrar y editar registros: solo permiten pasar
un movimiento de 'Pendiente' a 'Confirmado' dejando bitácora.
"""
import csv
import os
import sqlite3
from datetime import datetime

from .supervisor import obtener_ruta_datos

DB_MOVIMIENTOS = "movimientos_laraya.db"
TIPO_MERMA = "MERMA"
TIPO_USO_INTERNO = "USO_INTERNO"


def ruta_db():
    return os.path.join(obtener_ruta_datos(), DB_MOVIMIENTOS)


def obtener_conexion():
    conn = sqlite3.connect(ruta_db())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    _inicializar(conn)
    return conn


def _inicializar(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS movimientos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipo TEXT NOT NULL CHECK(tipo IN ('MERMA', 'USO_INTERNO')),
        fecha_hora TEXT NOT NULL,
        sucursal TEXT NOT NULL,
        codigo TEXT NOT NULL,
        nombre_producto TEXT NOT NULL,
        cantidad REAL NOT NULL,
        peso_kg REAL,
        motivo TEXT NOT NULL,
        colaborador TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'Pendiente' CHECK(estado IN ('Pendiente', 'Confirmado')),
        confirmado_por TEXT,
        confirmado_en TEXT,
        sincronizado INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS movimientos_observaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        movimiento_id INTEGER NOT NULL REFERENCES movimientos(id),
        fecha_hora TEXT NOT NULL,
        autor TEXT NOT NULL,
        texto TEXT NOT NULL,
        sincronizado INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS movimientos_bitacora (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        movimiento_id INTEGER NOT NULL REFERENCES movimientos(id),
        fecha_hora TEXT NOT NULL,
        accion TEXT NOT NULL,
        usuario TEXT NOT NULL,
        detalle TEXT
    );

    CREATE TRIGGER IF NOT EXISTS trg_mov_no_delete
    BEFORE DELETE ON movimientos
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden eliminar movimientos');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_mov_no_update
    BEFORE UPDATE ON movimientos
    WHEN NOT (
        OLD.id IS NEW.id
        AND OLD.tipo IS NEW.tipo
        AND OLD.fecha_hora IS NEW.fecha_hora
        AND OLD.sucursal IS NEW.sucursal
        AND OLD.codigo IS NEW.codigo
        AND OLD.nombre_producto IS NEW.nombre_producto
        AND OLD.cantidad IS NEW.cantidad
        AND OLD.peso_kg IS NEW.peso_kg
        AND OLD.motivo IS NEW.motivo
        AND OLD.colaborador IS NEW.colaborador
        AND (
            (OLD.estado = 'Pendiente' AND NEW.estado = 'Confirmado'
             AND NEW.confirmado_por IS NOT NULL AND length(trim(NEW.confirmado_por)) > 0
             AND NEW.confirmado_en IS NOT NULL AND length(trim(NEW.confirmado_en)) > 0)
            OR
            (OLD.estado IS NEW.estado AND OLD.confirmado_por IS NEW.confirmado_por
             AND OLD.confirmado_en IS NEW.confirmado_en AND OLD.sincronizado != NEW.sincronizado)
        )
    )
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden editar movimientos; agrega una observación');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_obs_no_update
    BEFORE UPDATE ON movimientos_observaciones
    WHEN NOT (
        OLD.id IS NEW.id
        AND OLD.movimiento_id IS NEW.movimiento_id
        AND OLD.fecha_hora IS NEW.fecha_hora
        AND OLD.autor IS NEW.autor
        AND OLD.texto IS NEW.texto
        AND OLD.sincronizado != NEW.sincronizado
    )
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden editar observaciones');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_obs_no_delete
    BEFORE DELETE ON movimientos_observaciones
    BEGIN
        SELECT RAISE(ABORT, 'No se pueden eliminar observaciones');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_bit_no_update
    BEFORE UPDATE ON movimientos_bitacora
    BEGIN
        SELECT RAISE(ABORT, 'No se puede editar la bitácora');
    END;

    CREATE TRIGGER IF NOT EXISTS trg_bit_no_delete
    BEFORE DELETE ON movimientos_bitacora
    BEGIN
        SELECT RAISE(ABORT, 'No se puede eliminar la bitácora');
    END;
    """)
    conn.commit()


def obtener_sucursal_actual():
    """Lee la sucursal configurada para esta PC en asistencia_laraya.db (si existe)."""
    try:
        from .asistencia import obtener_config
        suc = obtener_config().get("sucursal_pc", "").strip()
        if suc:
            return suc
    except Exception:
        pass
    return "Sin sucursal"


def registrar_movimiento(tipo, codigo, nombre_producto, cantidad, peso_kg, motivo, colaborador, sucursal=None):
    if tipo not in (TIPO_MERMA, TIPO_USO_INTERNO):
        raise ValueError("Tipo de movimiento no válido.")
    codigo = str(codigo or "").strip()
    nombre_producto = str(nombre_producto or "").strip()
    motivo = str(motivo or "").strip()
    colaborador = str(colaborador or "").strip()
    if not nombre_producto:
        raise ValueError("Selecciona un producto.")
    if not colaborador:
        raise ValueError("Escribe el nombre del colaborador.")
    if not motivo:
        raise ValueError("Escribe el motivo o comentario.")
    try:
        cant = float(str(cantidad).replace(",", "."))
        if cant <= 0:
            raise ValueError
    except Exception:
        raise ValueError("Escribe una cantidad válida mayor a 0.")
    peso = None
    if peso_kg is not None and str(peso_kg).strip() != "":
        try:
            peso = float(str(peso_kg).replace(",", "."))
            if peso < 0:
                raise ValueError
        except Exception:
            raise ValueError("El peso en kg debe ser un número válido.")

    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    suc = (sucursal or obtener_sucursal_actual()).strip() or "Sin sucursal"
    conn = obtener_conexion()
    try:
        cur = conn.execute(
            """INSERT INTO movimientos
               (tipo, fecha_hora, sucursal, codigo, nombre_producto, cantidad, peso_kg, motivo, colaborador, estado)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pendiente')""",
            (tipo, ahora, suc, codigo, nombre_producto, cant, peso, motivo, colaborador),
        )
        mov_id = cur.lastrowid
        conn.commit()
        return mov_id
    finally:
        conn.close()


def agregar_observacion(movimiento_id, autor, texto):
    autor = str(autor or "").strip()
    texto = str(texto or "").strip()
    if not autor:
        raise ValueError("Escribe quién agrega la observación.")
    if not texto:
        raise ValueError("Escribe la observación.")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = obtener_conexion()
    try:
        cur = conn.execute(
            "INSERT INTO movimientos_observaciones (movimiento_id, fecha_hora, autor, texto) VALUES (?, ?, ?, ?)",
            (int(movimiento_id), ahora, autor, texto),
        )
        obs_id = cur.lastrowid
        conn.commit()
        return obs_id
    finally:
        conn.close()


def confirmar_movimientos(ids, supervisor_nombre):
    """Confirma uno o varios movimientos pendientes y deja registro en bitácora."""
    sup = str(supervisor_nombre or "").strip()
    if not sup:
        raise ValueError("Falta el nombre del supervisor.")
    ids_limpios = [int(x) for x in ids]
    if not ids_limpios:
        return 0
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = obtener_conexion()
    confirmados = 0
    try:
        for mid in ids_limpios:
            row = conn.execute("SELECT estado FROM movimientos WHERE id = ?", (mid,)).fetchone()
            if row and row["estado"] == "Pendiente":
                conn.execute(
                    "UPDATE movimientos SET estado = 'Confirmado', confirmado_por = ?, confirmado_en = ? WHERE id = ?",
                    (sup, ahora, mid),
                )
                conn.execute(
                    "INSERT INTO movimientos_bitacora (movimiento_id, fecha_hora, accion, usuario, detalle) VALUES (?, ?, 'CONFIRMADO', ?, 'Movimiento confirmado en revisión')",
                    (mid, ahora, sup),
                )
                confirmados += 1
        conn.commit()
        return confirmados
    finally:
        conn.close()


def listar_movimientos(tipo, fecha_desde="", fecha_hasta="", estado="Todos"):
    conn = obtener_conexion()
    try:
        sql = """
        SELECT m.*,
               (SELECT COUNT(*) FROM movimientos_observaciones o WHERE o.movimiento_id = m.id) AS num_obs
        FROM movimientos m
        WHERE m.tipo = ?
        """
        params = [tipo]
        if fecha_desde and fecha_desde.strip():
            sql += " AND substr(m.fecha_hora, 1, 10) >= ?"
            params.append(fecha_desde.strip())
        if fecha_hasta and fecha_hasta.strip():
            sql += " AND substr(m.fecha_hora, 1, 10) <= ?"
            params.append(fecha_hasta.strip())
        if estado and estado != "Todos":
            sql += " AND m.estado = ?"
            params.append(estado)
        sql += " ORDER BY m.id DESC"
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def listar_observaciones(movimiento_id):
    conn = obtener_conexion()
    try:
        obs = [dict(r) for r in conn.execute(
            "SELECT * FROM movimientos_observaciones WHERE movimiento_id = ? ORDER BY id ASC",
            (int(movimiento_id),),
        ).fetchall()]
        bit = [dict(r) for r in conn.execute(
            "SELECT * FROM movimientos_bitacora WHERE movimiento_id = ? ORDER BY id ASC",
            (int(movimiento_id),),
        ).fetchall()]
        return obs, bit
    finally:
        conn.close()


def exportar_csv(ruta_archivo, filas):
    campos = [
        "id", "tipo", "fecha_hora", "sucursal", "codigo", "nombre_producto",
        "cantidad", "peso_kg", "motivo", "colaborador", "estado",
        "confirmado_por", "confirmado_en", "num_obs",
    ]
    with open(ruta_archivo, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        for r in filas:
            w.writerow(r)
