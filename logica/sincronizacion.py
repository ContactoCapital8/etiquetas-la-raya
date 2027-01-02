# -*- coding: utf-8 -*-
"""Sincronización con la nube (Supabase laraya-asistencia).

- Sube checadas, correcciones y aclaraciones pendientes (sincronizado = 0).
- Sube mermas y uso interno, con sus confirmaciones y observaciones.
- Sube los PIN cambiados en esta PC (solo el hash).
- Descarga empleados de la sucursal de esta PC y los turnos (RRHH es el maestro).
- Envía un aviso de conexión ("ping") para el panel «Asistencia en vivo».
- Solo usa la biblioteca estándar (urllib) y la llave publicable de nube.json.
- Trabaja en un hilo aparte: si no hay internet no marca error en pantalla,
  deja los registros pendientes y vuelve a intentar cada 30 s.
"""
import json
import os
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime

from .supervisor import obtener_ruta_datos

INTERVALO_SEG = 30
REFRESCO_EMPLEADOS_SEG = 300
TIEMPO_ESPERA = 8
CLAVES_SUCURSAL = [f"T{i:02d}" for i in range(1, 13)] + ["B01"]

_estado = {
    "estado": "iniciando",   # iniciando | conectada | sin_internet | sin_configurar | sin_sucursal
    "pendientes": 0,
    "ultimo_ok": None,
    "detalle": "",
}
_lock = threading.Lock()
_despertar = threading.Event()
_hilo = None
_ultimo_refresco = 0.0


# ------------------------------------------------------------------ utilidades
def _ruta_nube_json():
    candidatos = []
    if getattr(sys, "frozen", False):
        candidatos.append(os.path.join(os.path.dirname(sys.executable), "nube.json"))
        if hasattr(sys, "_MEIPASS"):
            candidatos.append(os.path.join(sys._MEIPASS, "nube.json"))
    candidatos.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nube.json"))
    for c in candidatos:
        if os.path.exists(c):
            return c
    return None


def leer_config_nube():
    ruta = _ruta_nube_json()
    if not ruta:
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            d = json.load(f)
        url = str(d.get("url", "")).rstrip("/")
        key = str(d.get("publishable_key", "")).strip()
        if url.startswith("https://") and key:
            return {"url": url, "key": key}
    except Exception:
        pass
    return None


def _db():
    from . import asistencia as asi
    conn = asi.obtener_conexion()
    return conn


def _config(conn, clave, defecto=""):
    r = conn.execute("SELECT valor FROM config_asistencia WHERE clave = ?", (clave,)).fetchone()
    return r[0] if r else defecto


def _guardar_config(conn, clave, valor):
    conn.execute(
        "INSERT INTO config_asistencia (clave, valor) VALUES (?, ?) "
        "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
        (clave, str(valor)),
    )


def dispositivo_id():
    conn = _db()
    try:
        d = _config(conn, "dispositivo_id")
        if not d:
            d = str(uuid.uuid4())
            _guardar_config(conn, "dispositivo_id", d)
            conn.commit()
        return d
    finally:
        conn.close()


def sucursal_clave():
    conn = _db()
    try:
        return _config(conn, "sucursal_clave").strip().upper()
    finally:
        conn.close()


def guardar_sucursal_clave(clave):
    clave = str(clave or "").strip().upper()
    if clave and clave not in CLAVES_SUCURSAL:
        raise ValueError("Elige una clave de sucursal de T01 a T12 o B01.")
    conn = _db()
    try:
        _guardar_config(conn, "sucursal_clave", clave)
        conn.commit()
    finally:
        conn.close()
    sincronizar_pronto()


def empleados_desde_nube():
    """True si la última descarga trajo empleados de RRHH (entonces la pantalla local es de solo lectura)."""
    conn = _db()
    try:
        return _config(conn, "empleados_desde_nube") == "1"
    finally:
        conn.close()


