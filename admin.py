# -*- coding: utf-8 -*-
"""Sección de administrador (oculta) del Sistema de Etiquetas.

- Un texto discreto "Administrador" abajo de la ventana.
- Pide la contraseña; la SAL y el HASH (pbkdf2) están en clave_admin.dat (no se
  sube a GitHub), nunca la contraseña en texto.
- Abre "Herramientas de administrador". Para agregar una herramienta nueva,
  basta con agregar una línea a HERRAMIENTAS (titulo, descripcion, funcion).
"""
import hashlib
import hmac
import json
import os
import sys
import tkinter as tk
from tkinter import messagebox

try:
    import customtkinter as ctk
except Exception:
    ctk = None

_VUELTAS = 200_000


def _ruta_clave():
    """clave_admin.dat: junto al .exe, dentro del programa compilado o junto a admin.py."""
    candidatos = []
    if getattr(sys, "frozen", False):
        candidatos.append(os.path.join(os.path.dirname(sys.executable), "clave_admin.dat"))
    if getattr(sys, "_MEIPASS", None):
        candidatos.append(os.path.join(sys._MEIPASS, "clave_admin.dat"))
    candidatos.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "clave_admin.dat"))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return None


def _cargar_clave():
    """(sal, hash, vueltas) leídos de clave_admin.dat, o None si no está."""
    ruta = _ruta_clave()
    if not ruta:
        return None
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            d = json.load(f)
        return bytes.fromhex(d["sal"]), bytes.fromhex(d["hash"]), int(d.get("vueltas", _VUELTAS))
    except Exception:
        return None


def verificar(clave):
    """True si la contraseña es la correcta (distingue mayúsculas)."""
    k = _cargar_clave()
    if k is None:
        return False
    sal, hash_ok, vueltas = k
    h = hashlib.pbkdf2_hmac("sha256", str(clave).encode("utf-8"), sal, vueltas)
    return hmac.compare_digest(h, hash_ok)


# --------------------------------------------------------------- herramientas
def _abrir_editor_ofertas(padre):
    import editor_ofertas
    editor_ofertas.abrir(padre)


def _abrir_clave_supervisor(padre):
    from logica import supervisor
    supervisor.abrir_configurar_clave(padre)


HERRAMIENTAS = [
    # (título del botón, descripción corta, función que recibe la ventana padre)
    ("Editor de ofertas", "Cambia productos, precios y días de la página de ofertas", _abrir_editor_ofertas),
    ("Clave de supervisor", "Crea o cambia la clave para confirmar mermas, uso interno y asistencia", _abrir_clave_supervisor),
]


# ------------------------------------------------------------------- widgets
def _top(padre):
    return ctk.CTkToplevel(padre) if ctk else tk.Toplevel(padre)


VERDE = "#1B5E20"          # morado_intenso de config.json (paleta verde)
VERDE_BOTON = "#2E7D32"    # violeta_brillante


def _boton(padre, texto, cmd, **kw):
    if ctk:
        kw.setdefault("fg_color", VERDE_BOTON)
        kw.setdefault("hover_color", VERDE)
        return ctk.CTkButton(padre, text=texto, command=cmd, **kw)
    return tk.Button(padre, text=texto, command=cmd)


def _al_frente(win):
    win.lift()
    win.focus_force()
    win.after(200, win.lift)


def agregar_enlace(padre, root, **grid):
    """Pone el texto 'Administrador' (gris, chiquito, clicable) en 'padre'."""
    if ctk:
        lbl = ctk.CTkLabel(padre, text="Administrador", text_color="gray55",
                           font=("Segoe UI", 10), cursor="hand2", height=14)
    else:
        lbl = tk.Label(padre, text="Administrador", fg="gray55", font=("Segoe UI", 8), cursor="hand2")
    lbl.grid(**grid)
    lbl.bind("<Button-1>", lambda e: pedir_contrasena(root))
    lbl.bind("<Enter>", lambda e: lbl.configure(text_color="gray35") if ctk else lbl.configure(fg="gray35"))
    lbl.bind("<Leave>", lambda e: lbl.configure(text_color="gray55") if ctk else lbl.configure(fg="gray55"))
    return lbl


_abierta = {"panel": None}


def pedir_contrasena(root):
    if _abierta["panel"] is not None and _abierta["panel"].winfo_exists():
        _al_frente(_abierta["panel"])
        return
    win = _top(root)
    win.title("Administrador")
    win.geometry("340x170")
    win.resizable(False, False)
    win.transient(root)
    if ctk:
        ctk.CTkLabel(win, text="Contraseña de administrador:", font=("Segoe UI", 14)).pack(pady=(18, 6))
        ent = ctk.CTkEntry(win, show="*", width=240, font=("Segoe UI", 14))
        msg = ctk.CTkLabel(win, text="", text_color="#c62828")
    else:
        tk.Label(win, text="Contraseña de administrador:").pack(pady=(18, 6))
        ent = tk.Entry(win, show="*", width=30)
        msg = tk.Label(win, text="", fg="#c62828")
    ent.pack()
    msg.pack(pady=2)

    def entrar(_e=None):
        clave = ent.get()
        ent.delete(0, "end")
        if _cargar_clave() is None:
            msg.configure(text="Falta el archivo clave_admin.dat.")
            win.bell()
        elif verificar(clave):
            win.destroy()
            abrir_panel(root)
        else:
            msg.configure(text="Contraseña incorrecta.")
            win.bell()
    fila = tk.Frame(win) if not ctk else ctk.CTkFrame(win, fg_color="transparent")
    fila.pack(pady=6)
    _boton(fila, "Entrar", entrar, width=110).pack(side="left", padx=6)
    _boton(fila, "Cancelar", win.destroy, width=110, fg_color="gray60").pack(side="left", padx=6)
    ent.bind("<Return>", entrar)
    win.bind("<Escape>", lambda e: win.destroy())
    win.after(150, lambda: (_al_frente(win), ent.focus_set()))
    try:
        win.grab_set()
    except Exception:
        pass


def abrir_panel(root):
    win = _top(root)
    _abierta["panel"] = win
    win.title("Herramientas de administrador")
    win.geometry(f"460x{140 + 90 * len(HERRAMIENTAS)}")
    if ctk:
        ctk.CTkLabel(win, text="Herramientas de administrador", font=("Segoe UI", 20, "bold")).pack(pady=(18, 4))
        ctk.CTkLabel(win, text="Elige una herramienta", text_color="gray45").pack(pady=(0, 10))
    else:
        tk.Label(win, text="Herramientas de administrador", font=("Segoe UI", 16, "bold")).pack(pady=12)
    for titulo, desc, fn in HERRAMIENTAS:
        b = _boton(win, f"{titulo}\n{desc}", lambda f=fn: f(win), height=64, width=400,
                   font=("Segoe UI", 15)) if ctk else _boton(win, f"{titulo}\n{desc}", lambda f=fn: f(win))
        b.pack(pady=6, padx=20, fill="x")
    _boton(win, "Cerrar", win.destroy, width=120, fg_color="gray60").pack(pady=(10, 14))
    win.after(150, lambda: _al_frente(win))
    return win
