# -*- coding: utf-8 -*-
"""Editor de la página de ofertas de LA RAYA (herramienta de administrador).

Guarda los datos en ofertas_datos.json (en la carpeta del programa) y genera:
  - ofertas.html               (versión local, con volantes)
  - ofertas_google_sites.html  (la que se pega en Google Sites, sin volantes)
Antes de sobrescribir, guarda un respaldo numerado en <carpeta>\\respaldos\\.
"""
import os
import re
import copy
import json
import shutil
import tempfile
import pathlib
import webbrowser
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog

import generador_ofertas as gen
import base_productos as bp

try:
    import customtkinter as ctk
except Exception:          # el editor necesita customtkinter
    ctk = None

import sys

# Carpeta del programa: la del .exe si está compilado, si no la de este archivo.
BASE = (os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
        else os.path.dirname(os.path.abspath(__file__)))
ARCHIVO_DATOS = os.path.join(BASE, "ofertas_datos.json")
CARPETA_DEFECTO = r"C:\Users\Admin\Documents\1.- LA RAYA\2.- Programas\11.- PAGINA DE OFERTAS 01\ofertas"
NOMBRE_LOCAL = "ofertas.html"
NOMBRE_GOOGLE = "ofertas_google_sites.html"

PASOS_GOOGLE = (
    "Ya copié el código. Para ponerlo en Google Sites:\n\n"
    "1. Abre tu sitio en sites.google.com y entra a la página de ofertas.\n"
    "2. Haz clic en el cuadro de las ofertas y luego en el lápiz (Editar código).\n"
    "3. Borra todo lo que tenga (Ctrl+A y Supr) y pega con Ctrl+V.\n"
    "   (Si es la primera vez: Insertar > Incorporar > Insertar código.)\n"
    "4. Siguiente > Insertar (o Actualizar).\n"
    "5. Arriba a la derecha: PUBLICAR.")


# =================================================================== lógica
def datos_vacios():
    return gen.normalizar({"titulo": "Ofertas La Raya", "vigencia": "Vigencia: ",
                           "sucursales": "", "secciones": [
                               {"id": "lunes", "titulo": "Lunes", "productos": []}]})


def importar_de_carpeta(carpeta):
    """Lee DATOS del ofertas_google_sites.html actual (y los volantes del ofertas.html)."""
    rg, rl = os.path.join(carpeta, NOMBRE_GOOGLE), os.path.join(carpeta, NOMBRE_LOCAL)
    if os.path.isfile(rg):
        d = gen.leer_datos_de_html(rg)
    elif os.path.isfile(rl):
        d = gen.leer_datos_de_html(rl)
    else:
        return None
    if os.path.isfile(rl):
        try:
            vol = {s["id"]: s.get("volante", "") for s in gen.leer_datos_de_html(rl)["secciones"]}
            for s in d["secciones"]:
                if not s.get("volante") and vol.get(s["id"]):
                    s["volante"] = vol[s["id"]]
        except Exception:
            pass
    return d


def ruta_base_guardada(archivo=ARCHIVO_DATOS):
    """Ruta de la base de productos elegida antes (o la de siempre)."""
    try:
        with open(archivo, encoding="utf-8") as f:
            return json.load(f).get("base_productos") or bp.BASE_DEFECTO
    except Exception:
        return bp.BASE_DEFECTO


def cargar(archivo=ARCHIVO_DATOS, carpeta_defecto=CARPETA_DEFECTO):
    """Devuelve (datos, carpeta_salida, origen)."""
    if os.path.isfile(archivo):
        with open(archivo, encoding="utf-8") as f:
            j = json.load(f)
        return gen.normalizar(j["datos"]), j.get("carpeta_salida") or carpeta_defecto, "json"
    d = importar_de_carpeta(carpeta_defecto)
    if d is not None:
        return d, carpeta_defecto, "importado"
    return datos_vacios(), carpeta_defecto, "nuevo"


def guardar_json(datos, carpeta, archivo=ARCHIVO_DATOS, base_productos=None):
    tmp = archivo + ".tmp"
    j = {"carpeta_salida": carpeta, "datos": datos}
    if base_productos and os.path.normcase(base_productos) != os.path.normcase(bp.BASE_DEFECTO):
        j["base_productos"] = base_productos
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, indent=2)
    os.replace(tmp, archivo)


def ruta_respaldo(carpeta, nombre):
    resp = os.path.join(carpeta, "respaldos")
    os.makedirs(resp, exist_ok=True)
    base, ext = os.path.splitext(nombre)
    usados = [int(m.group(1)) for f in os.listdir(resp)
              for m in [re.fullmatch(re.escape(base) + r"_(\d{3,})" + re.escape(ext), f)] if m]
    return os.path.join(resp, f"{base}_{(max(usados) + 1 if usados else 1):03d}{ext}")


