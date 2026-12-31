# -*- coding: utf-8 -*-
"""Botón "Buscar actualización" del Sistema de Etiquetas LA RAYA.

Cómo funciona (en corto):
  1. Pregunta a GitHub (repo pública, sin contraseña) cuál es la última versión publicada
     (un "Release" con una etiqueta tipo v1.0.1 y un archivo .zip).
  2. Si es más nueva que la de version.py, pregunta si se quiere actualizar.
  3. Descarga el .zip (con barra de avance), lo descomprime en una carpeta temporal y
     abre un .bat auxiliar. El programa se cierra; el .bat espera a que se cierre, cambia
     SOLO los archivos del programa (nunca la base de datos ni la configuración) y lo
     vuelve a abrir.
  Si el programa se corre desde el código (.py) solo avisa que hay versión nueva.

Datos que NUNCA se tocan: sistema_laraya.db, config.json, config_ofertas.json,
ofertas_datos.json, datos_navegador\\, respaldos\\ y cualquier archivo que no venga en el .zip.
Además se guarda una copia de esos archivos en respaldos_actualizacion\\ultima.

Para pruebas se puede cambiar la dirección de consulta con la variable de entorno
LARAYA_ACTUALIZAR_URL (si no existe, se usa siempre GitHub).
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import tkinter as tk
from tkinter import messagebox

try:
    import customtkinter as ctk
except Exception:
    ctk = None

from version import VERSION

REPO = "ContactoCapital8/etiquetas-la-raya"
URL_API = f"https://api.github.com/repos/{REPO}/releases/latest"
NOMBRE_EXE = "SistemaEtiquetasLaRaya.exe"
TITULO = "Actualización"

# Archivos y carpetas del usuario que el actualizador no pisa nunca.
ARCHIVOS_USUARIO = ["sistema_laraya.db*", "movimientos_laraya.db*", "asistencia_laraya.db*",
                    "clave_supervisor.dat", "config.json", "config_ofertas.json",
                    "ofertas_datos.json", "actualizacion.log"]
CARPETAS_USUARIO = ["datos_navegador", "respaldos", "respaldos_actualizacion", "pruebas_etiqueta"]
ARCHIVOS_A_RESPALDAR = ["sistema_laraya.db", "movimientos_laraya.db", "asistencia_laraya.db",
                        "clave_supervisor.dat", "config.json", "config_ofertas.json", "ofertas_datos.json"]

MSG_SIN_INTERNET = "No pude conectarme a internet. Revisa tu conexión e inténtalo de nuevo más tarde."
MSG_SIN_VERSIONES = "Todavía no hay versiones nuevas publicadas. Tu programa está al día (v{v})."
MSG_AL_DIA = "Tu programa está al día (v{v})."
MSG_OCUPADO = "No pude revisar en este momento. Inténtalo de nuevo en un rato."
MSG_ERROR = "No pude revisar si hay versión nueva. Inténtalo de nuevo más tarde."
MSG_SIN_ARCHIVO = "Hay una versión nueva ({v}), pero todavía no está lista para descargar. Inténtalo más tarde."
MSG_NO_COMPILADO = ("Hay una versión nueva ({v}).\n\nEstás usando el programa desde el código, "
                    "así que no se actualiza solo.")
MSG_PREGUNTA = "Hay una versión nueva ({v}). ¿Actualizar ahora?"
MSG_FALLO_DESCARGA = "No se pudo descargar la actualización. Tu programa sigue igual."
MSG_REINICIO = ("Listo para actualizar.\n\nEl programa se va a cerrar y se abrirá solo en unos segundos. "
                "Tus datos no se tocan.")


class Cancelado(Exception):
    pass


# ------------------------------------------------------------------ versiones
def version_a_tupla(texto):
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", str(texto or ""))
    return tuple(int(x or 0) for x in m.groups()) if m else None


def _url_api():
    return os.environ.get("LARAYA_ACTUALIZAR_URL") or URL_API


def _host_permitido(url):
    if os.environ.get("LARAYA_ACTUALIZAR_URL"):      # solo pruebas
        return True
    p = urllib.parse.urlparse(url)
    h = (p.hostname or "").lower()
    return p.scheme == "https" and any(h == d or h.endswith("." + d) for d in ("github.com", "githubusercontent.com"))


def _abrir(url, timeout):
    if not _host_permitido(url):
        raise OSError("Dirección no permitida")
    req = urllib.request.Request(url, headers={"User-Agent": "LaRaya-Etiquetas-Actualizador",
                                               "Accept": "application/vnd.github+json, */*"})
    r = urllib.request.urlopen(req, timeout=timeout)
    if not _host_permitido(r.geturl()):
        r.close()
        raise OSError("Dirección no permitida")
    return r


def consultar(timeout=8):
    """Revisa la última versión. Devuelve un dict con 'estado':
    nueva | al_dia | sin_versiones | sin_archivo | sin_internet | ocupado | error."""
    try:
        with _abrir(_url_api(), timeout) as r:
            datos = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"estado": "sin_versiones"}
        if e.code in (403, 429):
            return {"estado": "ocupado"}
        return {"estado": "error"}
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError):
        return {"estado": "sin_internet"}
    except OSError:
        return {"estado": "sin_internet"}
    except ValueError:
        return {"estado": "error"}
    if not isinstance(datos, dict):
        return {"estado": "error"}
    nueva = version_a_tupla(datos.get("tag_name"))
    if nueva is None:
        return {"estado": "sin_versiones"}
    texto = ".".join(str(x) for x in nueva)
    if nueva <= (version_a_tupla(VERSION) or (0, 0, 0)):
        return {"estado": "al_dia", "version": texto}
    zips = [a for a in (datos.get("assets") or [])
            if str(a.get("name", "")).lower().endswith(".zip") and a.get("browser_download_url")]
    zips.sort(key=lambda a: (("complet" in a["name"].lower()), not a["name"].startswith("SistemaEtiquetasLaRaya")))
    if not zips:
        return {"estado": "sin_archivo", "version": texto}
    a = zips[0]
    return {"estado": "nueva", "version": texto, "url": a["browser_download_url"],
            "nombre": a["name"], "tam": int(a.get("size") or 0)}


# ------------------------------------------------------------ descarga / zip
def descargar(url, destino, progreso, cancelado, tam=0):
    with _abrir(url, 20) as r:
        total = int(r.headers.get("Content-Length") or tam or 0)
        hecho = 0
        with open(destino, "wb") as f:
            while True:
                if cancelado():
                    raise Cancelado()
                bloque = r.read(64 * 1024)
                if not bloque:
                    break
                f.write(bloque)
                hecho += len(bloque)
                progreso(hecho, total)
    if total and hecho != total:
        raise OSError("Descarga incompleta")


def descomprimir(ruta_zip, carpeta):
    """Descomprime y devuelve la carpeta que contiene el .exe nuevo."""
    base = os.path.realpath(carpeta)
    with zipfile.ZipFile(ruta_zip) as z:
        if z.testzip() is not None:
            raise ValueError("Archivo dañado")
        for m in z.infolist():
            d = os.path.realpath(os.path.join(base, m.filename))
            if d != base and not d.startswith(base + os.sep):
                raise ValueError("Archivo no seguro")
        z.extractall(base)
    for raiz, _dirs, archivos in os.walk(base):
        if NOMBRE_EXE in archivos:
            return raiz
    raise ValueError("El archivo no trae el programa")


def _comillas(ruta):
    return str(ruta).replace('"', "")


def escribir_bat(carpeta_programa, carpeta_nueva, carpeta_trabajo, pid):
    """Crea el .bat que cambia los archivos cuando el programa ya se cerró."""
    xf = " ".join(ARCHIVOS_USUARIO)
    xd = " ".join(CARPETAS_USUARIO)
    respaldar = " ".join(ARCHIVOS_A_RESPALDAR)
    texto = f'''@echo off
chcp 65001 >nul
set "APP={_comillas(carpeta_programa)}"
set "NUEVO={_comillas(carpeta_nueva)}"
set "TRABAJO={_comillas(carpeta_trabajo)}"
set "EXE={NOMBRE_EXE}"
set "LOG=%APP%\\actualizacion.log"
echo [%date% %time%] Inicia la actualizacion > "%LOG%"
set /a N=0
:espera
tasklist /FI "PID eq {pid}" /FO CSV /NH > "%TRABAJO%\\proceso.txt" 2>nul
find """{pid}""" "%TRABAJO%\\proceso.txt" >nul 2>nul
if errorlevel 1 goto listo
set /a N+=1
if %N% GEQ 90 goto nocierra
ping -n 2 127.0.0.1 >nul
goto espera

:nocierra
echo El programa no se cerro a tiempo >> "%LOG%"
powershell -NoProfile -Command "Add-Type -AssemblyName PresentationFramework; [void][System.Windows.MessageBox]::Show('No se pudo actualizar porque el programa no se cerro. Intentalo de nuevo.','LA RAYA')"
goto reabrir

:listo
ping -n 3 127.0.0.1 >nul
set "RESP=%APP%\\respaldos_actualizacion\\ultima"
if not exist "%RESP%" mkdir "%RESP%"
for %%F in ({respaldar}) do if exist "%APP%\\%%F" copy /y "%APP%\\%%F" "%RESP%\\" >nul
if exist "%APP%\\_internal.old" rd /s /q "%APP%\\_internal.old"
if exist "%APP%\\_internal" ren "%APP%\\_internal" _internal.old
if errorlevel 1 goto fallo
if exist "%NUEVO%\\_internal" robocopy "%NUEVO%\\_internal" "%APP%\\_internal" /E /R:3 /W:1 /NFL /NDL /NJH /NJS >> "%LOG%"
if errorlevel 8 goto fallo
robocopy "%NUEVO%" "%APP%" /E /R:3 /W:1 /XD _internal {xd} /XF {xf} /NFL /NDL /NJH /NJS >> "%LOG%"
if errorlevel 8 goto fallo
if exist "%APP%\\_internal.old" rd /s /q "%APP%\\_internal.old"
echo Actualizacion terminada >> "%LOG%"
goto reabrir

:fallo
echo Fallo la actualizacion; se regresa a la version anterior >> "%LOG%"
if exist "%APP%\\_internal.old" (
  if exist "%APP%\\_internal" rd /s /q "%APP%\\_internal"
  ren "%APP%\\_internal.old" _internal
)
powershell -NoProfile -Command "Add-Type -AssemblyName PresentationFramework; [void][System.Windows.MessageBox]::Show('No se pudo actualizar. Tu programa quedo como estaba.','LA RAYA')"

:reabrir
start "" "%APP%\\%EXE%"
start "" /b cmd /c "ping -n 5 127.0.0.1 >nul & rd /s /q "%TRABAJO%""
exit /b 0
'''
    ruta = os.path.join(carpeta_trabajo, "actualizar.bat")
    with open(ruta, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(texto)
    return ruta


def _compilado():
    return bool(getattr(sys, "frozen", False))


def _carpeta_programa():
    return os.path.dirname(sys.executable)


# ------------------------------------------------------------------ pantalla
def _en_hilo(app, trabajo, cuando_termine):
    res = {}

    def correr():
        try:
            res["v"] = trabajo()
        except Exception as e:      # el resultado vuelve al hilo de la ventana
            res["e"] = e
        res["fin"] = True

    threading.Thread(target=correr, daemon=True).start()

    def esperar():
        if res.get("fin"):
            cuando_termine(res.get("v"), res.get("e"))
        else:
            try:
                app.after(150, esperar)
            except Exception:
                pass
    app.after(150, esperar)


class _Estado:
    pendiente = None      # resultado de consultar() si hay versión nueva
    ocupado = False


def _poner_texto(boton, texto, **kw):
    try:
        if getattr(boton, "ancho_automatico", False):
            fuente = boton.cget("font")
            kw["width"] = fuente.measure(texto) + 16
        boton.configure(text=texto, **kw)
    except Exception:
        pass


def _ventana_progreso(app, colores):
    top = ctk.CTkToplevel(app) if ctk else tk.Toplevel(app)
    top.title("Actualizando")
    top.geometry("400x170")
    top.resizable(False, False)
    top.transient(app)
    lbl = ctk.CTkLabel(top, text="Preparando…", font=("Segoe UI", 14), text_color=colores["morado_intenso"])
    lbl.pack(pady=(24, 10))
    barra = ctk.CTkProgressBar(top, width=320, progress_color=colores["violeta_brillante"])
    barra.set(0)
    barra.pack(pady=4)
    cancelar = {"v": False}
    btn = ctk.CTkButton(top, text="Cancelar", width=110, fg_color="gray60", hover_color="gray45",
                        command=lambda: cancelar.update(v=True))
    btn.pack(pady=(14, 0))
    top.protocol("WM_DELETE_WINDOW", lambda: cancelar.update(v=True))
    top.after(150, lambda: (top.lift(), top.focus_force()))
    return top, lbl, barra, cancelar


def actualizar_ahora(app, colores, info, boton):
    """Descarga, descomprime y lanza el .bat. Llamar solo si el programa está compilado."""
    top, lbl, barra, cancelar = _ventana_progreso(app, colores)
    avance = {"hecho": 0, "total": info.get("tam", 0), "fase": "bajando"}
    trabajo_dir = tempfile.mkdtemp(prefix="laraya_actualizacion_")

    def progreso(h, t):
        avance["hecho"], avance["total"] = h, t or avance["total"]

    def trabajo():
        zip_ruta = os.path.join(trabajo_dir, "version.zip")
        descargar(info["url"], zip_ruta, progreso, lambda: cancelar["v"], info.get("tam", 0))
        avance["fase"] = "descomprimiendo"
        nueva = descomprimir(zip_ruta, os.path.join(trabajo_dir, "nuevo"))
        os.remove(zip_ruta)
        return nueva

    def pintar():
        try:
            _pintar_avance()
        except Exception:
            pass

    def _pintar_avance():
        if avance["fase"] == "bajando":
            h, t = avance["hecho"], avance["total"]
            if t:
                barra.set(min(1.0, h / t))
                lbl.configure(text=f"Descargando… {int(100 * h / t)}%  ({h / 1048576:.1f} de {t / 1048576:.1f} MB)")
            else:
                lbl.configure(text=f"Descargando… {h / 1048576:.1f} MB")
        else:
            barra.set(1.0)
            lbl.configure(text="Preparando los archivos…")
        if avance["fase"] != "fin":
            app.after(200, pintar)

    def listo(nueva, error):
        avance["fase"] = "fin"
        try:
            top.destroy()
        except Exception:
            pass
        _Estado.ocupado = False
        if error is not None or not nueva:
            shutil.rmtree(trabajo_dir, ignore_errors=True)
            if not isinstance(error, Cancelado):
                messagebox.showwarning(TITULO, MSG_FALLO_DESCARGA, parent=app)
            _poner_texto(boton, "⬆ Hay versión nueva (%s)" % info["version"])
            return
        messagebox.showinfo(TITULO, MSG_REINICIO, parent=app)
        try:
            bat = escribir_bat(_carpeta_programa(), nueva, trabajo_dir, os.getpid())
            flags = 0x00000008 | 0x00000200 | 0x08000000      # DETACHED | NEW_GROUP | NO_WINDOW
            subprocess.Popen(["cmd", "/c", bat], creationflags=flags, close_fds=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            shutil.rmtree(trabajo_dir, ignore_errors=True)
            messagebox.showwarning(TITULO, MSG_FALLO_DESCARGA, parent=app)
            return
        try:
            app.al_cerrar()
        except Exception:
            try:
                app.destroy()
            except Exception:
                pass

    _Estado.ocupado = True
    pintar()
    _en_hilo(app, trabajo, listo)


def _ofrecer(app, colores, info, boton):
    if _compilado() is False:
        messagebox.showinfo(TITULO, MSG_NO_COMPILADO.format(v=info["version"]), parent=app)
        return
    if messagebox.askyesno(TITULO, MSG_PREGUNTA.format(v=info["version"]), parent=app):
        actualizar_ahora(app, colores, info, boton)


def buscar(app, colores, boton, silencioso=False):
    """Revisa si hay versión nueva. silencioso=True: solo marca el botón, sin ventanas."""
    if _Estado.ocupado:
        return
    if not silencioso and _Estado.pendiente:
        _ofrecer(app, colores, _Estado.pendiente, boton)
        return
    if not silencioso:
        _poner_texto(boton, "Buscando…", state="disabled")
    _Estado.ocupado = True

    def listo(r, error):
        _Estado.ocupado = False
        r = r if isinstance(r, dict) else {"estado": "error"}
        est = r.get("estado")
        if est == "nueva":
            _Estado.pendiente = r
            _poner_texto(boton, "⬆ Hay versión nueva (%s)" % r["version"], state="normal")
        else:
            _poner_texto(boton, "↻ Buscar actualización", state="normal")
        if silencioso:
            return
        if est == "nueva":
            _ofrecer(app, colores, r, boton)
        elif est == "sin_archivo":
            messagebox.showinfo(TITULO, MSG_SIN_ARCHIVO.format(v=r.get("version", "")), parent=app)
        elif est == "al_dia":
            messagebox.showinfo(TITULO, MSG_AL_DIA.format(v=VERSION), parent=app)
        elif est == "sin_versiones":
            messagebox.showinfo(TITULO, MSG_SIN_VERSIONES.format(v=VERSION), parent=app)
        elif est == "sin_internet":
            messagebox.showinfo(TITULO, MSG_SIN_INTERNET, parent=app)
        elif est == "ocupado":
            messagebox.showinfo(TITULO, MSG_OCUPADO, parent=app)
        else:
            messagebox.showinfo(TITULO, MSG_ERROR, parent=app)

    _en_hilo(app, lambda: consultar(8 if not silencioso else 5), listo)


def agregar_boton(menu, app, colores, row):
    """Pone 'Buscar actualización' + la versión en el menú lateral y revisa en silencio al abrir."""
    cont = ctk.CTkFrame(menu, fg_color="transparent")
    cont.grid(row=row, column=0, sticky="sw", padx=20, pady=(0, 0))
    boton = ctk.CTkButton(cont, text="↻ Buscar actualización", width=170, height=24, corner_radius=8,
                          fg_color="transparent", hover_color=colores["rosa_pastel"],
                          text_color=colores["violeta_brillante"], anchor="w",
                          font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                          command=lambda: buscar(app, colores, boton))
    boton.pack(anchor="w")
    ctk.CTkLabel(cont, text=f"v{VERSION}", height=14, text_color=colores["texto_secundario"],
                 font=ctk.CTkFont(family="Segoe UI", size=12)).pack(anchor="w", padx=14)
    # Revisión silenciosa unos segundos después de abrir (no frena el arranque).
    try:
        app.after(4000, lambda: buscar(app, colores, boton, silencioso=True))
    except Exception:
        pass
    return boton
