# -*- coding: utf-8 -*-
"""LA RAYA · Asistencia en vivo.

Panel de RRHH: muestra las checadas de todas las sucursales casi en tiempo real.
- Inicia sesión con un usuario de Supabase Auth (correo y contraseña).
- Consulta la nube cada 5 segundos por HTTPS (REST), solo con la biblioteca estándar.
- Exporta el día a Excel (.xlsx) si openpyxl está disponible; si no, a CSV.
"""
import csv
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import customtkinter as ctk
from PIL import Image

if not getattr(sys, "frozen", False):
    _aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(os.path.dirname(_aqui), "6.- NUEVO PROGRAMA DE ETIQUETAS (COPIA 01)", "comun"))
    sys.path.insert(0, os.path.join(os.path.dirname(_aqui), "comun"))
    sys.path.insert(0, _aqui)
from recordar_sesion import RecordarSesion
from tkinter import filedialog, messagebox

APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    RECURSOS = sys._MEIPASS
else:
    RECURSOS = APP_DIR

CREMA = "#F7F1E3"
TARJETA = "#FFFDF8"
BORDE = "#E3D6BC"
VERDE = "#146C2E"
VERDE_OSCURO = "#0E5222"
TEXTO = "#1F2A1C"
TEXTO_SUAVE = "#4A5546"
NARANJA = "#E07B1F"
AZUL = "#1F5FBF"
ROJO = "#C62828"
FILA = "#FFF9EE"

VERSION = "1.0.3"
INTERVALO_SEG = 5
GRACIA_MIN = 10            # tolerancia para retardo
FALTA_DESPUES_MIN = 60     # falta si no hay entrada después de estos minutos
DIAS = ["Lun", "Mar", "Mie", "Jue", "Vie", "Sab", "Dom"]
ETIQUETA_TIPO = {
    "ENTRADA": ("Entrada", VERDE),
    "SALIDA_COMIDA": ("Salida a comida", NARANJA),
    "REGRESO_COMIDA": ("Regreso", AZUL),
    "SALIDA": ("Salida", ROJO),
}
try:
    from zoneinfo import ZoneInfo
    ZONA = ZoneInfo("America/Mazatlan")
except Exception:
    ZONA = None


def F(tam, negrita=False):
    return ctk.CTkFont(family="Segoe UI", size=tam, weight="bold" if negrita else "normal")


def leer_config():
    ruta = os.path.join(APP_DIR, "nube.json")
    if not os.path.exists(ruta):
        ruta = os.path.join(RECURSOS, "nube.json")
    with open(ruta, "r", encoding="utf-8") as f:
        d = json.load(f)
    return d["url"].rstrip("/"), d["publishable_key"]


def _http(metodo, url, key, token=None, cuerpo=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    req = urllib.request.Request(url, data=datos, method=metodo)
    req.add_header("apikey", key)
    req.add_header("Authorization", "Bearer " + (token or key))
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            txt = r.read().decode("utf-8")
            return json.loads(txt) if txt.strip() else None
    except urllib.error.HTTPError as e:
        try:
            detalle = json.loads(e.read().decode("utf-8"))
        except Exception:
            detalle = {}
        msg = detalle.get("msg") or detalle.get("error_description") or detalle.get("message") or f"Error {e.code}"
        raise RuntimeError(msg) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ConnectionError("Sin conexión con la nube.") from None


def iniciar_sesion(correo, clave):
    url, key = leer_config()
    r = _http("POST", url + "/auth/v1/token?grant_type=password", key, cuerpo={"email": correo, "password": clave})
    return r["access_token"], r.get("refresh_token")


def _local(iso):
    dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZONA) if ZONA else dt.astimezone()


def hora_12(dt):
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} " + ("a. m." if dt.hour < 12 else "p. m.")


def _minutos(hhmm):
    p = str(hhmm).split(":")
    return int(p[0]) * 60 + int(p[1])


