# -*- coding: utf-8 -*-

"""LA RAYA · Mermas y uso interno.

Visor de RRHH: consulta las mermas y el uso interno de todas las sucursales.
Solo muestra y exporta. No confirma ni edita registros.
"""
import csv
import json
import os
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from PIL import Image

if not getattr(sys, "frozen", False):
    _aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(os.path.dirname(_aqui), "6.- NUEVO PROGRAMA DE ETIQUETAS (COPIA 01)", "comun"))
    sys.path.insert(0, os.path.join(os.path.dirname(_aqui), "comun"))
    sys.path.insert(0, _aqui)
from recordar_sesion import RecordarSesion

APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
RECURSOS = sys._MEIPASS if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS") else APP_DIR

CREMA = "#F7F1E3"
TARJETA = "#FFFDF8"
BORDE = "#E3D6BC"
VERDE = "#146C2E"
VERDE_OSCURO = "#0E5222"
TEXTO = "#1F2A1C"
TEXTO_SUAVE = "#4A5546"
NARANJA = "#E07B1F"
ROJO = "#C62828"
FILA = "#FFF9EE"
INTERVALO_SEG = 45
VERSION = "1.0.1"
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
        with urllib.request.urlopen(req, timeout=15) as r:
            txt = r.read().decode("utf-8")
            return json.loads(txt) if txt.strip() else None
    except urllib.error.HTTPError as e:
        try:
            detalle = json.loads(e.read().decode("utf-8"))
        except Exception:
            detalle = {}
        msg = detalle.get("msg") or detalle.get("error_description") or detalle.get("message") or ("Error " + str(e.code))
        raise RuntimeError(msg) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ConnectionError("Sin conexión con la nube.") from None


def iniciar_sesion(correo, clave):
    url, key = leer_config()
    r = _http("POST", url + "/auth/v1/token?grant_type=password", key, cuerpo={"email": correo, "password": clave})
    return r["access_token"]


def _local(iso):
    dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ZONA) if ZONA else dt.astimezone()


def _ahora():
    return datetime.now(ZONA) if ZONA else datetime.now().astimezone()


def hora_12(dt):
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} " + ("a. m." if dt.hour < 12 else "p. m.")


def _num(v):
    if v is None or v == "":
        return ""
    n = float(v)
    return str(int(n)) if n == int(n) else f"{n:.3f}".rstrip("0").rstrip(".")


class Nube:
    def __init__(self, token):
        self.token = token
        self.url, self.key = leer_config()

    def get(self, ruta):
        return _http("GET", self.url + "/rest/v1/" + ruta, self.key, token=self.token) or []

    def sucursales(self):
        return self.get("sucursales?select=clave,nombre&order=clave")

    def registros(self, tipo, desde, hasta, clave):
        ini = datetime.strptime(desde, "%Y-%m-%d").replace(tzinfo=ZONA)
        fin = datetime.strptime(hasta, "%Y-%m-%d").replace(tzinfo=ZONA) + timedelta(days=1)
        q = (
            "movimientos_tienda?select=id,tipo,sucursal_clave,sucursal,codigo,nombre_producto,cantidad,peso_kg,"
            "motivo,colaborador,fecha_hora,estado,confirmado_por,confirmado_en"
            f"&tipo=eq.{tipo}"
            f"&fecha_hora=gte.{urllib.parse.quote(ini.isoformat())}"
            f"&fecha_hora=lt.{urllib.parse.quote(fin.isoformat())}"
            "&order=fecha_hora.desc"
        )
        if clave:
            q += "&sucursal_clave=eq." + urllib.parse.quote(clave)
        filas = self.get(q)
        eventos = []
        ids = [f["id"] for f in filas]
        for i in range(0, len(ids), 80):
            grupo = ",".join(ids[i:i + 80])
            eventos += self.get(
                "movimientos_tienda_eventos?select=movimiento_id,tipo_evento,fecha_hora,autor,texto"
                f"&movimiento_id=in.({grupo})&order=fecha_hora.asc"
            )
        return filas, eventos


