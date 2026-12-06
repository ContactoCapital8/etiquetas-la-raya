# -*- coding: utf-8 -*-
"""Navegador sin bordes para la vista 'Ofertas' del Sistema de Etiquetas.

Lo lanza ofertas.py con un Python que tenga pywebview:
    python navegador_ofertas.py URL TITULO PID_DEL_PROGRAMA
Lee órdenes por la entrada estándar:  "url <direccion>"  |  "salir"
Se cierra solo si el programa se cierra.
"""
import os
import sys
import time
import threading
import ctypes

import webview

URL = sys.argv[1] if len(sys.argv) > 1 else "https://sites.google.com/view/contactocapital/inicio"
TITULO = sys.argv[2] if len(sys.argv) > 2 else "LA RAYA Ofertas embebido"
PID_PADRE = int(sys.argv[3]) if len(sys.argv) > 3 else 0
DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos_navegador")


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


def vigilar_padre(win):
    if not PID_PADRE:
        return
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x00100000, False, PID_PADRE)   # SYNCHRONIZE
    if h:
        k32.WaitForSingleObject(ctypes.c_void_p(h), 0xFFFFFFFF)
    terminar(win)


def ordenes(win):
    for linea in sys.stdin:
        linea = linea.strip()
        if linea == "salir":
            break
        if linea.startswith("url "):
            try:
                win.load_url(linea[4:].strip())
            except Exception:
                pass
    terminar(win)


def arrancar(win):
    threading.Thread(target=vigilar_padre, args=(win,), daemon=True).start()
    threading.Thread(target=ordenes, args=(win,), daemon=True).start()


if __name__ == "__main__":
    ventana = webview.create_window(TITULO, URL, frameless=True, width=900, height=600,
                                    x=-20000, y=-20000, easy_drag=False)
    webview.start(arrancar, ventana, private_mode=False, storage_path=DATOS)