class Nube:
    def __init__(self, token):
        self.token = token
        self.url, self.key = leer_config()

    def get(self, ruta):
        return _http("GET", self.url + "/rest/v1/" + ruta, self.key, token=self.token) or []

    def equipos(self):
        return self.get("dispositivos?select=dispositivo_id,sucursal_clave,nombre,aprobado,visto_en,solicitado_en&order=aprobado,sucursal_clave")

    def aprobar_equipo(self, dispositivo_id, aprobado):
        url = self.url + "/rest/v1/dispositivos?dispositivo_id=eq." + urllib.parse.quote(str(dispositivo_id), safe="")
        datos = json.dumps({"aprobado": bool(aprobado)}).encode("utf-8")
        req = urllib.request.Request(url, data=datos, method="PATCH")
        req.add_header("apikey", self.key)
        req.add_header("Authorization", "Bearer " + self.token)
        req.add_header("Content-Type", "application/json")
        req.add_header("Prefer", "return=representation")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                txt = r.read().decode("utf-8")
                return json.loads(txt) if txt.strip() else []
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"No se pudo guardar ({e.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise ConnectionError("Sin conexión con la nube.") from None

    def datos(self):
        hoy = datetime.now(ZONA) if ZONA else datetime.now()
        fecha = hoy.strftime("%Y-%m-%d")
        return {
            "fecha": fecha,
            "ahora": hoy,
            "sucursales": self.get("sucursales?select=clave,nombre,tipo,activa&order=clave"),
            "turnos": self.get("turnos?select=*"),
            "empleados": self.get("empleados?select=numero_empleado,nombre,sucursal_clave,turno_id,activo"),
            "checadas": self.get(f"checadas?select=*&fecha=eq.{fecha}&order=fecha_hora.desc"),
            "dispositivos": self.get("dispositivos?select=dispositivo_id,sucursal_clave,visto_en"),
        }


def _orden(c):
    return (c["fecha_hora"], c.get("recibido_en") or "")


def calcular(d):
    """Calcula feed, tarjetas y cuadrícula de sucursales."""
    sucs = d["sucursales"]
    nombre_suc = {s["clave"]: s["nombre"] for s in sucs}
    turnos = {t["id"]: t for t in d["turnos"]}
    emps = [e for e in d["empleados"] if e.get("activo")]
    ahora = d["ahora"]
    hoy_dia = DIAS[ahora.weekday()]
    min_ahora = ahora.hour * 60 + ahora.minute

    por_emp = {}
    for c in sorted(d["checadas"], key=_orden):
        c["_dt"] = _local(c["fecha_hora"])
        por_emp.setdefault(c["numero_empleado"], []).append(c)

    presentes = set()
    retardos = set()
    faltas = set()
    for e in emps:
        num = e["numero_empleado"]
        lista = por_emp.get(num, [])
        if lista and lista[-1]["tipo"] in ("ENTRADA", "REGRESO_COMIDA"):
            presentes.add(num)
        turno = turnos.get(e.get("turno_id"))
        trabaja_hoy = True
        if turno and turno.get("dias"):
            trabaja_hoy = hoy_dia in [x.strip() for x in str(turno["dias"]).split(",")]
        if not trabaja_hoy or not turno:
            continue
        entrada_turno = _minutos(turno["hora_entrada"])
        entradas = [c for c in lista if c["tipo"] == "ENTRADA"]
        if entradas:
            primera = entradas[0]["_dt"]
            if primera.hour * 60 + primera.minute > entrada_turno + GRACIA_MIN:
                retardos.add(num)
        elif min_ahora > entrada_turno + FALTA_DESPUES_MIN:
            faltas.add(num)

    conectadas = set()
    for c in d["checadas"]:
        conectadas.add(c["sucursal_clave"])
    for p in d["dispositivos"]:
        if _local(p["visto_en"]).strftime("%Y-%m-%d") == d["fecha"]:
            conectadas.add(p["sucursal_clave"])

    grid = []
    for s in sucs:
        nums = [e["numero_empleado"] for e in emps if e.get("sucursal_clave") == s["clave"]]
        grid.append({
            "clave": s["clave"],
            "nombre": s["nombre"],
            "presentes": sum(1 for n in nums if n in presentes),
            "total": len(nums),
            "conectada": s["clave"] in conectadas,
        })

    feed = []
    for c in sorted(d["checadas"], key=_orden, reverse=True)[:40]:
        feed.append({
            "hora": hora_12(c["_dt"]),
            "nombre": c["nombre_empleado"],
            "sucursal": nombre_suc.get(c["sucursal_clave"], c["sucursal_clave"]),
            "tipo": c["tipo"],
            "numero": c["numero_empleado"],
            "fecha": c["fecha"],
            "hora24": str(c["hora"])[:8],
            "fuera": bool(c.get("fuera_de_sucursal")),
            "sucursal_empleado": nombre_suc.get(c.get("sucursal_empleado"), c.get("sucursal_empleado") or ""),
        })
    return {
        "feed": feed,
        "presentes": len(presentes),
        "retardos": len(retardos),
        "faltas": len(faltas),
        "fuera": sum(1 for c in d["checadas"] if c.get("fuera_de_sucursal")),
        "conectadas": len([s for s in sucs if s["clave"] in conectadas]),
        "total_suc": len(sucs),
        "grid": grid,
        "checadas": sorted(d["checadas"], key=lambda c: c["fecha_hora"]),
        "nombre_suc": nombre_suc,
    }