def guardar_html(datos, carpeta):
    """Escribe los dos HTML (con respaldo previo). Devuelve (escritos, respaldos)."""
    os.makedirs(carpeta, exist_ok=True)
    escritos, respaldos = [], []
    for nombre, vol in ((NOMBRE_GOOGLE, False), (NOMBRE_LOCAL, True)):
        ruta = os.path.join(carpeta, nombre)
        nuevo = gen.generar_html(datos, con_volantes=vol)
        if os.path.isfile(ruta):
            with open(ruta, encoding="utf-8") as f:
                if f.read() == nuevo:
                    continue                      # sin cambios: ni respaldo ni escritura
            r = ruta_respaldo(carpeta, nombre)
            shutil.copy2(ruta, r)
            respaldos.append(r)
        with open(ruta, "w", encoding="utf-8", newline="\n") as f:
            f.write(nuevo)
        escritos.append(ruta)
    return escritos, respaldos


def precio_desde_texto(t):
    """'' -> (True, None); '19.50', '$19,50', '26' -> (True, número); otro -> (False, None)."""
    t = (t or "").strip().replace("$", "").replace(" ", "")
    if not t:
        return True, None
    if t.count(",") == 1 and "." not in t:
        t = t.replace(",", ".")
    t = t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return False, None
    if v < 0 or v != v or v > 10_000_000:
        return False, None
    return True, round(v, 2)


def texto_precio(v):
    if v is None:
        return ""
    return str(int(v)) if float(v) == int(v) else f"{float(v):.2f}"


def nueva_semana(datos, vigencia=None, vaciar_precios=False):
    d = copy.deepcopy(datos)
    if vigencia is not None:
        d["vigencia"] = vigencia
    if vaciar_precios:
        for s in d["secciones"]:
            for p in s["productos"]:
                p["precio"] = None
                p["ahorro"] = ""
    return d


def html_vista_previa(datos, carpeta):
    """HTML local con <base> apuntando a la carpeta de salida (para que salgan los volantes)."""
    html = gen.generar_html(datos, con_volantes=True)
    base = pathlib.Path(carpeta).resolve().as_uri().rstrip("/") + "/"
    html = html.replace("<head>", f'<head>\n<base href="{base}">', 1)
    ruta = os.path.join(tempfile.gettempdir(), "laraya_vista_previa_ofertas.html")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(html)
    return ruta


# ======================================================================= UI
_instancia = {"win": None}


def abrir(padre):
    if ctk is None:
        messagebox.showerror("Editor de ofertas", "El editor necesita customtkinter.", parent=padre)
        return
    w = _instancia["win"]
    if w is not None and w.top.winfo_exists():
        w.top.lift(); w.top.focus_force()
        return
    _instancia["win"] = EditorOfertas(padre)


VERDE = "#1B5E20"
VERDE_BOTON = "#2E7D32"        # violeta_brillante de config.json (paleta verde)
TURQUESA = "#00897B"           # exito de config.json


def _pintar_verde(w):
    """Pinta de verde los botones que quedaron con el azul del tema."""
    try:
        azul = ctk.ThemeManager.theme["CTkButton"]["fg_color"]
    except Exception:
        return
    for c in w.winfo_children():
        if isinstance(c, ctk.CTkButton):
            try:
                if c.cget("fg_color") == azul:
                    c.configure(fg_color=VERDE_BOTON, hover_color=VERDE)
            except Exception:
                pass
        _pintar_verde(c)
ROJO = "#c62828"


