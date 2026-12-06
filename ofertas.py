# -*- coding: utf-8 -*-
"""Vista 'Ofertas': muestra una página web DENTRO del Sistema de Etiquetas.

Cómo funciona (sin instalar nada nuevo):
  - navegador_ofertas.py se corre con un Python que ya tiene pywebview
    (por defecto pythoncore-3.15-64) y abre una ventana sin bordes con
    WebView2 (Edge).
  - Aquí buscamos esa ventana y la metemos como "hija" dentro del marco de
    la pestaña (SetParent), así se ve como parte del programa.
  - La URL se cambia en config_ofertas.json  ->  {"url_ofertas": "https://..."}
"""
import os
import sys
import json
import time
import subprocess
import webbrowser
import importlib.util
import tkinter as tk

try:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
except Exception:          # no es Windows
    ctypes = None
    user32 = None

try:
    import customtkinter as ctk
except Exception:
    ctk = None


def _carpeta_programa():
    """Carpeta del programa: la del .exe si está compilado, si no la de main.py."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _buscar_script():
    candidatos = [os.path.join(_carpeta_programa(), "navegador_ofertas.py")]
    if getattr(sys, "_MEIPASS", None):
        candidatos.append(os.path.join(sys._MEIPASS, "navegador_ofertas.py"))
    for c in candidatos:
        if os.path.isfile(c):
            return c
    return candidatos[0]


BASE = _carpeta_programa()
CONFIG = os.path.join(BASE, "config_ofertas.json")
SCRIPT = _buscar_script()
URL_DEFECTO = "https://sites.google.com/view/contactocapital/inicio"
PYTHON_DEFECTO = r"C:\Users\Admin\AppData\Local\Python\pythoncore-3.15-64\python.exe"

GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_CHILD = 0x40000000
WS_POPUP = 0x80000000
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_VISIBLE = 0x10000000
WS_CLIPCHILDREN = 0x02000000
WS_CLIPSIBLINGS = 0x04000000
WS_EX_APPWINDOW = 0x00040000
WS_EX_TOOLWINDOW = 0x00000080
SW_HIDE, SW_SHOW = 0, 5
SWP_NOZORDER, SWP_FRAMECHANGED, SWP_NOMOVE, SWP_NOSIZE = 0x4, 0x20, 0x2, 0x1

if user32 is not None:
    _LONGPTR = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.restype = _LONGPTR
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = _LONGPTR
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, _LONGPTR]
    user32.SetParent.restype = wintypes.HWND
    user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.MoveWindow.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.BOOL]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    _ENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def leer_config():
    cfg = {"url_ofertas": URL_DEFECTO}
    try:
        with open(CONFIG, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        try:
            with open(CONFIG, "w", encoding="utf-8") as f:
                json.dump({"url_ofertas": URL_DEFECTO}, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
    except Exception:
        pass
    return cfg


def buscar_python():
    """Python con pywebview: el de la config, el 3.15, o este mismo si ya lo tiene."""
    cfg = leer_config()
    candidatos = [cfg.get("python_navegador"), PYTHON_DEFECTO]
    if importlib.util.find_spec("webview") is not None:
        candidatos.insert(0, sys.executable)
    for c in candidatos:
        if c and os.path.isfile(c):
            return c
    return None


def ventanas_de(pid, titulo):
    """HWND de ventanas de primer nivel con ese título (y de ese proceso si se puede)."""
    hallados = []

    def cb(hwnd, _lp):
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value == titulo:
                hallados.append(hwnd)
        return True
    user32.EnumWindows(_ENUMPROC(cb), 0)
    return hallados


class PestanaOfertas:
    def __init__(self, padre, root, colores=None):
        self.root = root
        c = colores or {}
        self.proc = None
        self.hwnd = None
        self.visible = False
        self.titulo = f"LA RAYA Ofertas embebido {os.getpid()}"
        self._t0 = 0

        if ctk is not None:
            barra = ctk.CTkFrame(padre, fg_color="transparent")
            barra.pack(fill="x", padx=6, pady=(4, 6))
            self.lbl = ctk.CTkLabel(barra, text="", anchor="w", font=("Segoe UI", 12),
                                    text_color=c.get("texto_secundario", "#546E7A"))
            self.lbl.pack(side="left", fill="x", expand=True)
            estilo = dict(height=34, corner_radius=10, font=("Segoe UI", 13, "bold"),
                          fg_color=c.get("violeta_brillante", "#2E7D32"),
                          hover_color=c.get("morado_intenso", "#1B5E20"))
            ctk.CTkButton(barra, text="Abrir en navegador", command=self.abrir_fuera,
                          width=170, **estilo).pack(side="right", padx=(6, 0))
            ctk.CTkButton(barra, text="⟳ Recargar", command=self.recargar,
                          width=120, **estilo).pack(side="right")
        else:
            barra = tk.Frame(padre)
            barra.pack(fill="x", padx=6, pady=(4, 2))
            self.lbl = tk.Label(barra, text="", anchor="w", fg="#444", font=("Segoe UI", 9))
            self.lbl.pack(side="left", fill="x", expand=True)
            tk.Button(barra, text="Abrir en navegador", command=self.abrir_fuera,
                      font=("Segoe UI", 9)).pack(side="right", padx=(4, 0))
            tk.Button(barra, text="Recargar", command=self.recargar,
                      font=("Segoe UI", 9)).pack(side="right")

        self.host = tk.Frame(padre, bg="white", highlightthickness=1,
                             highlightbackground=c.get("lila_claro", "#C8E6C9"))
        self.host.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.aviso = tk.Label(self.host, text="", bg="white", font=("Segoe UI", 12), justify="center")
        self.aviso.place(relx=0.5, rely=0.4, anchor="center")
        self.btn_fuera = tk.Button(self.host, text="Abrir la página en el navegador normal",
                                   command=self.abrir_fuera, font=("Segoe UI", 11))
        self.host.bind("<Configure>", lambda e: self._ajustar())
        self._actualizar_lbl()

    # ------------------------------------------------------------------
    def url(self):
        return leer_config().get("url_ofertas") or URL_DEFECTO

    def _actualizar_lbl(self):
        self.lbl.configure(text=f"Página: {self.url()}    (se cambia en config_ofertas.json)")

    def _mensaje(self, texto, con_boton=False):
        self.aviso.configure(text=texto)
        if con_boton:
            self.btn_fuera.place(relx=0.5, rely=0.55, anchor="center")
        else:
            self.btn_fuera.place_forget()

    def abrir_fuera(self):
        webbrowser.open(self.url())

    def _vivo(self):
        return self.proc is not None and self.proc.poll() is None

    # ------------------------------------------------------------------
    def mostrar(self):
        self.visible = True
        self._actualizar_lbl()
        if user32 is None:
            self._mensaje("La página integrada solo funciona en Windows.", True)
            return
        if not self._vivo():
            self._lanzar()
        elif self.hwnd:
            self._ajustar()
            user32.ShowWindow(self.hwnd, SW_SHOW)

    def ocultar(self):
        self.visible = False
        if self.hwnd and user32 is not None:
            user32.ShowWindow(self.hwnd, SW_HIDE)

    def recargar(self):
        self._actualizar_lbl()
        if self._vivo() and self.hwnd:
            try:
                self.proc.stdin.write(("url " + self.url() + "\n").encode("utf-8"))
                self.proc.stdin.flush()
                return
            except Exception:
                pass
        self.cerrar()
        if self.visible:
            self.mostrar()

    def cerrar(self):
        p, self.proc, self.hwnd = self.proc, None, None
        if p is not None and p.poll() is None:
            try:
                p.stdin.write(b"salir\n")
                p.stdin.flush()
                p.wait(timeout=3)
            except Exception:
                pass
            if p.poll() is None:
                try:
                    p.kill()
                except Exception:
                    pass

    # ------------------------------------------------------------------
    def _lanzar(self):
        py = buscar_python()
        if not py or not os.path.isfile(SCRIPT):
            self._mensaje("No encontré el Python con pywebview para mostrar la página aquí\n"
                          f"(se esperaba en {PYTHON_DEFECTO}).\n\n"
                          "Puedes abrirla en tu navegador normal:", True)
            return
        self._mensaje("Cargando página de ofertas.")
        self.hwnd = None
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            self.proc = subprocess.Popen([py, SCRIPT, self.url(), self.titulo, str(os.getpid())],
                                         cwd=BASE, stdin=subprocess.PIPE, creationflags=flags)
        except Exception as ex:
            self._mensaje(f"No pude abrir el navegador integrado:\n{ex}", True)
            return
        self._t0 = time.time()
        self.root.after(300, self._buscar_ventana)

    def _buscar_ventana(self):
        if not self._vivo():
            self._mensaje("El navegador integrado se cerró solo.\nPrueba 'Recargar' o ábrela fuera:", True)
            return
        hs = ventanas_de(self.proc.pid, self.titulo)
        if not hs:
            if time.time() - self._t0 > 30:
                self._mensaje("El navegador integrado tardó demasiado en abrir.\nPrueba 'Recargar' o ábrela fuera:", True)
                return
            self.root.after(250, self._buscar_ventana)
            return
        self._incrustar(hs[0])

    def _incrustar(self, hwnd):
        host = self.host.winfo_id()
        hs = user32.GetWindowLongPtrW(host, GWL_STYLE)
        user32.SetWindowLongPtrW(host, GWL_STYLE, hs | WS_CLIPCHILDREN)
        st = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        st &= ~(WS_POPUP | WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX)
        st |= WS_CHILD | WS_CLIPSIBLINGS | WS_CLIPCHILDREN
        st &= 0xFFFFFFFF
        if st & 0x80000000:
            st -= 1 << 32
        user32.SetWindowLongPtrW(hwnd, GWL_STYLE, st)
        ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex & ~WS_EX_APPWINDOW)
        user32.SetParent(hwnd, host)
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_NOZORDER | SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED)
        self.hwnd = hwnd
        self._mensaje("")
        self._ajustar()
        user32.ShowWindow(hwnd, SW_SHOW if self.visible else SW_HIDE)

    def _ajustar(self):
        if self.hwnd and user32 is not None and user32.IsWindow(self.hwnd):
            w, h = max(1, self.host.winfo_width()), max(1, self.host.winfo_height())
            user32.MoveWindow(self.hwnd, 0, 0, w, h, True)