class App(RecordarSesion, ctk.CTk):
    APP_SESION = "AsistenciaEnVivo"
    def __init__(self):
        super().__init__()
        self.title("LA RAYA – Asistencia en vivo")
        self.configure(fg_color=CREMA)
        ctk.set_appearance_mode("light")
        ancho, alto = 1366, 768
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        ancho, alto = min(ancho, sw), min(alto, sh - 60)
        self.geometry(f"{ancho}x{alto}+{max(0, (sw - ancho) // 2)}+{max(0, (sh - alto) // 2 - 20)}")
        self.minsize(1100, 680)
        self.nube = None
        self.ultimo = None
        self.ultimo_ok = None
        self.error = ""
        self._ocupado = False
        self._mostrar_login()

    # ------------------------------------------------------------ encabezado
    def _encabezado(self):
        for w in self.winfo_children():
            w.destroy()
        self.grid_columnconfigure(0, weight=1)
        ruta = os.path.join(RECURSOS, "papel_picado.png")
        if os.path.exists(ruta):
            img = Image.open(ruta)
            ancho = max(1100, self.winfo_screenwidth())
            alto = max(28, round(ancho * img.height / img.width))
            self._papel = ctk.CTkImage(light_image=img, size=(ancho, alto))
            ctk.CTkLabel(self, text="", image=self._papel, fg_color=CREMA).grid(row=0, column=0, sticky="ew")
        pildora = ctk.CTkFrame(self, fg_color=VERDE_OSCURO, corner_radius=40)
        pildora.grid(row=1, column=0, pady=(6, 10))
        ctk.CTkLabel(pildora, text="LA RAYA – Asistencia en vivo", text_color="#FFFFFF", font=F(40, True)).pack(padx=90, pady=10)

    # ------------------------------------------------------------ login
    def _mostrar_login(self):
        self._encabezado()
        self.grid_rowconfigure(2, weight=1)
        caja = ctk.CTkFrame(self, fg_color=TARJETA, corner_radius=22, border_width=2, border_color=BORDE)
        caja.grid(row=2, column=0, pady=(20, 60))
        ctk.CTkLabel(caja, text="Iniciar sesión · RRHH", font=F(28, True), text_color=VERDE).pack(padx=70, pady=(30, 16))
        ctk.CTkLabel(caja, text="Correo:", font=F(17, True), text_color=TEXTO).pack(anchor="w", padx=50)
        self.e_correo = ctk.CTkEntry(caja, width=380, height=48, font=F(18), border_color=BORDE)
        self.e_correo.pack(padx=50, pady=(2, 12))
        ctk.CTkLabel(caja, text="Contraseña:", font=F(17, True), text_color=TEXTO).pack(anchor="w", padx=50)
        self.e_clave = ctk.CTkEntry(caja, width=380, height=48, font=F(18), show="●", border_color=BORDE)
        self.e_clave.pack(padx=50, pady=(2, 8))
        self._controles_recordar(caja, F, TEXTO, VERDE, VERDE_OSCURO, TEXTO_SUAVE)
        self.lbl_login = ctk.CTkLabel(caja, text="", font=F(16, True), text_color=ROJO)
        self.lbl_login.pack(pady=(2, 4))
        self.btn_entrar = ctk.CTkButton(caja, text="Entrar", width=380, height=52, corner_radius=14,
                                       fg_color=VERDE, hover_color=VERDE_OSCURO, font=F(20, True), command=self._entrar)
        self.btn_entrar.pack(padx=50, pady=(4, 34))
        self.bind("<Return>", lambda _e: self._entrar())
        self.e_correo.focus_set()

    def _entrar(self):
        correo = self.e_correo.get().strip()
        clave = self.e_clave.get()
        if str(self.btn_entrar.cget("state")) == "disabled":
            return
        if not correo or not clave:
            self.lbl_login.configure(text="Escribe tu correo y tu contraseña.")
            return
        self._capturar_recordar()
        intento = getattr(self, "_generacion_sesion", 0)
        self.btn_entrar.configure(state="disabled", text="Entrando…")
        self.lbl_login.configure(text="")

        def trabajo():
            try:
                token, _ = iniciar_sesion(correo, clave)
                self._despues_login(intento, lambda: self._sesion_ok(token))
            except ConnectionError as e:
                self._despues_login(intento, lambda msg=str(e): self._sesion_error(msg))
            except Exception:
                self._despues_login(intento, lambda: self._sesion_error("Correo o contraseña incorrectos."))
        threading.Thread(target=trabajo, daemon=True).start()

    def _sesion_error(self, msg):
        self._error_recordar()
        self.lbl_login.configure(text=msg)
        self.btn_entrar.configure(state="normal", text="Entrar")

    def _sesion_ok(self, token):
        self._guardar_tras_login()
        self._generacion_sesion = getattr(self, "_generacion_sesion", 0) + 1
        self._ocupado = False
        self.nube = Nube(token)
        self.unbind("<Return>")
        self._mostrar_panel()
        self._consultar()

    # ------------------------------------------------------------ panel
    def _tarjeta(self, padre, **kw):
        return ctk.CTkFrame(padre, fg_color=TARJETA, corner_radius=18, border_width=2, border_color=BORDE, **kw)

    def _mostrar_panel(self):
        self._encabezado()
        self.grid_rowconfigure(2, weight=1)
        self.grid_rowconfigure(3, weight=0)
        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.grid(row=2, column=0, sticky="nsew", padx=28)
        cuerpo.grid_columnconfigure(0, weight=11)
        cuerpo.grid_columnconfigure(1, weight=10)
        cuerpo.grid_rowconfigure(0, weight=1)

        # Feed
        izq = self._tarjeta(cuerpo)
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        izq.grid_columnconfigure(0, weight=1)
        izq.grid_rowconfigure(1, weight=1)
        cab = ctk.CTkFrame(izq, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew", padx=20, pady=(12, 4))
        ctk.CTkLabel(cab, text="Checadas en tiempo real", font=F(28, True), text_color=VERDE).pack(side="left")
        self.lbl_vivo = ctk.CTkLabel(cab, text="● en vivo", font=F(17, True), text_color="#3FA34D")
        self.lbl_vivo.pack(side="left", padx=12)
        self.solo_fuera = ctk.BooleanVar(value=False)
        self.chk_fuera = ctk.CTkCheckBox(
            cab, text="Solo fuera de su sucursal", variable=self.solo_fuera,
            font=F(16, True), text_color="#B8610F", command=self._repintar_feed,
        )
        self.chk_fuera.pack(side="right")
        self.lbl_fuera = ctk.CTkLabel(cab, text="", font=F(16, True), text_color="#B8610F")
        self.lbl_fuera.pack(side="right", padx=12)
        self.feed = ctk.CTkScrollableFrame(izq, fg_color="transparent")
        self.feed.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.feed.grid_columnconfigure(0, weight=1)

        # Derecha
        der = ctk.CTkFrame(cuerpo, fg_color="transparent")
        der.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        der.grid_columnconfigure((0, 1), weight=1, uniform="s")
        der.grid_rowconfigure((0, 1), weight=3)
        der.grid_rowconfigure(2, weight=4)
        self.stats = {}
        for i, (clave, titulo) in enumerate((("presentes", "Presentes ahora"), ("retardos", "Retardos hoy"),
                                             ("faltas", "Faltas hoy"), ("conectadas", "Sucursales conectadas"))):
            t = self._tarjeta(der)
            t.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(t, text=titulo, font=F(21, True), text_color=TEXTO).pack(pady=(12, 0))
            v = ctk.CTkLabel(t, text="–", font=F(58, True), text_color=TEXTO)
            v.pack(expand=True, pady=(0, 10))
            self.stats[clave] = v
        self.caja_grid = self._tarjeta(der)
        self.caja_grid.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        for i in range(6):
            self.caja_grid.grid_columnconfigure(i, weight=1, uniform="g")
        for i in range(3):
            self.caja_grid.grid_rowconfigure(i, weight=1, uniform="r")
        self.celdas = []

        # Barra inferior
        pie = ctk.CTkFrame(self, fg_color=TARJETA, corner_radius=14, border_width=2, border_color=BORDE, height=60)
        pie.grid(row=3, column=0, sticky="ew", padx=28, pady=(12, 16))
        ctk.CTkButton(pie, text="Exportar a Excel", width=200, height=44, corner_radius=10,
                      fg_color=VERDE, hover_color=VERDE_OSCURO, font=F(17, True), command=self._exportar).pack(side="left", padx=14, pady=8)
        ctk.CTkButton(pie, text="Equipos", width=140, height=44, corner_radius=10,
                      fg_color=NARANJA, hover_color="#B8610F", font=F(17, True), command=self._abrir_equipos).pack(side="left", padx=4, pady=8)
        self.lbl_estado = ctk.CTkLabel(pie, text="", font=F(16), text_color=ROJO)
        self.lbl_estado.pack(side="left", padx=10)
        self.lbl_actualizado = ctk.CTkLabel(pie, text="Actualizando…", font=F(17), text_color=TEXTO)
        self.lbl_actualizado.pack(side="right", padx=20)
        self.btn_salir = ctk.CTkButton(pie, text="Cerrar sesión", width=120, height=32, corner_radius=8,
                                      fg_color="transparent", hover_color="#F0E6D2", text_color=TEXTO_SUAVE,
                                      border_width=1, border_color=BORDE, font=F(14), command=self._cerrar_sesion)
        self.btn_salir.pack(side="right", padx=4)
        self._tick_actualizado()

    def _consultar(self, generacion=None):
        actual = getattr(self, "_generacion_sesion", 0)
        if self.nube is None or (generacion is not None and generacion != actual):
            return
        siguiente = lambda: self._consultar(actual)
        if self._ocupado:
            self.after(INTERVALO_SEG * 1000, siguiente)
            return
        self._ocupado = True
        nube = self.nube

        def trabajo():
            try:
                d = nube.datos()
                r = calcular(d)
                def listo():
                    if getattr(self, "_generacion_sesion", 0) == actual and self.nube is not None:
                        self._pintar(r)
                self.after(0, listo)
            except Exception as e:
                def fallo():
                    if getattr(self, "_generacion_sesion", 0) == actual and self.nube is not None:
                        self._fallo("")
                self.after(0, fallo)
        threading.Thread(target=trabajo, daemon=True).start()
        self.after(INTERVALO_SEG * 1000, siguiente)

    def _fallo(self, msg):
        self._ocupado = False
        self.error = msg
        if hasattr(self, "lbl_estado"):
            self.lbl_estado.configure(text="Sin conexión con la nube. Reintentando…")
            self.lbl_vivo.configure(text="● sin conexión", text_color=ROJO)

    def _pintar(self, r):
        self._ocupado = False
        self.error = ""
        self.ultimo = r
        self.ultimo_ok = time.time()
        self.lbl_estado.configure(text="")
        self.lbl_vivo.configure(text="● en vivo", text_color="#3FA34D")
        self.stats["presentes"].configure(text=str(r["presentes"]))
        self.stats["retardos"].configure(text=str(r["retardos"]))
        self.stats["faltas"].configure(text=str(r["faltas"]))
        self.stats["conectadas"].configure(text=f"{r['conectadas']} de {r['total_suc']}")
        self.lbl_fuera.configure(text=f"Fuera de su sucursal: {r.get('fuera', 0)}")
        self._ultimo_feed = r
        self._repintar_feed()

    def _repintar_feed(self):
        r = getattr(self, "_ultimo_feed", None)
        if not r:
            return
        for w in self.feed.winfo_children():
            w.destroy()
        filas = r["feed"]
        if self.solo_fuera.get():
            filas = [f for f in filas if f.get("fuera")]
        if not filas:
            ctk.CTkLabel(self.feed, text="Todavía no hay checadas hoy.", font=F(18), text_color=TEXTO_SUAVE).grid(row=0, column=0, pady=30)
        for i, f in enumerate(filas):
            fila = ctk.CTkFrame(self.feed, fg_color=FILA, corner_radius=12, border_width=1, border_color=BORDE)
            fila.grid(row=i, column=0, sticky="ew", pady=4, padx=4)
            fila.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(fila, text=f"{f['hora']}  -  {f['nombre']}  -  {f['sucursal']}", font=F(20, True),
                         text_color=TEXTO, anchor="w").grid(row=0, column=0, sticky="ew", padx=16, pady=10)
            if f.get("fuera"):
                ctk.CTkLabel(
                    fila,
                    text=f"Fuera de su sucursal · checó en {f['sucursal']} · su sucursal es {f.get('sucursal_empleado') or 'sin sucursal'}",
                    font=F(15, True), text_color="#FFFFFF", fg_color="#D97818", corner_radius=10, height=32,
                ).grid(row=1, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 8))
            texto, color = ETIQUETA_TIPO.get(f["tipo"], (f["tipo"], TEXTO_SUAVE))
            ctk.CTkLabel(fila, text=texto, font=F(17, True), text_color="#FFFFFF", fg_color=color,
                         corner_radius=10, width=160, height=38).grid(row=0, column=1, padx=12, pady=8)

        for c in self.celdas:
            c.destroy()
        self.celdas = []
        orden = [g for g in r["grid"] if g["clave"].startswith("T")] + [g for g in r["grid"] if not g["clave"].startswith("T")]
        for i, g in enumerate(orden[:13]):
            celda = ctk.CTkFrame(self.caja_grid, fg_color=FILA, corner_radius=10, border_width=1, border_color=BORDE)
            celda.grid(row=i // 6, column=i % 6, sticky="nsew", padx=5, pady=6)
            ctk.CTkLabel(celda, text=g["nombre"], font=F(16, True), text_color=TEXTO).pack(pady=(8, 0))
            punto = "#3FA34D" if g["conectada"] else ROJO
            ctk.CTkLabel(celda, text=f"● presentes {g['presentes']}/{g['total']}", font=F(15), text_color=punto).pack(pady=(0, 8))
            self.celdas.append(celda)

    def _tick_actualizado(self):
        if hasattr(self, "lbl_actualizado") and self.lbl_actualizado.winfo_exists():
            if self.ultimo_ok:
                self.lbl_actualizado.configure(text=f"Actualizado hace {int(time.time() - self.ultimo_ok)} s")
            self.after(1000, self._tick_actualizado)

    def _abrir_equipos(self):
        win = ctk.CTkToplevel(self)
        win.title("Equipos de las tiendas")
        win.geometry("980x560")
        win.configure(fg_color=CREMA)
        win.transient(self)
        ctk.CTkLabel(win, text="Equipos de las tiendas", font=F(26, True), text_color=VERDE).pack(anchor="w", padx=20, pady=(16, 4))
        ctk.CTkLabel(win, text="Aprueba un equipo para que pueda enviar checadas y recibir los PIN de su sucursal.",
                     font=F(16), text_color=TEXTO_SUAVE).pack(anchor="w", padx=20)
        lista = ctk.CTkScrollableFrame(win, fg_color=TARJETA, corner_radius=14, border_width=2, border_color=BORDE)
        lista.pack(fill="both", expand=True, padx=20, pady=12)
        aviso = ctk.CTkLabel(win, text="", font=F(16, True), text_color=ROJO)
        aviso.pack(pady=(0, 10))

        def pintar(equipos):
            for w in lista.winfo_children():
                w.destroy()
            if not equipos:
                ctk.CTkLabel(lista, text="Todavía no hay equipos registrados.", font=F(17), text_color=TEXTO_SUAVE).pack(pady=20)
                return
            for eq in equipos:
                fila = ctk.CTkFrame(lista, fg_color=FILA, corner_radius=10, border_width=1, border_color=BORDE)
                fila.pack(fill="x", padx=6, pady=4)
                estado = "Aprobado" if eq.get("aprobado") else "Pendiente"
                color = VERDE if eq.get("aprobado") else NARANJA
                nombre = eq.get("nombre") or str(eq["dispositivo_id"])[:8]
                ctk.CTkLabel(fila, text=f"{eq['sucursal_clave']}  ·  {nombre}  ·  {estado}", font=F(17, True),
                             text_color=color, anchor="w").pack(side="left", padx=12, pady=8)
                if eq.get("aprobado"):
                    ctk.CTkButton(fila, text="Quitar aprobación", width=170, height=40, fg_color=ROJO, hover_color="#8E1B1B",
                                  font=F(16, True), command=lambda d=eq["dispositivo_id"]: cambiar(d, False)).pack(side="right", padx=10, pady=6)
                else:
                    ctk.CTkButton(fila, text="Aprobar", width=140, height=40, fg_color=VERDE, hover_color=VERDE_OSCURO,
                                  font=F(16, True), command=lambda d=eq["dispositivo_id"]: cambiar(d, True)).pack(side="right", padx=10, pady=6)

        def cargar():
            try:
                pintar(self.nube.equipos())
                aviso.configure(text="")
            except Exception as e:
                aviso.configure(text=str(e))

        def cambiar(disp, aprobado):
            try:
                res = self.nube.aprobar_equipo(disp, aprobado)
                if not res:
                    aviso.configure(text="No se guardó. Solo RRHH puede aprobar equipos.")
                    return
            except Exception as e:
                aviso.configure(text=str(e))
                return
            cargar()

        cargar()

    def _exportar(self):
        if not self.ultimo:
            messagebox.showinfo("Exportar", "Todavía no hay datos para exportar.", parent=self)
            return
        fecha = datetime.now(ZONA).strftime("%Y-%m-%d") if ZONA else datetime.now().strftime("%Y-%m-%d")
        filas = []
        for c in self.ultimo["checadas"]:
            filas.append([
                c["fecha"], str(c["hora"])[:8], c["numero_empleado"], c["nombre_empleado"],
                self.ultimo["nombre_suc"].get(c["sucursal_clave"], c["sucursal_clave"]),
                ETIQUETA_TIPO.get(c["tipo"], (c["tipo"],))[0], c.get("metodo", ""),
                self.ultimo["nombre_suc"].get(c.get("sucursal_empleado"), c.get("sucursal_empleado") or ""),
                "Sí" if c.get("fuera_de_sucursal") else "No",
            ])
        encabezado = ["Fecha", "Hora", "No. empleado", "Nombre", "Sucursal", "Tipo", "Método", "Sucursal del empleado", "Fuera de su sucursal"]
        try:
            import openpyxl  # noqa
            tiene_xlsx = True
        except Exception:
            tiene_xlsx = False
        if tiene_xlsx:
            ruta = filedialog.asksaveasfilename(parent=self, defaultextension=".xlsx", initialfile=f"asistencia_{fecha}.xlsx",
                                                filetypes=[("Excel", "*.xlsx")])
        else:
            ruta = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", initialfile=f"asistencia_{fecha}.csv",
                                                filetypes=[("CSV", "*.csv")])
        if not ruta:
            return
        self.exportar_a(ruta, encabezado, filas)
        messagebox.showinfo("Exportar", f"Archivo guardado:\n{ruta}", parent=self)

    @staticmethod
    def exportar_a(ruta, encabezado, filas):
        if ruta.lower().endswith(".xlsx"):
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Checadas"
            ws.append(encabezado)
            for f in filas:
                ws.append(f)
            wb.save(ruta)
        else:
            with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(encabezado)
                w.writerows(filas)


if __name__ == "__main__":
    App().mainloop()
