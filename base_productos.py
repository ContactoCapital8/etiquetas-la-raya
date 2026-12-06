# -*- coding: utf-8 -*-
"""Búsqueda de códigos de producto en la base del sistema de etiquetas.

La base se abre SIEMPRE en solo lectura (sqlite uri 'file:...?mode=ro'):
este módulo nunca escribe en ella.
"""
import os
import re
import sqlite3
import pathlib
import unicodedata
from decimal import Decimal, InvalidOperation
import tkinter as tk
from tkinter import messagebox, filedialog

try:
    import customtkinter as ctk
except Exception:
    ctk = None

import sys

# Base del propio programa (la de la carpeta del .exe o de main.py).
# Solo se lee: se abre con 'file:...?mode=ro'.
BASE_DEFECTO = os.path.join(
    os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__)),
    "sistema_laraya.db")
MAX_RESULTADOS = 150

_cache = {"clave": None, "filas": []}


def limpiar(t):
    """Quita espacios raros (\\xa0) y espacios dobles."""
    return re.sub(r"\s+", " ", str(t or "").replace("\xa0", " ")).strip()


def normal(t):
    """Minúsculas y sin acentos, para comparar."""
    t = unicodedata.normalize("NFKD", limpiar(t).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def palabras(t):
    return [w for w in re.split(r"[^0-9a-zñ]+", normal(t)) if w]


def abrir_solo_lectura(ruta):
    uri = pathlib.Path(ruta).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def cargar_productos(ruta):
    """Lista de (codigo, nombre, nombre_normal, precio). Se guarda en memoria."""
    if not ruta or not os.path.isfile(ruta):
        raise FileNotFoundError(f"No encuentro la base de productos:\n{ruta}")
    st = os.stat(ruta)
    clave = (os.path.abspath(ruta), st.st_mtime, st.st_size)
    if _cache["clave"] == clave:
        return _cache["filas"]
    con = abrir_solo_lectura(ruta)
    try:
        cols = {r[1].lower() for r in con.execute("PRAGMA table_info(Productos)")}
        if not {"codigo", "nombre"} <= cols:
            raise ValueError("La base no tiene la tabla Productos con columnas codigo y nombre.")
        precio = "precio_unitario" if "precio_unitario" in cols else "NULL"
        filas = []
        for cod, nom, pre in con.execute(f"SELECT codigo, nombre, {precio} FROM Productos"):
            cod, nom = limpiar(cod), limpiar(nom)
            if cod or nom:
                filas.append((cod, nom, normal(nom), pre))
    finally:
        con.close()
    _cache.update(clave=clave, filas=filas)
    return filas


_SCI = re.compile(r"^(\d+)(?:\.(\d+))?E\+?(\d+)$")


def _sin_espacios(c):
    return re.sub(r"\s+", "", str(c if c is not None else "").replace("\xa0", "")).upper()


def _cientifico(c):
    """'7.50648E+12' -> (7506480000000, 6 cifras). Si no es notación científica: None."""
    m = _SCI.match(_sin_espacios(c))
    if not m:
        return None
    try:
        v = int(Decimal(m.group(0)))
    except (InvalidOperation, ValueError):
        return None
    cifras = len((m.group(1) + (m.group(2) or "")).lstrip("0")) or 1
    return v, cifras


def clave_codigo(c):
    """Forma comparable de un código: sin espacios, mayúsculas, sin ceros a la
    izquierda, sin '.0' y sin notación científica (7.50648E+12 -> 7506480000000)."""
    t = _sin_espacios(c)
    sci = _cientifico(t)
    if sci:
        t = str(sci[0])
    elif re.fullmatch(r"\d+\.0+", t):
        t = t.split(".")[0]
    if t.isdigit():
        t = t.lstrip("0") or "0"
    return t


def _casi_igual(sci, numero):
    """¿'numero' (solo dígitos) redondeado a las cifras de 'sci' da lo mismo?"""
    v, cifras = sci
    n = int(numero)
    quitar = len(str(n)) - cifras
    return quitar > 0 and len(str(n)) == len(str(v)) and round(n, -quitar) == v


def producto_por_codigo(ruta, codigo):
    """(codigo, nombre, precio_unitario) del producto con ese código, o None.
    Acepta espacios, ceros a la izquierda, mayúsculas/minúsculas y notación
    científica de Excel (en lo escrito o en la base). Solo lectura."""
    filas = cargar_productos(ruta)
    if _cache.get("indice_de") is not filas:
        idx = {}
        for cod, nom, _nn, pre in filas:
            idx.setdefault(clave_codigo(cod), (cod, nom, pre))
        _cache.update(indice=idx, indice_de=filas,
                      cientificos=[(_cientifico(cod), (cod, nom, pre)) for cod, nom, _nn, pre in filas
                                   if _cientifico(cod)])
    k = clave_codigo(codigo)
    if not k:
        return None
    r = _cache["indice"].get(k)
    if r:
        return r
    # Códigos que Excel guardó como 7.50648E+12: se comparan redondeando (solo si hay uno).
    sci = _cientifico(codigo)
    if sci:
        cand = [(cod, nom, pre) for cod, nom, _nn, pre in filas
                if _sin_espacios(cod).isdigit() and _casi_igual(sci, _sin_espacios(cod))]
    elif k.isdigit():
        cand = [r for s, r in _cache["cientificos"] if _casi_igual(s, k)]
    else:
        cand = []
    return cand[0] if len(cand) == 1 else None


def buscar(productos, texto, maximo=MAX_RESULTADOS):
    """Busca por palabras (sin acentos ni mayúsculas). Primero los que tienen
    todas las palabras; si no hay, los que tienen más palabras. Un número
    también se compara contra el código."""
    ws = palabras(texto)
    if not ws:
        return []
    fuertes = [w for w in ws if len(w) > 1 or w.isdigit()] or ws   # "g", "c" no cuentan
    ws = fuertes
    res = []
    kt = clave_codigo(texto)
    for cod, nom, nn, pre in productos:
        hits = sum(1 for w in ws if w in nn)
        cod_hit = (len(ws) == 1 and cod.lower() == ws[0]) or clave_codigo(cod) == kt
        if hits or cod_hit:
            todas = hits == len(ws)
            empieza = nn.startswith(ws[0])
            res.append(((0 if cod_hit else 1, 0 if todas else 1, -hits, 0 if empieza else 1, len(nn), nn),
                        (cod, nom, pre, todas or cod_hit)))
    res.sort(key=lambda x: x[0])
    completos = [r[1] for r in res if r[1][3]]
    return (completos or [r[1] for r in res])[:maximo]


def _precio(p):
    try:
        return f"${float(p):,.2f}"
    except (TypeError, ValueError):
        return ""


# ====================================================================== UI
class BuscadorCodigo:
    """Ventana para elegir un código. Nunca asigna sola: llama a
    al_elegir(codigo) solo cuando Aris elige uno y pulsa 'Usar este código'.

    pendientes: lista de (texto_buscar, etiqueta) para recorrer varios
    productos ('Buscar códigos faltantes'); al_elegir(indice, codigo).
    """

    def __init__(self, padre, ruta_db, pendientes, al_elegir, al_cambiar_base=None):
        self.ruta = ruta_db
        self.pend = pendientes
        self.i = 0
        self.al_elegir = al_elegir
        self.al_cambiar_base = al_cambiar_base
        self.resultados = []
        self.productos = []
        self._tarea = None

        t = self.top = ctk.CTkToplevel(padre)
        t.title("Buscar código de producto")
        t.geometry("720x520")
        t.minsize(560, 400)
        t.transient(padre)
        t.grid_columnconfigure(0, weight=1)
        t.grid_rowconfigure(3, weight=1)

        self.lbl_prod = ctk.CTkLabel(t, text="", font=("Segoe UI", 15, "bold"), anchor="w", justify="left")
        self.lbl_prod.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))
        fb = ctk.CTkFrame(t, fg_color="transparent")
        fb.grid(row=1, column=0, sticky="ew", padx=12)
        fb.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(fb, text="Buscar:").grid(row=0, column=0, padx=(0, 6))
        self.v_buscar = tk.StringVar()
        self.e_buscar = ctk.CTkEntry(fb, textvariable=self.v_buscar, font=("Segoe UI", 13))
        self.e_buscar.grid(row=0, column=1, sticky="ew")
        self.v_buscar.trace_add("write", lambda *a: self._programar())
        ctk.CTkLabel(t, text="Escribe palabras del nombre (ej. \"clavel 360\") o el código. "
                             "Elige uno de la lista; no se asigna nada solo.",
                     text_color="gray40", anchor="w").grid(row=2, column=0, sticky="ew", padx=12, pady=(2, 4))

        caja = tk.Frame(t)
        caja.grid(row=3, column=0, sticky="nsew", padx=12)
        caja.grid_columnconfigure(0, weight=1)
        caja.grid_rowconfigure(0, weight=1)
        self.lista = tk.Listbox(caja, font=("Consolas", 11), activestyle="none", exportselection=False,
                                selectbackground="#1B5E20")
        self.lista.grid(row=0, column=0, sticky="nsew")
        sb = tk.Scrollbar(caja, command=self.lista.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.lista.configure(yscrollcommand=sb.set)
        self.lista.bind("<Double-Button-1>", lambda e: self.usar())
        self.lista.bind("<Return>", lambda e: self.usar())

        self.lbl_info = ctk.CTkLabel(t, text="", anchor="w", text_color="gray30")
        self.lbl_info.grid(row=4, column=0, sticky="ew", padx=12, pady=(4, 0))

        bb = ctk.CTkFrame(t, fg_color="transparent")
        bb.grid(row=5, column=0, sticky="ew", padx=12, pady=8)
        ctk.CTkButton(bb, text="Usar este código", command=self.usar, fg_color="#1B5E20",
                      hover_color="#2E7D32", width=150).pack(side="left")
        if len(self.pend) > 1:
            ctk.CTkButton(bb, text="Saltar", command=self.siguiente, width=90, fg_color="gray50").pack(side="left", padx=6)
        ctk.CTkButton(bb, text="Cerrar", command=self.top.destroy, width=90, fg_color="gray60").pack(side="left", padx=6)
        ctk.CTkButton(bb, text="Elegir otra base…", command=self.elegir_base, width=140,
                      fg_color="gray45").pack(side="right")

        t.bind("<Escape>", lambda e: self.top.destroy())
        t.bind("<Down>", lambda e: self._mover(1))
        t.bind("<Up>", lambda e: self._mover(-1))
        self._cargar_base()
        self._mostrar_actual()
        t.after(150, lambda: (t.lift(), t.focus_force(), self.e_buscar.focus_set(), self.e_buscar.select_range(0, "end")))

    # ------------------------------------------------------------------
    def _cargar_base(self):
        try:
            self.productos = cargar_productos(self.ruta)
            self.lbl_info.configure(text=f"Base (solo lectura): {self.ruta}   —   {len(self.productos)} productos",
                                    text_color="gray30")
        except Exception as ex:
            self.productos = []
            self.lbl_info.configure(text=f"No pude abrir la base: {ex}", text_color="#c62828")

    def _mostrar_actual(self):
        texto, etiqueta = self.pend[self.i]
        pre = f"Producto {self.i + 1} de {len(self.pend)}:  " if len(self.pend) > 1 else "Producto:  "
        self.lbl_prod.configure(text=pre + etiqueta)
        self.v_buscar.set(texto)
        self._buscar()

    def _programar(self):
        if self._tarea:
            self.top.after_cancel(self._tarea)
        self._tarea = self.top.after(200, self._buscar)

    def _buscar(self):
        self._tarea = None
        self.resultados = buscar(self.productos, self.v_buscar.get())
        self.lista.delete(0, "end")
        for cod, nom, pre, _ in self.resultados:
            self.lista.insert("end", f"{cod:>8}   {nom[:58]:<58} {_precio(pre):>10}")
        if self.resultados:
            self.lista.selection_set(0)
        elif self.productos:
            self.lista.insert("end", "   (sin coincidencias: prueba con menos palabras)")

    def _mover(self, d):
        if not self.resultados:
            return
        sel = self.lista.curselection()
        i = max(0, min(len(self.resultados) - 1, (sel[0] if sel else -1) + d))
        self.lista.selection_clear(0, "end")
        self.lista.selection_set(i)
        self.lista.see(i)

    def usar(self):
        sel = self.lista.curselection()
        if not sel or sel[0] >= len(self.resultados):
            messagebox.showinfo("Buscar código", "Primero elige un producto de la lista.", parent=self.top)
            return
        cod = self.resultados[sel[0]][0]
        self.al_elegir(self.i, cod)
        self.siguiente()

    def siguiente(self):
        self.i += 1
        if self.i >= len(self.pend):
            self.top.destroy()
        else:
            self._mostrar_actual()

    def elegir_base(self):
        r = filedialog.askopenfilename(title="Base de productos (.db)", parent=self.top,
                                       initialdir=os.path.dirname(self.ruta) if self.ruta else None,
                                       filetypes=[("Base SQLite", "*.db *.sqlite *.sqlite3"), ("Todos", "*.*")])
        if r:
            self.ruta = os.path.normpath(r)
            if self.al_cambiar_base:
                self.al_cambiar_base(self.ruta)
            self._cargar_base()
            self._buscar()