def _iso_local(texto):
    """'AAAA-MM-DD HH:MM:SS' local -> ISO con zona horaria de esta PC."""
    t = str(texto or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(t[:19], fmt).astimezone().isoformat()
        except ValueError:
            continue
    return datetime.now().astimezone().isoformat()


def _fecha_iso(texto):
    return str(texto or "")[:10]


# ------------------------------------------------------------------ HTTP
class ErrorNube(Exception):
    def __init__(self, mensaje, sin_internet=False, codigo=None):
        super().__init__(mensaje)
        self.sin_internet = sin_internet
        self.codigo = codigo


def _peticion(cfg, metodo, ruta, cuerpo=None, prefer=None, token=None):
    url = cfg["url"] + ruta
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    req = urllib.request.Request(url, data=datos, method=metodo)
    req.add_header("apikey", cfg["key"])
    req.add_header("Authorization", "Bearer " + (token or cfg["key"]))
    req.add_header("Content-Type", "application/json")
    if prefer:
        req.add_header("Prefer", prefer)
    try:
        with urllib.request.urlopen(req, timeout=TIEMPO_ESPERA) as r:
            txt = r.read().decode("utf-8")
            return json.loads(txt) if txt.strip() else None
    except urllib.error.HTTPError as e:
        try:
            detalle = e.read().decode("utf-8")[:300]
        except Exception:
            detalle = ""
        raise ErrorNube(f"HTTP {e.code}: {detalle}", codigo=e.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErrorNube(f"Sin conexión: {e}", sin_internet=True) from None


def _q(v):
    return urllib.parse.quote(str(v), safe="")


# ------------------------------------------------------------------ subida
def _asegurar_uuids(conn):
    disp = dispositivo_id()
    for tabla in ("checadas", "correcciones", "aclaraciones"):
        filas = conn.execute(f"SELECT id FROM {tabla} WHERE uuid IS NULL OR uuid = ''").fetchall()
        for f in filas:
            conn.execute(f"UPDATE {tabla} SET uuid = ? WHERE id = ?", (str(uuid.uuid4()), f[0]))
        conn.execute(
            f"UPDATE {tabla} SET dispositivo_id = ? WHERE dispositivo_id IS NULL OR dispositivo_id = ''", (disp,)
        )
    conn.commit()


def _subir_pendientes(cfg, conn, clave):
    enviados = 0
    errores = []
    _asegurar_uuids(conn)

    # Checadas
    for r in conn.execute("SELECT * FROM checadas WHERE sincronizado = 0 ORDER BY id").fetchall():
        r = dict(r)
        cuerpo = {
            "id": r["uuid"],
            "dispositivo_id": r["dispositivo_id"],
            "numero_empleado": r["numero_empleado"],
            "nombre_empleado": r["nombre_empleado"],
            "sucursal_clave": clave,
            "fecha_hora": _iso_local(r["fecha_hora"]),
            "fecha": _fecha_iso(r["fecha"]),
            "hora": r["hora"],
            "tipo": r["tipo"],
            "metodo": r["metodo"],
            "es_alternativo": bool(r["es_alternativo"]),
            "motivo_alternativo": r["motivo_alternativo"] or None,
            "registrado_por": r["registrado_por"] or None,
            "hash_anterior": r["hash_anterior"],
            "hash_registro": r["hash_registro"],
        }
        try:
            _peticion(cfg, "POST", "/rest/v1/checadas?on_conflict=id", cuerpo,
                      prefer="resolution=ignore-duplicates,return=minimal")
            conn.execute("UPDATE checadas SET sincronizado = 1 WHERE id = ?", (r["id"],))
            conn.commit()
            enviados += 1
        except ErrorNube as e:
            if e.sin_internet:
                raise
            errores.append(f"checada {r['id']}: {e}")

    # Correcciones: se quedan solo en esta PC. Desde el endurecimiento de la nube
    # solo RRHH puede registrar correcciones allá, así que no se suben.

    # Aclaraciones: si ya existe en la nube se actualiza su estado/respuesta.
    for r in conn.execute("SELECT * FROM aclaraciones WHERE sincronizado = 0 ORDER BY id").fetchall():
        r = dict(r)
        ch_uuid = None
        if r["checada_id"]:
            c = conn.execute("SELECT uuid FROM checadas WHERE id = ?", (r["checada_id"],)).fetchone()
            ch_uuid = c[0] if c else None
        cuerpo = {
            "id": r["uuid"],
            "fecha_hora": _iso_local(r["fecha_hora"]),
            "numero_empleado": r["numero_empleado"],
            "nombre_empleado": r["nombre_empleado"],
            "fecha_afectada": _fecha_iso(r["fecha_afectada"]),
            "checada_id": ch_uuid,
            "mensaje": r["mensaje"],
            "estado": r["estado"],
            "respuesta": r["respuesta"],
            "respondido_por": r["respondido_por"],
            "respondido_en": _iso_local(r["respondido_en"]) if r["respondido_en"] else None,
        }
        try:
            _peticion(cfg, "POST", "/rest/v1/aclaraciones?on_conflict=id", cuerpo,
                      prefer="resolution=ignore-duplicates,return=minimal")
            conn.execute("UPDATE aclaraciones SET sincronizado = 1 WHERE id = ?", (r["id"],))
            conn.commit()
            enviados += 1
        except ErrorNube as e:
            if e.sin_internet:
                raise
            errores.append(f"aclaración {r['id']}: {e}")
    return enviados, errores


def _subir_pines(cfg, conn):
    errores = []
    filas = conn.execute(
        "SELECT numero_empleado, pin_sal, pin_hash, pin_vueltas FROM empleados WHERE pin_pendiente = 1"
    ).fetchall()
    for f in filas:
        cuerpo = {"pin_sal": f["pin_sal"], "pin_hash": f["pin_hash"], "pin_vueltas": int(f["pin_vueltas"])}
        try:
            try:
                res = _peticion(cfg, "POST", "/rest/v1/rpc/cambiar_pin_tienda", {
                    "p_dispositivo": dispositivo_id(),
                    "p_numero_empleado": f["numero_empleado"],
                    "p_pin_sal": f["pin_sal"],
                    "p_pin_hash": f["pin_hash"],
                    "p_pin_vueltas": int(f["pin_vueltas"]),
                })
            except ErrorNube as e:
                if e.sin_internet or e.codigo not in (401, 403, 404):
                    raise
                # 404: la nube aún no tiene la función. 401/403: el equipo aún no está
                # aprobado. En ambos casos se intenta la forma anterior, que solo
                # funciona mientras la nube siga compatible con v1.0.6.
                res = _peticion(
                    cfg, "PATCH", f"/rest/v1/empleados?numero_empleado=eq.{_q(f['numero_empleado'])}", cuerpo,
                    prefer="return=representation",
                )
            if res:
                conn.execute("UPDATE empleados SET pin_pendiente = 0 WHERE numero_empleado = ?", (f["numero_empleado"],))
                conn.commit()
            else:
                errores.append(f"PIN {f['numero_empleado']}: el empleado no está en la nube")
        except ErrorNube as e:
            if e.sin_internet:
                raise
            errores.append(f"PIN {f['numero_empleado']}: {e}")
    return errores


# ------------------------------------------------------------------ bajada
def _bajar_catalogos(cfg, conn, clave):
    turnos = _peticion(cfg, "GET", "/rest/v1/turnos?select=*&order=id") or []
    sucs = _peticion(cfg, "GET", "/rest/v1/sucursales?select=clave,nombre") or []
    nombres = {s["clave"]: s["nombre"] for s in sucs}
    emps = _peticion(
        cfg, "GET",
        "/rest/v1/empleados?select=numero_empleado,nombre,puesto,sucursal_clave,turno_id,activo&order=numero_empleado",
    ) or []

    mapa_turnos = {}
    for t in turnos:
        nombre = str(t["nombre"])
        vals = (
            str(t["hora_entrada"])[:5], str(t["hora_salida"])[:5], int(t.get("minutos_comida") or 60),
            t.get("dias") or "", int(bool(t.get("activo", True))),
        )
        ex = conn.execute("SELECT id FROM turnos WHERE id_nube = ?", (t["id"],)).fetchone()
        if ex is None:
            ex = conn.execute("SELECT id FROM turnos WHERE nombre = ?", (nombre,)).fetchone()
        if ex is None:
            cur = conn.execute(
                "INSERT INTO turnos (nombre, hora_entrada, hora_salida, minutos_comida, dias, activo, id_nube) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)", (nombre, *vals, t["id"]))
            local_id = cur.lastrowid
        else:
            local_id = ex[0]
            try:
                conn.execute(
                    "UPDATE turnos SET nombre=?, hora_entrada=?, hora_salida=?, minutos_comida=?, dias=?, activo=?, id_nube=? WHERE id=?",
                    (nombre, *vals, t["id"], local_id))
            except sqlite3.IntegrityError:
                pass
        mapa_turnos[t["id"]] = local_id

    if emps:
        _guardar_config(conn, "empleados_desde_nube", "1")
    for e in emps:
        num = str(e["numero_empleado"])
        turno_local = mapa_turnos.get(e.get("turno_id"))
        suc_nombre = nombres.get(e.get("sucursal_clave"), e.get("sucursal_clave") or "")
        activo = int(bool(e.get("activo", True)))
        ex = conn.execute("SELECT id, pin_pendiente, pin_hash FROM empleados WHERE numero_empleado = ?", (num,)).fetchone()
        if ex is None:
            conn.execute(
                """INSERT INTO empleados (numero_empleado, nombre, curp, puesto, sucursal, turno_id,
                       pin_sal, pin_hash, pin_vueltas, activo, fecha_alta, fecha_baja, sincronizado, desde_nube)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1)""",
                (num, e["nombre"], "SINCURP-" + num, e.get("puesto") or "", suc_nombre, turno_local,
                 e.get("pin_sal") or "", e.get("pin_hash") or "", int(e.get("pin_vueltas") or 200000),
                 activo, str(e.get("fecha_alta") or "")[:10], e.get("fecha_baja")),
            )
        else:
            conn.execute(
                """UPDATE empleados SET nombre=?, puesto=?, sucursal=?, turno_id=?, activo=?, desde_nube=1
                   WHERE numero_empleado=?""",
                (e["nombre"], e.get("puesto") or "", suc_nombre, turno_local, activo, num),
            )
            # El PIN de la nube solo se copia si aquí no hay un cambio pendiente de subir.
            if not ex["pin_pendiente"] and e.get("pin_hash"):
                conn.execute(
                    "UPDATE empleados SET pin_sal=?, pin_hash=?, pin_vueltas=? WHERE numero_empleado=?",
                    (e.get("pin_sal") or "", e["pin_hash"], int(e.get("pin_vueltas") or 200000), num),
                )
    conn.commit()  # libera la base antes de abrir otra conexión para leer el equipo
    _bajar_pines(cfg, conn, clave)
    conn.commit()
    return len(emps)


def _bajar_pines(cfg, conn, clave):
    """Trae los hash de PIN de la sucursal. Usa la función protegida; si la nube aún no la tiene, la forma anterior."""
    try:
        try:
            pines = _peticion(cfg, "POST", "/rest/v1/rpc/pines_todos", {
                "p_dispositivo": dispositivo_id(),
            }) or []
        except ErrorNube as e:
            if e.sin_internet or e.codigo != 404:
                raise
            pines = _peticion(cfg, "POST", "/rest/v1/rpc/pines_sucursal", {
                "p_clave": clave, "p_dispositivo": dispositivo_id(),
            }) or []
    except ErrorNube as e:
        if e.sin_internet:
            raise
        if e.codigo != 404:
            return
        try:
            pines = _peticion(
                cfg, "GET",
                f"/rest/v1/empleados?select=numero_empleado,pin_sal,pin_hash,pin_vueltas&sucursal_clave=eq.{_q(clave)}",
            ) or []
        except ErrorNube as e2:
            if e2.sin_internet:
                raise
            return
    for p in pines:
        ex = conn.execute("SELECT pin_pendiente FROM empleados WHERE numero_empleado = ?", (str(p["numero_empleado"]),)).fetchone()
        if ex is None or ex["pin_pendiente"] or not p.get("pin_hash"):
            continue
        conn.execute(
            "UPDATE empleados SET pin_sal=?, pin_hash=?, pin_vueltas=? WHERE numero_empleado=?",
            (p.get("pin_sal") or "", p["pin_hash"], int(p.get("pin_vueltas") or 200000), str(p["numero_empleado"])),
        )
        if "pin_temporal" in p:
            conn.execute(
                "UPDATE empleados SET pin_temporal=? WHERE numero_empleado=?",
                (1 if p.get("pin_temporal") else 0, str(p["numero_empleado"])),
            )


def _ping(cfg, clave):
    """Avisa conexión y pide registro. Devuelve 'aprobado', 'pendiente' o None si la nube aún no controla equipos."""
    try:
        return _peticion(cfg, "POST", "/rest/v1/rpc/solicitar_registro_equipo", {
            "p_dispositivo": dispositivo_id(),
            "p_clave": clave,
        })
    except ErrorNube as e:
        if e.sin_internet or e.codigo != 404:
            raise
    _peticion(cfg, "POST", "/rest/v1/dispositivos?on_conflict=dispositivo_id", {
        "dispositivo_id": dispositivo_id(),
        "sucursal_clave": clave,
        "visto_en": datetime.now().astimezone().isoformat(),
    }, prefer="resolution=merge-duplicates,return=minimal")


# ------------------------------------------------------------------ ciclo

MENSAJES_PIN = {
    "ok": "Tu PIN se cambió. Usa el PIN nuevo la próxima vez que registres tu asistencia.",
    "pin_actual_incorrecto": "El PIN actual no es correcto. Revísalo e inténtalo otra vez.",
    "pin_nuevo_invalido": "El PIN nuevo debe tener 6 números.",
    "pin_igual": "El PIN nuevo debe ser diferente al PIN actual.",
    "pin_en_uso": "Ese PIN nuevo ya lo usa otra persona. Elige otro.",
    "equipo_no_aprobado": "Este equipo todavía no está aprobado. Pide a Recursos Humanos que lo apruebe.",
    "no_encontrado": "No encontramos ese número de empleado.",
}


def cambiar_pin_propio(numero_empleado, pin_actual, pin_nuevo):
    """Cambia el PIN en la nube solo si el PIN actual es correcto. Necesita internet."""
    cfg = leer_config_nube()
    if not cfg:
        raise ErrorNube("Falta la configuración de la nube.")
    try:
        codigo = _peticion(cfg, "POST", "/rest/v1/rpc/cambiar_pin_propio", {
            "p_dispositivo": dispositivo_id(),
            "p_numero_empleado": str(numero_empleado).strip(),
            "p_pin_actual": str(pin_actual).strip(),
            "p_pin_nuevo": str(pin_nuevo).strip(),
        })
    except ErrorNube as e:
        if e.sin_internet:
            raise ErrorNube("Para cambiar tu PIN necesitas internet. Conéctate e inténtalo otra vez.", sin_internet=True) from None
        raise
    return str(codigo or "")


def _db_movimientos():
    """Abre movimientos_laraya.db y prepara las tablas de envío a la nube.
    No modifica los registros: los identificadores de envío van en tablas aparte,
    porque los movimientos no se pueden editar.
    """
    from . import movimientos as mov
    conn = mov.obtener_conexion()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS movimientos_sync (
        movimiento_id INTEGER PRIMARY KEY,
        uuid TEXT NOT NULL UNIQUE,
        dispositivo_id TEXT NOT NULL,
        subido INTEGER NOT NULL DEFAULT 0,
        confirmacion_uuid TEXT,
        confirmacion_subida INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS observaciones_sync (
        observacion_id INTEGER PRIMARY KEY,
        uuid TEXT NOT NULL UNIQUE,
        subido INTEGER NOT NULL DEFAULT 0
    );
    """)
    return conn


def _preparar_sync_movimientos(conn):
    """Asigna un identificador estable a cada registro existente o nuevo (carga inicial incluida)."""
    disp = dispositivo_id()
    for f in conn.execute("SELECT id FROM movimientos WHERE id NOT IN (SELECT movimiento_id FROM movimientos_sync)").fetchall():
        conn.execute(
            "INSERT INTO movimientos_sync (movimiento_id, uuid, dispositivo_id) VALUES (?, ?, ?)",
            (f[0], str(uuid.uuid4()), disp),
        )
    for f in conn.execute(
        "SELECT id FROM movimientos_observaciones WHERE id NOT IN (SELECT observacion_id FROM observaciones_sync)"
    ).fetchall():
        conn.execute(
            "INSERT INTO observaciones_sync (observacion_id, uuid) VALUES (?, ?)",
            (f[0], str(uuid.uuid4())),
        )
    for f in conn.execute("SELECT movimiento_id FROM movimientos_sync WHERE confirmacion_uuid IS NULL").fetchall():
        conn.execute("UPDATE movimientos_sync SET confirmacion_uuid = ? WHERE movimiento_id = ?",
                     (str(uuid.uuid4()), f[0]))
    conn.commit()


def _subir_movimientos(cfg, clave):
    """Sube mermas y uso interno, y después confirmaciones y observaciones nuevas.
    Devuelve errores que no son de conexión. Si no hay internet, lanza ErrorNube.
    """
    errores = []
    conn = _db_movimientos()
    try:
        _preparar_sync_movimientos(conn)
        filas = conn.execute(
            """SELECT m.*, s.uuid, s.dispositivo_id
               FROM movimientos m JOIN movimientos_sync s ON s.movimiento_id = m.id
               WHERE s.subido = 0 ORDER BY m.id"""
        ).fetchall()
        for r in filas:
            r = dict(r)
            confirmado = r["estado"] == "Confirmado"
            cuerpo = {
                "id": r["uuid"],
                "dispositivo_id": r["dispositivo_id"],
                "tipo": r["tipo"],
                "sucursal_clave": clave,
                "sucursal": r["sucursal"],
                "codigo": r["codigo"],
                "nombre_producto": r["nombre_producto"],
                "cantidad": r["cantidad"],
                "peso_kg": r["peso_kg"],
                "motivo": r["motivo"] or "",
                "colaborador": r["colaborador"],
                "fecha_hora": _iso_local(r["fecha_hora"]),
                "estado": "Confirmado" if confirmado else "Pendiente",
                "confirmado_por": r["confirmado_por"] if confirmado else None,
                "confirmado_en": _iso_local(r["confirmado_en"]) if confirmado and r["confirmado_en"] else None,
            }
            try:
                _peticion(cfg, "POST", "/rest/v1/movimientos_tienda?on_conflict=id", cuerpo,
                          prefer="resolution=ignore-duplicates,return=minimal")
            except ErrorNube as e:
                if e.sin_internet:
                    raise
                if e.codigo == 404:
                    return errores
                errores.append(f"movimiento {r['id']}: {e}")
                continue
            if confirmado:
                conn.execute(
                    "UPDATE movimientos_sync SET subido = 1, confirmacion_subida = 1 WHERE movimiento_id = ?",
                    (r["id"],),
                )
            else:
                conn.execute("UPDATE movimientos_sync SET subido = 1 WHERE movimiento_id = ?", (r["id"],))
            conn.commit()

        # Confirmaciones hechas después de subir el registro: se agregan como evento.
        confs = conn.execute(
            """SELECT m.id, m.confirmado_por, m.confirmado_en, s.uuid, s.dispositivo_id, s.confirmacion_uuid
               FROM movimientos m JOIN movimientos_sync s ON s.movimiento_id = m.id
               WHERE s.subido = 1 AND s.confirmacion_subida = 0 AND m.estado = 'Confirmado'
               ORDER BY m.id"""
        ).fetchall()
        for r in confs:
            r = dict(r)
            cuerpo = {
                "id": r["confirmacion_uuid"],
                "dispositivo_id": r["dispositivo_id"],
                "movimiento_id": r["uuid"],
                "sucursal_clave": clave,
                "tipo_evento": "CONFIRMACION",
                "fecha_hora": _iso_local(r["confirmado_en"]),
                "autor": r["confirmado_por"] or "Supervisor",
                "texto": None,
            }
            try:
                _peticion(cfg, "POST", "/rest/v1/movimientos_tienda_eventos?on_conflict=id", cuerpo,
                          prefer="resolution=ignore-duplicates,return=minimal")
            except ErrorNube as e:
                if e.sin_internet:
                    raise
                if e.codigo == 404:
                    return errores
                errores.append(f"confirmacion {r['id']}: {e}")
                continue
            conn.execute("UPDATE movimientos_sync SET confirmacion_subida = 1 WHERE movimiento_id = ?", (r["id"],))
            conn.commit()

        obs = conn.execute(
            """SELECT o.id, o.fecha_hora, o.autor, o.texto, os.uuid,
                      s.uuid AS mov_uuid, s.dispositivo_id
               FROM movimientos_observaciones o
               JOIN observaciones_sync os ON os.observacion_id = o.id
               JOIN movimientos_sync s ON s.movimiento_id = o.movimiento_id
               WHERE os.subido = 0 AND s.subido = 1
               ORDER BY o.id"""
        ).fetchall()
        for r in obs:
            r = dict(r)
            cuerpo = {
                "id": r["uuid"],
                "dispositivo_id": r["dispositivo_id"],
                "movimiento_id": r["mov_uuid"],
                "sucursal_clave": clave,
                "tipo_evento": "OBSERVACION",
                "fecha_hora": _iso_local(r["fecha_hora"]),
                "autor": r["autor"],
                "texto": r["texto"],
            }
            try:
                _peticion(cfg, "POST", "/rest/v1/movimientos_tienda_eventos?on_conflict=id", cuerpo,
                          prefer="resolution=ignore-duplicates,return=minimal")
            except ErrorNube as e:
                if e.sin_internet:
                    raise
                if e.codigo == 404:
                    return errores
                errores.append(f"observacion {r['id']}: {e}")
                continue
            conn.execute("UPDATE observaciones_sync SET subido = 1 WHERE observacion_id = ?", (r["id"],))
            conn.commit()
    finally:
        conn.close()
    return errores


def _pendientes_movimientos():
    conn = _db_movimientos()
    try:
        _preparar_sync_movimientos(conn)
        n = conn.execute("SELECT COUNT(*) FROM movimientos_sync WHERE subido = 0").fetchone()[0]
        n += conn.execute(
            """SELECT COUNT(*) FROM movimientos m JOIN movimientos_sync s ON s.movimiento_id = m.id
               WHERE s.subido = 1 AND s.confirmacion_subida = 0 AND m.estado = 'Confirmado'"""
        ).fetchone()[0]
        n += conn.execute("SELECT COUNT(*) FROM observaciones_sync WHERE subido = 0").fetchone()[0]
        return n
    finally:
        conn.close()


def contar_pendientes(conn=None):
    propio = conn is None
    if propio:
        conn = _db()
    try:
        n = 0
        for t in ("checadas", "aclaraciones"):
            n += conn.execute(f"SELECT COUNT(*) FROM {t} WHERE sincronizado = 0").fetchone()[0]
        n += conn.execute("SELECT COUNT(*) FROM empleados WHERE pin_pendiente = 1").fetchone()[0]
    finally:
        if propio:
            conn.close()
    try:
        n += _pendientes_movimientos()
    except Exception:
        pass
    return n


def _poner_estado(**kw):
    with _lock:
        _estado.update(kw)


def sincronizar_una_vez(forzar_descarga=False):
    """Un ciclo completo. Nunca lanza excepciones."""
    global _ultimo_refresco
    cfg = leer_config_nube()
    if not cfg:
        _poner_estado(estado="sin_configurar", pendientes=contar_pendientes(), detalle="Falta nube.json")
        return dict(_estado)
    clave = sucursal_clave()
    conn = _db()
    try:
        if not clave:
            _poner_estado(estado="sin_sucursal", pendientes=contar_pendientes(), detalle="Falta elegir la sucursal")
            return dict(_estado)
        errores = []
        try:
            registro = _ping(cfg, clave)
            _, err = _subir_pendientes(cfg, conn, clave)
            errores += err
            errores += _subir_pines(cfg, conn)
            errores += _subir_movimientos(cfg, clave)
            if forzar_descarga or time.time() - _ultimo_refresco >= REFRESCO_EMPLEADOS_SEG:
                _bajar_catalogos(cfg, conn, clave)
                _ultimo_refresco = time.time()
            if registro == "pendiente":
                _poner_estado(estado="pendiente_aprobacion", ultimo_ok=time.time(), detalle="; ".join(errores)[:300])
            else:
                _poner_estado(estado="conectada", ultimo_ok=time.time(), detalle="; ".join(errores)[:300])
        except ErrorNube as e:
            if e.sin_internet:
                _poner_estado(estado="sin_internet", detalle=str(e)[:200])
            else:
                _poner_estado(estado="conectada", detalle=str(e)[:300])
        except Exception as e:  # nunca tumbar el programa
            _poner_estado(detalle=f"{type(e).__name__}: {e}"[:300])
        _poner_estado(pendientes=contar_pendientes(conn))
    finally:
        conn.close()
    with _lock:
        return dict(_estado)


def estado():
    with _lock:
        d = dict(_estado)
    try:
        d["pendientes"] = contar_pendientes()
    except Exception:
        pass
    return d


def texto_estado():
    d = estado()
    e = d["estado"]
    p = d["pendientes"]
    if e == "sin_configurar":
        return "Nube: sin configurar"
    if e == "sin_sucursal":
        return "Nube: falta sucursal"
    if e == "iniciando":
        base = "Nube: conectando..."
    elif e == "sin_internet":
        base = "Nube: sin internet"
    elif e == "pendiente_aprobacion":
        base = "Nube: equipo pendiente de aprobación"
    else:
        base = "Nube: conectada"
    if p:
        base += f" · {p} pendiente" + ("s" if p != 1 else "")
    return base


def sincronizar_pronto():
    _despertar.set()


def _bucle():
    while True:
        try:
            sincronizar_una_vez()
        except Exception:
            pass
        _despertar.wait(INTERVALO_SEG)
        _despertar.clear()


def iniciar():
    """Arranca el hilo de sincronización (una sola vez)."""
    global _hilo
    if _hilo and _hilo.is_alive():
        return
    _hilo = threading.Thread(target=_bucle, name="sincronizacion-nube", daemon=True)
    _hilo.start()
