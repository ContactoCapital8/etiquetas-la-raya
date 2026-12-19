# -*- coding: utf-8 -*-
"""Navegador sin bordes para la vista 'Ofertas' del Sistema de Etiquetas.

Lo abre el propio programa (main.py) cuando se vuelve a ejecutar con:
    --navegador-ofertas URL TITULO PID_DEL_PROGRAMA
(compilado: SistemaEtiquetasLaRaya.exe; sin compilar: este mismo Python con main.py).
Usa pywebview con WebView2 (Edge), que ya va dentro del programa: no necesita
ningún Python instalado en la PC.
Lee órdenes por la entrada estándar:  "url <direccion>"  |  "salir"
Se cierra solo si el programa se cierra.
"""
import os
import sys
import time
import threading
import ctypes


def _carpeta_programa():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def terminar(win):
    """Cierra la ventana y, si se atora, termina el proceso de todos modos."""
    threading.Thread(target=lambda: _destruir(win), daemon=True).start()
    time.sleep(2)
    os._exit(0)


def _destruir(win):
    try:
        win.destroy()
    except Exception:
        pass


def vigilar_padre(win, pid_padre):
    if not pid_padre:
        return
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x00100000, False, pid_padre)   # SYNCHRONIZE
    if h:
        k32.WaitForSingleObject(ctypes.c_void_p(h), 0xFFFFFFFF)
    terminar(win)


def ordenes(win):
    entrada = sys.stdin
    if entrada is None:          # programa sin consola: se leen las órdenes de la tubería
        try:
            import io
            entrada = io.open(0, "r", encoding="utf-8", errors="replace", closefd=False)
        except Exception:
            return
    try:
        for linea in entrada:
            linea = linea.strip()
            if linea == "salir":
                break
            if linea.startswith("url "):
                try:
                    win.load_url(linea[4:].strip())
                except Exception:
                    pass
    except Exception:
        return
    terminar(win)


def ejecutar(args=None):
    """Abre la ventana del navegador integrado. args = [URL, TITULO, PID_DEL_PROGRAMA]."""
    import webview
    args = list(sys.argv[1:] if args is None else args)
    url = args[0] if len(args) > 0 and args[0] else "https://sites.google.com/view/contactocapital/inicio"
    titulo = args[1] if len(args) > 1 else "LA RAYA Ofertas embebido"
    try:
        pid_padre = int(args[2]) if len(args) > 2 else 0
    except ValueError:
        pid_padre = 0
    datos = os.path.join(_carpeta_programa(), "datos_navegador")

    ventana = webview.create_window(titulo, url, frameless=True, width=900, height=600,
                                    x=-20000, y=-20000, easy_drag=False)

    def arrancar(win):
        threading.Thread(target=vigilar_padre, args=(win, pid_padre), daemon=True).start()
        threading.Thread(target=ordenes, args=(win,), daemon=True).start()

    try:
        webview.start(arrancar, ventana, private_mode=False, storage_path=datos, gui="edgechromium")
    except Exception:
        os._exit(3)


if __name__ == "__main__":
    ejecutar()