def combinar(filas, eventos, nombres):
    por = {}
    for e in eventos:
        por.setdefault(e["movimiento_id"], []).append(e)
    salida = []
    for f in filas:
        evs = por.get(f["id"], [])
        estado = f.get("estado") or "Pendiente"
        conf_por = f.get("confirmado_por") or ""
        conf_en = f.get("confirmado_en") or ""
        obs = []
        for e in evs:
            if e["tipo_evento"] == "CONFIRMACION" and estado != "Confirmado":
                estado = "Confirmado"
                conf_por = e.get("autor") or ""
                conf_en = e.get("fecha_hora") or ""
            elif e["tipo_evento"] == "OBSERVACION":
                obs.append(e)
        dt = _local(f["fecha_hora"])
        salida.append({
            "id": f["id"],
            "tipo": f["tipo"],
            "fecha": dt.strftime("%d/%m/%Y"),
            "hora": hora_12(dt),
            "sucursal_clave": f.get("sucursal_clave") or "",
            "sucursal": nombres.get(f.get("sucursal_clave"), f.get("sucursal") or ""),
            "codigo": f.get("codigo") or "",
            "producto": f.get("nombre_producto") or "",
            "cantidad": f.get("cantidad"),
            "peso": f.get("peso_kg"),
            "motivo": f.get("motivo") or "",
            "colaborador": f.get("colaborador") or "",
            "estado": estado,
            "confirmado_por": conf_por,
            "confirmado_en": conf_en,
            "observaciones": obs,
        })
    return salida


def filtrar_texto(filas, texto):
    t = (texto or "").strip().lower()
    if not t:
        return filas
    out = []
    for f in filas:
        blob = " ".join([
            f["codigo"], f["producto"], f["colaborador"], f["motivo"], f["sucursal"], f["estado"],
            " ".join(o.get("texto") or "" for o in f["observaciones"]),
        ]).lower()
        if t in blob:
            out.append(f)
    return out