class EditorOfertas:
    COLS = (("Código", 66), ("Nombre", 162), ("Detalle", 100), ("Precio $", 62), ("Ahorro", 104), ("Imagen (opcional)", 130))
    CAMPOS = ("codigo", "nombre", "detalle", "precio", "ahorro", "imagen")

    def __init__(self, padre):
        self.datos, self.carpeta, origen = cargar()
        self.ruta_db = ruta_base_guardada()
        self.historial = []
        self.cambios = False
        self.sec = 0
        self._cargando = False
        self._pre = None
        self._vars_filas = {}

        self.top = ctk.CTkToplevel(padre)
        self.top.title("Editor de ofertas")
        self.top.geometry("1260x700")
        self.top.minsize(900, 520)
        self.top.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.top.bind("<Control-z>", lambda e: self.deshacer())
        self.top.bind("<Control-s>", lambda e: self.guardar())
        self._armar()
        self._cargar_todo()
        _pintar_verde(self.top)
        msg = {"json": "Datos cargados de ofertas_datos.json.",
               "importado": "Importé las ofertas de tu página actual. Al guardar se crea ofertas_datos.json.",
               "nuevo": "No encontré la página actual; empiezo una nueva."}[origen]
        self.estado(msg)
        if self.top.winfo_screenwidth() < 1180 or self.top.winfo_screenheight() < 760:
            self.top.after(100, self._maximizar)       # pantallas chicas: a pantalla completa
        self.top.after(200, lambda: (self.top.lift(), self.top.focus_force()))

    def _maximizar(self):
        try:
            self.top.state("zoomed")
        except Exception:
            pass

    # ------------------------------------------------------------- armado
    def _armar(self):
        t = self.top
        t.grid_columnconfigure(0, weight=1)
        t.grid_rowconfigure(1, weight=1)

        # datos generales
        g = ctk.CTkFrame(t)
        g.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        g.grid_columnconfigure(1, weight=1)
        g.grid_columnconfigure(3, weight=1)
        self.v_titulo, self.v_vigencia, self.v_sucursales = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for i, (txt, var, campo) in enumerate((("Título:", self.v_titulo, "titulo"),
                                              ("Vigencia:", self.v_vigencia, "vigencia"))):
            ctk.CTkLabel(g, text=txt, font=("Segoe UI", 13, "bold")).grid(row=0, column=2 * i, padx=(10, 4), pady=6, sticky="e")
            e = ctk.CTkEntry(g, textvariable=var, font=("Segoe UI", 13))
            e.grid(row=0, column=2 * i + 1, sticky="ew", padx=(0, 10), pady=6)
            self._enlazar(e, var, lambda v, c=campo: self._poner_general(c, v))
        ctk.CTkLabel(g, text="Sucursales:", font=("Segoe UI", 13, "bold")).grid(row=1, column=0, padx=(10, 4), pady=(0, 8), sticky="e")
        e = ctk.CTkEntry(g, textvariable=self.v_sucursales, font=("Segoe UI", 13))
        e.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(0, 10), pady=(0, 8))
        self._enlazar(e, self.v_sucursales, lambda v: self._poner_general("sucursales", v))

        cuerpo = ctk.CTkFrame(t, fg_color="transparent")
        cuerpo.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        cuerpo.grid_columnconfigure(1, weight=1)
        cuerpo.grid_rowconfigure(0, weight=1)

        # secciones
        izq = ctk.CTkFrame(cuerpo, width=240)
        izq.grid(row=0, column=0, sticky="ns", padx=(0, 8))
        ctk.CTkLabel(izq, text="Días / secciones", font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=10, pady=(8, 4))
        self.lista = tk.Listbox(izq, font=("Segoe UI", 12), height=12, activestyle="none",
                                exportselection=False, selectbackground=VERDE, width=18)
        self.lista.pack(fill="both", expand=True, padx=10)
        self.lista.bind("<<ListboxSelect>>", self._al_elegir_seccion)
        fb = ctk.CTkFrame(izq, fg_color="transparent")
        fb.pack(fill="x", padx=10, pady=6)
        for i, (txt, cmd) in enumerate((("+ Agregar", self.agregar_seccion), ("Renombrar", self.renombrar_seccion),
                                        ("▲ Subir", lambda: self.mover_seccion(-1)), ("▼ Bajar", lambda: self.mover_seccion(1)))):
            ctk.CTkButton(fb, text=txt, command=cmd, width=92, height=30).grid(row=i // 2, column=i % 2, padx=2, pady=2)
        ctk.CTkButton(fb, text="Borrar sección", command=self.borrar_seccion, width=188, height=30,
                      fg_color=ROJO, hover_color="#8e0000").grid(row=2, column=0, columnspan=2, padx=2, pady=(2, 4))
        ctk.CTkLabel(izq, text="Volante (imagen, solo local):", text_color="gray40").pack(anchor="w", padx=10)
        self.v_volante = tk.StringVar()
        e = ctk.CTkEntry(izq, textvariable=self.v_volante, placeholder_text="volantes/lunes.jpg")
        e.pack(fill="x", padx=10, pady=(0, 10))
        self._enlazar(e, self.v_volante, self._poner_volante)

        # productos
        der = ctk.CTkFrame(cuerpo)
        der.grid(row=0, column=1, sticky="nsew")
        der.grid_columnconfigure(0, weight=1)
        der.grid_rowconfigure(2, weight=1)
        self.lbl_sec = ctk.CTkLabel(der, text="", font=("Segoe UI", 16, "bold"), anchor="w")
        self.lbl_sec.grid(row=0, column=0, sticky="ew", padx=12, pady=(8, 2))
        cab = ctk.CTkFrame(der, fg_color="transparent")
        cab.grid(row=1, column=0, sticky="ew", padx=12)
        ctk.CTkLabel(cab, text="#", width=28).pack(side="left")
        for n, (txt, w) in enumerate(self.COLS):
            ctk.CTkLabel(cab, text=txt, width=w, anchor="w", font=("Segoe UI", 12, "bold")).pack(side="left", padx=2)
            if n == 0:
                ctk.CTkLabel(cab, text="", width=28).pack(side="left", padx=1)   # lugar del botón 🔍
        self.filas = ctk.CTkScrollableFrame(der, fg_color="white")
        self.filas.grid(row=2, column=0, sticky="nsew", padx=8, pady=4)
        pie = ctk.CTkFrame(der, fg_color="transparent")
        pie.grid(row=3, column=0, sticky="ew", padx=10, pady=(0, 8))
        ctk.CTkButton(pie, text="+ Agregar producto", command=self.agregar_producto, fg_color=VERDE,
                      hover_color="#2E7D32", width=160).pack(side="left")
        ctk.CTkButton(pie, text="Buscar códigos faltantes", command=self.buscar_faltantes, width=180,
                      fg_color="#00695c", hover_color="#004d40").pack(side="left", padx=8)
        ctk.CTkLabel(pie, text="Código + Enter o 🔍 = nombre y precio de la base · ❐ duplicar · ✕ borrar · precio vacío = por confirmar",
                     text_color="gray45").pack(side="left", padx=4)

        # acciones
        acc = ctk.CTkFrame(t)
        acc.grid(row=2, column=0, sticky="ew", padx=10, pady=5)
        self.b_deshacer = ctk.CTkButton(acc, text="↶ Deshacer", command=self.deshacer, width=110, fg_color="gray50")
        self.b_deshacer.pack(side="left", padx=6, pady=8)
        ctk.CTkButton(acc, text="Vista previa", command=self.vista_previa, width=120).pack(side="left", padx=6)
        ctk.CTkButton(acc, text="Copiar código para Google Sites", command=self.copiar_google, width=230).pack(side="left", padx=6)
        ctk.CTkButton(acc, text="Nueva semana", command=self.nueva_semana, width=120, fg_color=TURQUESA,
                      hover_color="#00695C").pack(side="left", padx=6)
        ctk.CTkButton(acc, text="💾 Guardar", command=self.guardar, width=130, fg_color=VERDE,
                      hover_color="#2E7D32", font=("Segoe UI", 14, "bold")).pack(side="right", padx=8)

        sal = ctk.CTkFrame(t, fg_color="transparent")
        sal.grid(row=3, column=0, sticky="ew", padx=14)
        ctk.CTkLabel(sal, text="Se guarda en:", text_color="gray40").pack(side="left")
        self.lbl_carpeta = ctk.CTkLabel(sal, text="", text_color="gray25", anchor="w")
        self.lbl_carpeta.pack(side="left", padx=6)
        ctk.CTkButton(sal, text="Cambiar carpeta", command=self.cambiar_carpeta, width=120, height=24,
                      fg_color="gray60").pack(side="left", padx=6)
        self.lbl_estado = ctk.CTkLabel(t, text="", anchor="w", text_color="gray20")
        self.lbl_estado.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 8))

    def _enlazar(self, entry, var, poner):
        """Conecta un campo de texto: guarda 'deshacer' al empezar a escribir y aplica en vivo."""
        entry.bind("<FocusIn>", lambda e: self._empezar_edicion(), add="+")
        var.trace_add("write", lambda *a: None if self._cargando else poner(var.get()))

    # --------------------------------------------------------- historial
    def _foto(self):
        return copy.deepcopy(self.datos)

    def _empezar_edicion(self):
        self._pre = self._foto()

    def _antes_de_cambiar(self, foto=None):
        if foto is None:
            foto = self._pre if self._pre is not None else self._foto()
            self._pre = None
        self.historial.append(foto)
        del self.historial[:-60]
        self._marcar(True)

    def _antes_de_editar_texto(self):
        if self._pre is not None:          # primer cambio en este campo
            self._antes_de_cambiar(self._pre)
            self._pre = None
        self._marcar(True)

    def deshacer(self):
        if not self.historial:
            self.estado("No hay nada que deshacer.")
            return
        self.datos = self.historial.pop()
        self.sec = min(self.sec, max(0, len(self.datos["secciones"]) - 1))
        self._pre = None
        self._marcar(True)
        self._cargar_todo()
        self.estado("Se deshizo el último cambio.")

    def _marcar(self, hay):
        self.cambios = hay
        self.top.title("Editor de ofertas" + ("  •  (cambios sin guardar)" if hay else ""))

    def estado(self, txt, error=False):
        self.lbl_estado.configure(text=txt, text_color=ROJO if error else "gray20")

    # -------------------------------------------------------------- pintar
    def _cargar_todo(self):
        self._cargando = True
        try:
            self.v_titulo.set(self.datos["titulo"])
            self.v_vigencia.set(self.datos["vigencia"])
            self.v_sucursales.set(self.datos["sucursales"])
            self.lbl_carpeta.configure(text=self.carpeta)
        finally:
            self._cargando = False
        self._pintar_secciones()

    def _pintar_secciones(self):
        self.lista.delete(0, "end")
        for s in self.datos["secciones"]:
            self.lista.insert("end", f"{s['titulo'].split(':')[0][:28]}   ({len(s['productos'])})")
        if self.datos["secciones"]:
            self.sec = max(0, min(self.sec, len(self.datos["secciones"]) - 1))
            self.lista.selection_set(self.sec)
            self.lista.see(self.sec)
        self._pintar_productos()

    def _seccion(self):
        secs = self.datos["secciones"]
        return secs[self.sec] if secs else None

    def _pintar_productos(self):
        self._vars_filas = {}
        for w in self.filas.winfo_children():
            w.destroy()
        s = self._seccion()
        self._cargando = True
        self.v_volante.set(s.get("volante", "") if s else "")
        self._cargando = False
        if not s:
            self.lbl_sec.configure(text="(sin secciones: agrega una)")
            return
        self.lbl_sec.configure(text=f"{s['titulo']}   —   {len(s['productos'])} producto(s)")
        for i, p in enumerate(s["productos"]):
            self._fila(i, p)
        _pintar_verde(self.filas)
        if not s["productos"]:
            ctk.CTkLabel(self.filas, text="Esta sección no tiene productos. Usa \"+ Agregar producto\".",
                         text_color="gray45").pack(pady=20)

    def _fila(self, i, p):
        vars_fila = self._vars_filas[i] = {}
        f = ctk.CTkFrame(self.filas, fg_color="#f3f6f3" if i % 2 else "white")
        f.pack(fill="x", pady=1)
        ctk.CTkLabel(f, text=str(i + 1), width=28, text_color="gray45").pack(side="left")
        for (col, w), campo in zip(self.COLS, self.CAMPOS):
            var = tk.StringVar(value=texto_precio(p["precio"]) if campo == "precio" else p.get(campo, ""))
            e = ctk.CTkEntry(f, textvariable=var, width=w, font=("Segoe UI", 13),
                             placeholder_text={"precio": "por confirmar", "codigo": "—", "imagen": "imagenes/foto.png"}.get(campo, ""))
            e.pack(side="left", padx=2, pady=3)
            vars_fila[campo] = (var, e)
            if campo == "codigo":
                # Código + Enter (o 🔍) = nombre y precio de la base; al salir solo llena lo vacío.
                e.bind("<Return>", lambda ev: self._llenar_desde_codigo(i, explicito=True), add="+")
                e.bind("<FocusOut>", lambda ev: self._llenar_desde_codigo(i, explicito=False), add="+")
                ctk.CTkButton(f, text="🔍", command=lambda: self.buscar_codigo(i), width=28, height=28, font=("Segoe UI Symbol", 15),
                              fg_color="#00695c", hover_color="#004d40").pack(side="left", padx=1)
            e.bind("<FocusIn>", lambda ev: self._empezar_edicion(), add="+")
            if campo == "precio":
                var.trace_add("write", lambda *a, pr=p, v=var, en=e: self._poner_precio(pr, v, en))
                e.bind("<FocusOut>", lambda ev, pr=p, v=var, en=e: self._revisar_precio(pr, v, en), add="+")
            else:
                var.trace_add("write", lambda *a, pr=p, c=campo, v=var: self._poner_campo(pr, c, v.get()))
        for txt, cmd, color in (("▲", lambda: self.mover_producto(i, -1), None),
                                ("▼", lambda: self.mover_producto(i, 1), None),
                                ("❐", lambda: self.duplicar_producto(i), "gray55"),
                                ("✕", lambda: self.borrar_producto(i), ROJO)):
            kw = {"fg_color": color} if color else {}
            ctk.CTkButton(f, text=txt, command=cmd, width=28, height=28, **kw).pack(side="left", padx=1)

    # -------------------------------------------------------- edición en vivo
    def _poner_general(self, campo, valor):
        self._antes_de_editar_texto()
        self.datos[campo] = valor

    def _poner_volante(self, valor):
        s = self._seccion()
        if s is not None:
            self._antes_de_editar_texto()
            s["volante"] = valor.strip()

    def _poner_campo(self, p, campo, valor):
        if self._cargando:
            return
        self._antes_de_editar_texto()
        p[campo] = valor
        if campo == "codigo":
            p[campo] = valor.strip()

    def _poner_precio(self, p, var, entry):
        if self._cargando:
            return
        ok, v = precio_desde_texto(var.get())
        if ok:
            self._antes_de_editar_texto()
            p["precio"] = v
            entry.configure(border_color=("#979DA2", "#565B5E"))
            self.estado("")
        else:
            entry.configure(border_color=ROJO)
            self.estado(f"Precio no válido: \"{var.get()}\". Escribe solo el número (ej. 19.50) o déjalo vacío.", True)

    def _revisar_precio(self, p, var, entry):
        ok, _ = precio_desde_texto(var.get())
        if not ok:                       # al salir del campo, regresa al último precio bueno
            self._cargando = True
            var.set(texto_precio(p["precio"]))
            self._cargando = False
            entry.configure(border_color=("#979DA2", "#565B5E"))
            self.estado("Precio no válido; se dejó el anterior.", True)

    # ----------------------------------------------------------- secciones
    def _al_elegir_seccion(self, _e=None):
        sel = self.lista.curselection()
        if sel and sel[0] != self.sec:
            self.sec = sel[0]
            self._pintar_productos()

    def agregar_seccion(self):
        t = simpledialog.askstring("Nueva sección", "Nombre de la sección (ej. Domingo, o Paquete ahorro: ...):",
                                   parent=self.top)
        if not t or not t.strip():
            return
        self._antes_de_cambiar(self._foto())
        ids = {s["id"] for s in self.datos["secciones"]}
        self.datos["secciones"].insert(self.sec + 1 if self.datos["secciones"] else 0,
                                       {"id": gen.id_de(t, ids), "titulo": t.strip(), "volante": "", "productos": []})
        self.sec = self.sec + 1 if len(self.datos["secciones"]) > 1 else 0
        self._pintar_secciones()
        self.estado(f"Sección \"{t.strip()}\" agregada.")

    def renombrar_seccion(self):
        s = self._seccion()
        if not s:
            return
        t = simpledialog.askstring("Renombrar sección", "Nuevo nombre:", initialvalue=s["titulo"], parent=self.top)
        if not t or not t.strip() or t.strip() == s["titulo"]:
            return
        self._antes_de_cambiar(self._foto())
        s["titulo"] = t.strip()
        self._pintar_secciones()

    def borrar_seccion(self):
        s = self._seccion()
        if not s:
            return
        if not messagebox.askyesno("Borrar sección", f"¿Borrar la sección \"{s['titulo']}\" con sus "
                                   f"{len(s['productos'])} producto(s)?\n(Se puede deshacer.)", parent=self.top):
            return
        self._antes_de_cambiar(self._foto())
        del self.datos["secciones"][self.sec]
        self.sec = max(0, self.sec - 1)
        self._pintar_secciones()
        self.estado("Sección borrada. Si fue error, usa Deshacer.")

    def mover_seccion(self, d):
        secs, i = self.datos["secciones"], self.sec
        if not secs or not 0 <= i + d < len(secs):
            return
        self._antes_de_cambiar(self._foto())
        secs[i], secs[i + d] = secs[i + d], secs[i]
        self.sec = i + d
        self._pintar_secciones()

    # ----------------------------------------------------------- productos
    def agregar_producto(self):
        s = self._seccion()
        if not s:
            messagebox.showinfo("Agregar producto", "Primero agrega una sección.", parent=self.top)
            return
        self._antes_de_cambiar(self._foto())
        s["productos"].append({"codigo": "", "nombre": "", "detalle": "", "precio": None, "ahorro": "", "imagen": ""})
        self._pintar_secciones()
        self.top.after(100, self._enfocar_ultimo)

    def _enfocar_ultimo(self):
        try:
            self.filas._parent_canvas.yview_moveto(1.0)
            fila = self.filas.winfo_children()[-1]
            [w for w in fila.winfo_children() if isinstance(w, ctk.CTkEntry)][0].focus_set()
        except Exception:
            pass

    def duplicar_producto(self, i):
        s = self._seccion()
        self._antes_de_cambiar(self._foto())
        s["productos"].insert(i + 1, copy.deepcopy(s["productos"][i]))
        self._pintar_secciones()

    def borrar_producto(self, i):
        s = self._seccion()
        p = s["productos"][i]
        if not messagebox.askyesno("Borrar producto", f"¿Borrar \"{p['nombre'] or '(sin nombre)'}\"?",
                                   parent=self.top):
            return
        self._antes_de_cambiar(self._foto())
        del s["productos"][i]
        self._pintar_secciones()

    def mover_producto(self, i, d):
        ps = self._seccion()["productos"]
        if not 0 <= i + d < len(ps):
            return
        self._antes_de_cambiar(self._foto())
        ps[i], ps[i + d] = ps[i + d], ps[i]
        self._pintar_productos()

    # ------------------------------------------------------------- acciones
    def _foco_fuera(self):
        """Saca el foco del campo actual para que se valide el precio."""
        try:
            self.top.focus_set()
            self.top.update_idletasks()
        except Exception:
            pass

    def vista_previa(self):
        self._foco_fuera()
        ruta = html_vista_previa(self.datos, self.carpeta)
        webbrowser.open(pathlib.Path(ruta).as_uri())
        self.estado("Vista previa abierta en tu navegador (no se guardó nada).")

    def copiar_google(self):
        self._foco_fuera()
        html = gen.generar_html(self.datos, con_volantes=False)
        self.top.clipboard_clear()
        self.top.clipboard_append(html)
        self.top.update()
        self.estado("Código copiado al portapapeles.")
        messagebox.showinfo("Copiar código para Google Sites", PASOS_GOOGLE, parent=self.top)

    def guardar(self):
        self._foco_fuera()
        sin_precio = sum(1 for s in self.datos["secciones"] for p in s["productos"] if p["precio"] is None)
        vacios = sum(1 for s in self.datos["secciones"] for p in s["productos"] if not p["nombre"].strip())
        if vacios and not messagebox.askyesno("Guardar", f"Hay {vacios} producto(s) sin nombre. ¿Guardar así?",
                                              parent=self.top):
            return
        try:
            escritos, resp = guardar_html(self.datos, self.carpeta)
            guardar_json(self.datos, self.carpeta, base_productos=self.ruta_db)
        except Exception as ex:
            messagebox.showerror("Guardar", f"No pude guardar:\n{ex}", parent=self.top)
            return
        self._marcar(False)
        txt = f"Guardado en {self.carpeta}."
        if resp:
            txt += f"  Respaldo: respaldos\\{os.path.basename(resp[0])}"
        if not escritos:
            txt = "No había cambios en las páginas; se guardaron los datos."
        if sin_precio:
            txt += f"  ({sin_precio} con precio por confirmar)"
        self.estado(txt)

    # -------------------------------------------------------- códigos
    def _poner_base(self, ruta):
        self.ruta_db = ruta
        self._marcar(True)              # se recuerda al guardar

    def _asignar_codigo(self, p, codigo, explicito=True):
        """Solo se llama cuando Aris eligió un producto en la lista. Pone el código
        y también el nombre y precio de la base (con 'Buscar códigos faltantes'
        solo llena nombre/precio si estaban vacíos)."""
        if not any(p is q for s in self.datos["secciones"] for q in s["productos"]):
            self.estado("Ese producto ya no está (¿usaste Deshacer?). Busca de nuevo.", True)
            return
        try:
            r = bp.producto_por_codigo(self.ruta_db, codigo)
        except Exception:
            r = None
        cambios = self._cambios_de_base(p, r, explicito) if r else {}
        if p.get("codigo", "") != codigo:
            cambios["codigo"] = codigo
        if not cambios:
            return
        self._antes_de_cambiar(self._foto())
        p.update(cambios)
        self._pintar_secciones()
        self.estado(f"Código {codigo} puesto a \"{p['nombre'] or '(sin nombre)'}\"" +
                    (f" — {texto_precio(p['precio'])}" if p.get("precio") is not None else "") + ".")

    @staticmethod
    def _cambios_de_base(p, r, explicito):
        """Qué cambia en el producto 'p' con los datos de la base r=(codigo, nombre, precio)."""
        cod, nom, pre = r
        nuevo = {}
        if nom and (explicito or not p.get("nombre", "").strip()):
            nuevo["nombre"] = nom
        try:
            pre = round(float(pre), 2) if pre is not None else None
        except (TypeError, ValueError):
            pre = None
        if pre is not None and pre > 0 and (explicito or p.get("precio") is None):
            nuevo["precio"] = pre
        if cod and not bp._cientifico(cod) and cod != p.get("codigo"):
            nuevo["codigo"] = cod                 # deja el código como está en la base
        return {k: v for k, v in nuevo.items() if p.get(k) != v}

    def _llenar_desde_codigo(self, i, explicito=False):
        """Busca el código escrito en la fila i y llena nombre y precio con la base.
        explicito (Enter o 🔍): sobrescribe. Al salir del campo: solo llena lo vacío."""
        s = self._seccion()
        if not s or not (0 <= i < len(s["productos"])):
            return
        p = s["productos"][i]
        cod = str(p.get("codigo", "")).strip()
        fila = self._vars_filas.get(i, {})
        ent = fila.get("codigo", (None, None))[1]
        normal = ("#979DA2", "#565B5E")
        if not cod:
            if ent is not None:
                ent.configure(border_color=normal)
            return
        try:
            r = bp.producto_por_codigo(self.ruta_db, cod)
        except Exception as ex:
            self.estado(f"No pude abrir la base de productos: {ex}", True)
            return
        if r is None:
            if ent is not None:
                ent.configure(border_color=ROJO)
            self.estado(f"Código no encontrado: {cod}", True)
            return
        if ent is not None:
            ent.configure(border_color=normal)
        cambios = self._cambios_de_base(p, r, explicito)
        if cambios:
            self._antes_de_cambiar(self._foto())
            p.update(cambios)
            self._cargando = True
            try:
                for campo, v in cambios.items():
                    if campo in fila:
                        var, en = fila[campo]
                        var.set(texto_precio(v) if campo == "precio" else v)
                        if campo == "precio":
                            en.configure(border_color=normal)
            finally:
                self._cargando = False
        txt = f"Cód. {r[0]}: {r[1]}" + (f" — ${float(r[2]):,.2f}" if r[2] is not None else "")
        if not explicito and (p.get("nombre") != r[1]):
            txt += "   (se dejó lo que ya tenías; Enter o 🔍 para usar los datos de la base)"
        self.estado(txt)

    def _abrir_buscador(self, prods, explicito=True):
        if ctk is None or not prods:
            return
        w = getattr(self, "_buscador", None)
        if w is not None and w.top.winfo_exists():
            w.top.destroy()
        pend = [(p["nombre"], (p["nombre"] or "(sin nombre)") + (f"   ·   {p['detalle']}" if p.get("detalle") else ""))
                for p in prods]
        self._buscador = bp.BuscadorCodigo(self.top, self.ruta_db, pend,
                                           lambda k, cod: self._asignar_codigo(prods[k], cod, explicito),
                                           self._poner_base)

    def buscar_codigo(self, i):
        self._foco_fuera()
        s = self._seccion()
        if s and 0 <= i < len(s["productos"]):
            if str(s["productos"][i].get("codigo", "")).strip():
                self._llenar_desde_codigo(i, explicito=True)     # ya hay código: trae nombre y precio
            else:
                self._abrir_buscador([s["productos"][i]])       # sin código: buscar por nombre

    def buscar_faltantes(self):
        self._foco_fuera()
        prods = [p for s in self.datos["secciones"] for p in s["productos"]
                 if not str(p.get("codigo", "")).strip() and p["nombre"].strip()]
        if not prods:
            messagebox.showinfo("Buscar códigos faltantes", "Todos los productos con nombre ya tienen código.",
                                parent=self.top)
            return
        self._abrir_buscador(prods, explicito=False)       # no pisa nombres/precios ya escritos

    def cambiar_carpeta(self):
        c = filedialog.askdirectory(title="Carpeta donde se guardan las páginas de ofertas",
                                    initialdir=self.carpeta if os.path.isdir(self.carpeta) else BASE,
                                    parent=self.top)
        if c:
            self.carpeta = os.path.normpath(c)
            self.lbl_carpeta.configure(text=self.carpeta)
            self._marcar(True)

    def nueva_semana(self):
        v = simpledialog.askstring("Nueva semana", "Nueva vigencia:", initialvalue=self.datos["vigencia"],
                                   parent=self.top)
        if v is None:
            return
        vaciar = messagebox.askyesno("Nueva semana", "¿Dejar todos los precios vacíos (\"por confirmar\") "
                                     "para llenarlos de nuevo?\n\nSí = vaciar precios y ahorros\n"
                                     "No = conservar los precios", parent=self.top)
        self._antes_de_cambiar(self._foto())
        self.datos = nueva_semana(self.datos, v.strip(), vaciar)
        self._cargar_todo()
        self.estado("Nueva semana lista. Revisa y pulsa Guardar." + (" Precios vaciados." if vaciar else ""))

    def cerrar(self):
        if self.cambios:
            r = messagebox.askyesnocancel("Cambios sin guardar", "Tienes cambios sin guardar.\n¿Guardarlos antes de cerrar?",
                                          parent=self.top)
            if r is None:
                return
            if r:
                self.guardar()
                if self.cambios:
                    return
        _instancia["win"] = None
        self.top.destroy()
