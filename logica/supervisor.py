# -*- coding: utf-8 -*-
"""Clave de supervisor (separada de la de Administrador).

Se guarda únicamente como sal + hash PBKDF2-HMAC-SHA256 en clave_supervisor.dat,
junto al ejecutable (o en LARAYA_CARPETA_DATOS durante pruebas).
Se crea o cambia solo desde el panel de Administrador.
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
ARCHIVO_CLAVE = "clave_supervisor.dat"

# Clave inicial de fábrica, solo como hash con sal. Se usa si todavía no hay clave_supervisor.dat.
_CLAVE_INICIAL = ("dbb216f6f9a6024efd780ced0a18260f", "7cd8793103d1e4c7586bff17a0c7c5f5600c553cc7e83324c3a9306a009efbe4", _VUELTAS)


def obtener_ruta_datos():
    """Carpeta donde viven las bases de datos y archivos de datos del usuario."""
    override = os.environ.get("LARAYA_CARPETA_DATOS", "").strip()
    if override:
        os.makedirs(override, exist_ok=True)
        return override
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ruta_clave_supervisor():
    return os.path.join(obtener_ruta_datos(), ARCHIVO_CLAVE)


def existe_clave():
    return _cargar_clave() is not None


def _cargar_clave():
    ruta = ruta_clave_supervisor()
    if not os.path.exists(ruta):
        return bytes.fromhex(_CLAVE_INICIAL[0]), bytes.fromhex(_CLAVE_INICIAL[1]), _CLAVE_INICIAL[2]
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            d = json.load(f)
        return bytes.fromhex(d["sal"]), bytes.fromhex(d["hash"]), int(d.get("vueltas", _VUELTAS))
    except Exception:
        return None


def guardar_clave(nueva_clave):
    """Guarda el hash con sal de la nueva clave de supervisor. Nunca guarda texto plano."""
    clave = str(nueva_clave or "")
    if len(clave) < 4:
        raise ValueError("La clave de supervisor debe tener al menos 4 caracteres.")
    sal = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, _VUELTAS)
    datos = {"sal": sal.hex(), "hash": h.hex(), "vueltas": _VUELTAS}
    ruta = ruta_clave_supervisor()
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2)


def verificar(clave):
    """True si la clave coincide (distingue mayúsculas)."""
    k = _cargar_clave()
    if k is None:
        return False
    sal, hash_ok, vueltas = k
    h = hashlib.pbkdf2_hmac("sha256", str(clave).encode("utf-8"), sal, vueltas)
    return hmac.compare_digest(h, hash_ok)


def abrir_configurar_clave(padre):
    """Ventana para que el Administrador cree o cambie la clave de supervisor."""
    win = ctk.CTkToplevel(padre) if ctk else tk.Toplevel(padre)
    win.title("Clave de supervisor")
    win.geometry("400x290")
    win.resizable(False, False)
    win.transient(padre)

    if not os.path.exists(ruta_clave_supervisor()):
        estado = "Se está usando la clave inicial de fábrica. Aquí puedes cambiarla por una propia."
    elif existe_clave():
        estado = "Ya hay una clave configurada. Aquí puedes cambiarla."
    else:
        estado = "No se pudo leer la clave guardada. Crea una nueva aquí."
    if ctk:
        ctk.CTkLabel(win, text="Clave de supervisor", font=("Segoe UI", 18, "bold"),
                     text_color="#1B5E20").pack(pady=(18, 4))
        ctk.CTkLabel(win, text=estado, font=("Segoe UI", 12), text_color="#546E7A",
                     wraplength=350).pack(pady=(0, 12))
        ctk.CTkLabel(win, text="Nueva clave (mínimo 4 caracteres):", font=("Segoe UI", 13)).pack()
        e1 = ctk.CTkEntry(win, show="*", width=260, font=("Segoe UI", 14))
        e1.pack(pady=(2, 8))
        ctk.CTkLabel(win, text="Repite la clave:", font=("Segoe UI", 13)).pack()
        e2 = ctk.CTkEntry(win, show="*", width=260, font=("Segoe UI", 14))
        e2.pack(pady=(2, 6))
        msg = ctk.CTkLabel(win, text="", text_color="#C62828", font=("Segoe UI", 12))
        msg.pack(pady=2)
    else:
        tk.Label(win, text="Clave de supervisor").pack(pady=(12, 4))
        tk.Label(win, text=estado).pack()
        e1 = tk.Entry(win, show="*", width=28)
        e1.pack(pady=4)
        e2 = tk.Entry(win, show="*", width=28)
        e2.pack(pady=4)
        msg = tk.Label(win, text="", fg="#C62828")
        msg.pack(pady=2)

    def guardar(_e=None):
        c1, c2 = e1.get(), e2.get()
        e1.delete(0, "end")
        e2.delete(0, "end")
        if len(c1) < 4:
            msg.configure(text="Usa al menos 4 caracteres.")
            win.bell()
            return
        if c1 != c2:
            msg.configure(text="Las claves no coinciden.")
            win.bell()
            return
        try:
            guardar_clave(c1)
        except Exception as ex:
            msg.configure(text=str(ex))
            return
        messagebox.showinfo("Listo", "La clave de supervisor quedó guardada.", parent=win)
        win.destroy()

    fila = ctk.CTkFrame(win, fg_color="transparent") if ctk else tk.Frame(win)
    fila.pack(pady=10)
    if ctk:
        ctk.CTkButton(fila, text="Guardar", width=120, fg_color="#2E7D32", hover_color="#1B5E20",
                      command=guardar).pack(side="left", padx=6)
        ctk.CTkButton(fila, text="Cancelar", width=120, fg_color="gray60",
                      command=win.destroy).pack(side="left", padx=6)
    else:
        tk.Button(fila, text="Guardar", command=guardar).pack(side="left", padx=6)
        tk.Button(fila, text="Cancelar", command=win.destroy).pack(side="left", padx=6)

    e2.bind("<Return>", guardar)
    win.bind("<Escape>", lambda e: win.destroy())
    win.after(120, lambda: (win.lift(), win.focus_force(), e1.focus_set()))
    try:
        win.grab_set()
    except Exception:
        pass
    return win


def pedir_clave_supervisor(root, titulo="Acceso de supervisor", pedir_nombre=True):
    """Pide nombre (opcional) y clave de supervisor. Regresa (ok, nombre)."""
    if not existe_clave():
        messagebox.showwarning(
            "Falta clave de supervisor",
            "No se pudo leer la clave de supervisor.\n\n"
            "Entra a 'Administrador' (abajo a la izquierda en Inicio) y elige 'Clave de supervisor' para crear una nueva.",
            parent=root
        )
        return False, ""

    resultado = {"ok": False, "nombre": ""}
    win = ctk.CTkToplevel(root) if ctk else tk.Toplevel(root)
    win.title(titulo)
    win.geometry("380x255" if pedir_nombre else "360x195")
    win.resizable(False, False)
    win.transient(root)

    if ctk:
        ctk.CTkLabel(win, text=titulo, font=("Segoe UI", 17, "bold"),
                     text_color="#1B5E20").pack(pady=(16, 8))
    else:
        tk.Label(win, text=titulo).pack(pady=(12, 6))

    ent_nom = None
    if pedir_nombre:
        if ctk:
            ctk.CTkLabel(win, text="Nombre del supervisor:", font=("Segoe UI", 13)).pack()
            ent_nom = ctk.CTkEntry(win, width=260, font=("Segoe UI", 14), placeholder_text="Ej. Aris / Gerente")
        else:
            tk.Label(win, text="Nombre del supervisor:").pack()
            ent_nom = tk.Entry(win, width=30)
        ent_nom.pack(pady=(2, 8))

    if ctk:
        ctk.CTkLabel(win, text="Clave de supervisor:", font=("Segoe UI", 13)).pack()
        ent_clave = ctk.CTkEntry(win, show="*", width=260, font=("Segoe UI", 14))
        msg = ctk.CTkLabel(win, text="", text_color="#C62828", font=("Segoe UI", 12))
    else:
        tk.Label(win, text="Clave de supervisor:").pack()
        ent_clave = tk.Entry(win, show="*", width=30)
        msg = tk.Label(win, text="", fg="#C62828")
    ent_clave.pack(pady=(2, 4))
    msg.pack(pady=2)

    def entrar(_e=None):
        nom = ent_nom.get().strip() if ent_nom is not None else "Supervisor"
        clave = ent_clave.get()
        ent_clave.delete(0, "end")
        if pedir_nombre and not nom:
            msg.configure(text="Escribe el nombre del supervisor.")
            win.bell()
            return
        if verificar(clave):
            resultado["ok"] = True
            resultado["nombre"] = nom
            win.destroy()
        else:
            msg.configure(text="Clave incorrecta.")
            win.bell()

    fila = ctk.CTkFrame(win, fg_color="transparent") if ctk else tk.Frame(win)
    fila.pack(pady=8)
    if ctk:
        ctk.CTkButton(fila, text="Confirmar", width=120, fg_color="#2E7D32", hover_color="#1B5E20",
                      command=entrar).pack(side="left", padx=6)
        ctk.CTkButton(fila, text="Cancelar", width=120, fg_color="gray60",
                      command=win.destroy).pack(side="left", padx=6)
    else:
        tk.Button(fila, text="Confirmar", command=entrar).pack(side="left", padx=6)
        tk.Button(fila, text="Cancelar", command=win.destroy).pack(side="left", padx=6)

    ent_clave.bind("<Return>", entrar)
    if ent_nom is not None:
        ent_nom.bind("<Return>", lambda e: ent_clave.focus_set())
    win.bind("<Escape>", lambda e: win.destroy())
    foco = ent_nom if ent_nom is not None else ent_clave
    win.after(120, lambda: (win.lift(), win.focus_force(), foco.focus_set()))
    try:
        win.grab_set()
    except Exception:
        pass
    root.wait_window(win)
    return resultado["ok"], resultado["nombre"]