class App(RecordarSesion, ctk.CTk):
    APP_SESION = "MermasUsoInterno"
    def __init__(self):
        super().__init__()
        self.title("LA RAYA – Mermas y uso interno")
        self.configure(fg_color=CREMA)
        ctk.set_appearance_mode("light")
        ancho, alto = 1366, 768
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        ancho, alto = min(ancho, sw), min(alto, max(640, sh - 60))
        self.geometry(f"{ancho}x{alto}+{max(0, (sw - ancho) // 2)}+{max(0, (sh - alto) // 2 - 20)}")
        self.minsize(1100, 640)
        self.nube = None
        self.tipo = "MERMA"
        self.sucursales = []
        self.nombres = {}
        self.filas = []
        self.visibles = []
        self._ocupado = False
        self._trabajo = 0
        self.datos_prueba = None
        self._mostrar_login()

    def _encabezado(self):
        for w in self.winfo_children():
            w.destroy()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        ruta = os.path.join(RECURSOS, "papel_picado.png")
        if os.path.exists(ruta):
            img = Image.open(ruta)
            ancho = max(1100, self.winfo_screenwidth())
            alto = max(28, round(ancho * img.height / img.width))
            self._papel = ctk.CTkImage(light_image=img, size=(ancho, alto))
            ctk.CTkLabel(self, text="", image=self._papel, fg_color=CREMA).grid(row=0, column=0, sticky="ew")
        pildora = ctk.CTkFrame(self, fg_color=VERDE_OSCURO, corner_radius=40)
        pildora.grid(row=1, column=0, pady=(6, 8))
        ctk.CTkLabel(pildora, text="LA RAYA – Mermas y uso interno", text_color="#FFFFFF", font=F(36, True)).pack(padx=70, pady=8)

    def _mostrar_login(self):
        self._encabezado()
        caja = ctk.CTkFrame(self, fg_color=TARJETA, corner_radius=22, border_width=2, border_color=BORDE)
        caja.grid(row=2, column=0, pady=(16, 40))
        ctk.CTkLabel(caja, text="Iniciar sesión · RRHH", font=F(28, True), text_color=VERDE).pack(padx=70, pady=(28, 8))
        ctk.CTkLabel(caja, text="Solo consulta y exportación", font=F(16), text_color=TEXTO_SUAVE).pack(pady=(0, 12))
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
        self.btn_entrar.pack(padx=50, pady=(4, 30))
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
        self.btn_entrar.configure(state="disabled", text="Entrando...")
        self.lbl_login.configure(text="")

        def trabajo():
            try:
                token = iniciar_sesion(correo, clave)
                self._despues_login(intento, lambda: self._sesion_ok(token))
            except ConnectionError:
                self._despues_login(intento, lambda: self._sesion_error("No hay conexión. Revisa internet e inténtalo otra vez."))
            except Exception:
                self._despues_login(intento, lambda: self._sesion_error("Correo o contraseña incorrectos."))

        threading.Thread(target=trabajo, daemon=True).start()

    def _sesion_error(self, msg):
        self._error_recordar()
        self.btn_entrar.configure(state="normal", text="Entrar")
        self.lbl_login.configure(text=msg)

    def _sesion_ok(self, token):
        self._guardar_tras_login()
        self._generacion_sesion = getattr(self, "_generacion_sesion", 0) + 1
        self._ocupado = False
        self.nube = Nube(token)
        self._mostrar_panel()

    def _mostrar_panel(self):
        self._encabezado()
        self.unbind("<Return>")
        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 12))
        cuerpo.grid_columnconfigure(0, weight=1)
        cuerpo.grid_rowconfigure(3, weight=1)

        tabs = ctk.CTkFrame(cuerpo, fg_color="transparent")
        tabs.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.btn_merma = ctk.CTkButton(tabs, text="Mermas", width=180, height=46, corner_radius=16, font=F(20, True),
                                      command=lambda: self._cambiar_tipo("MERMA"))
        self.btn_merma.pack(side="left", padx=(0, 10))
        self.btn_uso = ctk.CTkButton(tabs, text="Uso interno", width=180, height=46, corner_radius=16, font=F(20, True),
                                    command=lambda: self._cambiar_tipo("USO_INTERNO"))
        self.btn_uso.pack(side="left")
        self.btn_salir = ctk.CTkButton(tabs, text="Cerrar sesión", width=120, height=32, corner_radius=8,
                                      fg_color="transparent", hover_color="#F0E6D2", text_color=TEXTO_SUAVE,
                                      border_width=1, border_color=BORDE, font=F(14), command=self._cerrar_sesion)
        self.btn_salir.pack(side="right")
        self.lbl_estado = ctk.CTkLabel(tabs, text="", font=F(15), text_color=TEXTO_SUAVE)
        self.lbl_estado.pack(side="right", padx=12)

        filtros = ctk.CTkFrame(cuerpo, fg_color=TARJETA, corner_radius=16, border_width=1, border_color=BORDE)
        filtros.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        hoy = _ahora().strftime("%Y-%m-%d")
        desde = (_ahora() - timedelta(days=30)).strftime("%Y-%m-%d")
        etiquetas = [("Sucursal", 0), ("Desde (año-mes-día)", 1), ("Hasta (año-mes-día)", 2), ("Buscar", 3)]
        for texto, col in etiquetas:
            ctk.CTkLabel(filtros, text=texto, font=F(14, True), text_color=TEXTO).grid(row=0, column=col, padx=8, pady=(10, 0), sticky="w")
        self.cmb_suc = ctk.CTkComboBox(filtros, values=["Todas"], width=220, height=40, font=F(15), state="readonly",
                                      command=lambda _v: self._consultar())
        self.cmb_suc.set("Todas")
        self.cmb_suc.grid(row=1, column=0, padx=(16, 6), pady=(2, 12))
        self.e_desde = ctk.CTkEntry(filtros, width=160, height=40, font=F(15))
        self.e_desde.insert(0, desde)
        self.e_desde.grid(row=1, column=1, padx=6, pady=(2, 12))
        self.e_hasta = ctk.CTkEntry(filtros, width=160, height=40, font=F(15))
        self.e_hasta.insert(0, hoy)
        self.e_hasta.grid(row=1, column=2, padx=6, pady=(2, 12))
        self.e_buscar = ctk.CTkEntry(filtros, width=260, height=40, font=F(15), placeholder_text="Producto, código o persona")
        self.e_buscar.grid(row=1, column=3, padx=6, pady=(2, 12), sticky="ew")
        self.e_buscar.bind("<KeyRelease>", lambda _e: self._pintar())
        ctk.CTkButton(filtros, text="Buscar", width=120, height=40, font=F(16, True), fg_color=VERDE,
                      hover_color=VERDE_OSCURO, command=self._consultar).grid(row=1, column=4, padx=6, pady=(2, 12))
        ctk.CTkButton(filtros, text="Exportar", width=130, height=40, font=F(16, True), fg_color=NARANJA,
                      hover_color="#B86112", command=self._exportar).grid(row=1, column=5, padx=(6, 16), pady=(2, 12))
        filtros.grid_columnconfigure(3, weight=1)

        self.lbl_totales = ctk.CTkLabel(cuerpo, text="", font=F(17, True), text_color=VERDE_OSCURO, anchor="w")
        self.lbl_totales.grid(row=2, column=0, sticky="ew", pady=(0, 6))

        tabla = ctk.CTkFrame(cuerpo, fg_color=TARJETA, corner_radius=16, border_width=1, border_color=BORDE)
        tabla.grid(row=3, column=0, sticky="nsew")
        tabla.grid_columnconfigure(0, weight=1)
        tabla.grid_rowconfigure(0, weight=1)
        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure("Mermas.Treeview", font=("Segoe UI", 13), rowheight=34, background=FILA,
                         fieldbackground=FILA, foreground=TEXTO, borderwidth=0)
        estilo.configure("Mermas.Treeview.Heading", font=("Segoe UI", 13, "bold"), background="#E7F2E4",
                         foreground=VERDE_OSCURO, relief="flat")
        estilo.map("Mermas.Treeview", background=[("selected", "#D7E8CF")], foreground=[("selected", TEXTO)])
        cols = ("fecha", "hora", "sucursal", "codigo", "producto", "cantidad", "peso", "colaborador", "estado", "obs")
        self.tree = ttk.Treeview(tabla, columns=cols, show="headings", style="Mermas.Treeview")
        titulos = {
            "fecha": "Fecha", "hora": "Hora", "sucursal": "Sucursal", "codigo": "Código",
            "producto": "Producto", "cantidad": "Cantidad", "peso": "Peso kg",
            "colaborador": "Quién registró", "estado": "Estado", "obs": "Observaciones",
        }
        anchos = {"fecha": 110, "hora": 100, "sucursal": 140, "codigo": 90, "producto": 220,
                  "cantidad": 90, "peso": 80, "colaborador": 160, "estado": 120, "obs": 120}
        for c in cols:
            self.tree.heading(c, text=titulos[c])
            self.tree.column(c, width=anchos[c], anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        sb = ttk.Scrollbar(tabla, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns", pady=8)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._ver_detalle)
        self.detalle = ctk.CTkLabel(cuerpo, text="Elige un registro para ver sus observaciones.", font=F(14),
                                    text_color=TEXTO_SUAVE, anchor="w", justify="left", wraplength=1200)
        self.detalle.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        self._pintar_tabs()
        self._consultar()
        gen = getattr(self, "_generacion_sesion", 0)
        self.after(INTERVALO_SEG * 1000, lambda: self._auto(gen))

    def _pintar_tabs(self):
        activo = dict(fg_color=VERDE, hover_color=VERDE_OSCURO, text_color="#FFFFFF")
        inactivo = dict(fg_color="#E7F2E4", hover_color="#D7E8CF", text_color=VERDE_OSCURO)
        self.btn_merma.configure(**(activo if self.tipo == "MERMA" else inactivo))
        self.btn_uso.configure(**(activo if self.tipo == "USO_INTERNO" else inactivo))

    def _cambiar_tipo(self, tipo):
        self.tipo = tipo
        self._pintar_tabs()
        self._consultar()

    def _fechas(self):
        desde = self.e_desde.get().strip()
        hasta = self.e_hasta.get().strip()
        datetime.strptime(desde, "%Y-%m-%d")
        datetime.strptime(hasta, "%Y-%m-%d")
        if desde > hasta:
            raise ValueError("fechas")
        return desde, hasta

    def _clave_sucursal(self):
        nombre = self.cmb_suc.get()
        if nombre == "Todas":
            return ""
        for s in self.sucursales:
            if s["nombre"] == nombre:
                return s["clave"]
        return ""

    def _consultar(self):
        if self._ocupado:
            return
        try:
            desde, hasta = self._fechas()
        except Exception:
            self.lbl_estado.configure(text="Revisa las fechas. Usa año-mes-día, por ejemplo 2027-01-01.")
            return
        self._ocupado = True
        self._trabajo += 1
        trabajo = self._trabajo
        tipo = self.tipo
        clave = self._clave_sucursal()
        self.lbl_estado.configure(text="Actualizando...")

        def correr():
            try:
                if self.datos_prueba is not None:
                    sucs = self.datos_prueba["sucursales"]
                    filas = [f for f in self.datos_prueba["registros"] if f["tipo"] == tipo]
                    if clave:
                        filas = [f for f in filas if f["sucursal_clave"] == clave]
                    filas = [f for f in filas if desde <= _local(f["fecha_hora"]).strftime("%Y-%m-%d") <= hasta]
                    eventos = self.datos_prueba["eventos"]
                else:
                    sucs = self.nube.sucursales()
                    filas, eventos = self.nube.registros(tipo, desde, hasta, clave)
                self.after(0, lambda: self._recibir(trabajo, sucs, filas, eventos, None))
            except Exception as e:
                self.after(0, lambda: self._recibir(trabajo, None, None, None, str(e)))

        threading.Thread(target=correr, daemon=True).start()

    def _recibir(self, trabajo, sucs, filas, eventos, error):
        if trabajo != self._trabajo:
            return
        self._ocupado = False
        if self.nube is None and self.datos_prueba is None:
            return
        if error:
            self.lbl_estado.configure(text="No se pudo actualizar. Se volverá a intentar.")
            return
        self.sucursales = sucs or []
        self.nombres = {s["clave"]: s["nombre"] for s in self.sucursales}
        actual = self.cmb_suc.get()
        valores = ["Todas"] + [s["nombre"] for s in self.sucursales]
        self.cmb_suc.configure(values=valores)
        if actual in valores:
            self.cmb_suc.set(actual)
        self.filas = combinar(filas or [], eventos or [], self.nombres)
        self.lbl_estado.configure(text="Actualizado " + hora_12(_ahora()))
        self._pintar()

    def _pintar(self):
        self.visibles = filtrar_texto(self.filas, self.e_buscar.get())
        for i in self.tree.get_children():
            self.tree.delete(i)
        cant = 0.0
        peso = 0.0
        pend = 0
        conf = 0
        for f in self.visibles:
            cant += float(f["cantidad"] or 0)
            peso += float(f["peso"] or 0)
            if f["estado"] == "Confirmado":
                conf += 1
            else:
                pend += 1
            self.tree.insert("", "end", iid=f["id"], values=(
                f["fecha"], f["hora"], f["sucursal"], f["codigo"], f["producto"],
                _num(f["cantidad"]), _num(f["peso"]), f["colaborador"], f["estado"],
                str(len(f["observaciones"])) if f["observaciones"] else "",
            ))
        nombre = "Mermas" if self.tipo == "MERMA" else "Uso interno"
        self.lbl_totales.configure(
            text=(f"{nombre}: {len(self.visibles)} {"registro" if len(self.visibles)==1 else "registros"}   ·   Cantidad {_num(cant) or '0'}"
                  f"   ·   Peso {_num(peso) or '0'} kg   ·   Pendientes {pend}   ·   Confirmados {conf}")
        )

    def _ver_detalle(self, _e=None):
        sel = self.tree.selection()
        if not sel:
            return
        f = next((x for x in self.visibles if x["id"] == sel[0]), None)
        if not f:
            return
        partes = [f"{f['producto']} · {f['motivo']}"]
        if f["estado"] == "Confirmado":
            partes.append(f"Confirmado por {f['confirmado_por']}.")
        else:
            partes.append("Pendiente de confirmación.")
        if f["observaciones"]:
            for o in f["observaciones"]:
                partes.append(f"Observación de {o.get('autor')}: {o.get('texto')}")
        else:
            partes.append("Sin observaciones.")
        self.detalle.configure(text="   ".join(partes))

    def _auto(self, gen=None):
        if gen is not None and gen != getattr(self, "_generacion_sesion", 0):
            return
        if self.nube is not None or self.datos_prueba is not None:
            self._consultar()
            actual = getattr(self, "_generacion_sesion", 0)
            self.after(INTERVALO_SEG * 1000, lambda: self._auto(actual))

    def _exportar(self):
        if not self.visibles:
            messagebox.showinfo("Exportar", "No hay registros para exportar.", parent=self)
            return
        nombre = "mermas" if self.tipo == "MERMA" else "uso_interno"
        try:
            import openpyxl  # noqa
            tiene = True
        except Exception:
            tiene = False
        if tiene:
            ruta = filedialog.asksaveasfilename(
                parent=self, defaultextension=".xlsx",
                initialfile=f"{nombre}_{_ahora().strftime('%Y%m%d')}.xlsx",
                filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")])
        else:
            ruta = filedialog.asksaveasfilename(
                parent=self, defaultextension=".csv",
                initialfile=f"{nombre}_{_ahora().strftime('%Y%m%d')}.csv",
                filetypes=[("CSV", "*.csv")])
        if not ruta:
            return
        encabezado = ["Fecha", "Hora", "Sucursal", "Código", "Producto", "Cantidad", "Peso kg",
                      "Motivo", "Quién registró", "Estado", "Confirmó", "Observaciones"]
        filas = []
        for f in self.visibles:
            obs = " | ".join(f"{o.get('autor')}: {o.get('texto')}" for o in f["observaciones"])
            filas.append([
                f["fecha"], f["hora"], f["sucursal"], f["codigo"], f["producto"],
                f["cantidad"], "" if f["peso"] is None else f["peso"], f["motivo"],
                f["colaborador"], f["estado"], f["confirmado_por"], obs,
            ])
        try:
            self.exportar_a(ruta, encabezado, filas)
            messagebox.showinfo("Exportar", f"Archivo guardado:\n{ruta}", parent=self)
        except Exception as ex:
            messagebox.showerror("Exportar", str(ex), parent=self)

    @staticmethod
    def exportar_a(ruta, encabezado, filas):
        if ruta.lower().endswith(".xlsx"):
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Registros"
            ws.append(encabezado)
            for fila in filas:
                ws.append(fila)
            wb.save(ruta)
        else:
            with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(encabezado)
                w.writerows(filas)


if __name__ == "__main__":
    App().mainloop()
