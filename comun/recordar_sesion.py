# -*- coding: utf-8 -*-
"""Guarda el correo y la contraseña de los paneles, solo si la persona lo pide.

En Windows se cifra con DPAPI para el usuario actual. En otros sistemas solo se
conserva en memoria, salvo que una prueba indique una carpeta temporal.
"""
import json
import os
import sys
import tempfile

_memoria = {}


def ruta(app):
    prueba = os.environ.get("LARAYA_SESION_DIR", "").strip()
    if prueba:
        base = prueba
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", "")
        if not base:
            raise RuntimeError("No se encontró la carpeta del usuario.")
    else:
        base = os.path.join(tempfile.gettempdir(), "laraya_sesion_memoria")
    return os.path.join(base, app, "sesion.dat")


def _fernet(carpeta):
    from cryptography.fernet import Fernet
    k = os.path.join(carpeta, "prueba.key")
    if not os.path.exists(k):
        fd = os.open(k, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
    with open(k, "rb") as f:
        return Fernet(f.read())


def guardar(app, correo, clave):
    datos = json.dumps({"correo": correo, "clave": clave}, ensure_ascii=False).encode("utf-8")
    destino = ruta(app)
    carpeta = os.path.dirname(destino)
    if sys.platform == "win32":
        import win32crypt
        # Flags = 0x1: sin ventanas de aviso. Solo el usuario actual puede descifrarlo.
        cifrado = win32crypt.CryptProtectData(datos, "LA RAYA", app.encode("utf-8"), None, None, 0x1)
        contenido = b"LR-DPAPI-1\n" + bytes(cifrado)
    elif os.environ.get("LARAYA_SESION_DIR", "").strip():
        os.makedirs(carpeta, exist_ok=True)
        contenido = b"LR-PRUEBA-1\n" + _fernet(carpeta).encrypt(datos)
    else:
        _memoria[app] = datos
        return
    os.makedirs(carpeta, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="sesion-", suffix=".tmp", dir=carpeta)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(contenido)
        os.replace(tmp, destino)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def cargar(app):
    try:
        origen = ruta(app)
        if sys.platform != "win32" and not os.environ.get("LARAYA_SESION_DIR", "").strip():
            datos = _memoria.get(app)
            if datos is None:
                return None
        else:
            if not os.path.exists(origen):
                return None
            with open(origen, "rb") as f:
                contenido = f.read()
            if sys.platform == "win32":
                import win32crypt
                if not contenido.startswith(b"LR-DPAPI-1\n"):
                    return None
                _, datos = win32crypt.CryptUnprotectData(
                    contenido[len(b"LR-DPAPI-1\n"):], app.encode("utf-8"), None, None, 0x1)
            else:
                if not contenido.startswith(b"LR-PRUEBA-1\n"):
                    return None
                datos = _fernet(os.path.dirname(origen)).decrypt(contenido[len(b"LR-PRUEBA-1\n"):])
        d = json.loads(datos.decode("utf-8"))
        if isinstance(d.get("correo"), str) and isinstance(d.get("clave"), str) and d["correo"] and d["clave"]:
            return d["correo"], d["clave"]
    except Exception:
        pass
    return None


def borrar(app):
    _memoria.pop(app, None)
    try:
        os.remove(ruta(app))
    except FileNotFoundError:
        pass


class RecordarSesion:
    """Controles de inicio de sesión compartidos por los dos paneles."""
    APP_SESION = ""

    def _controles_recordar(self, caja, fuente, texto, verde, verde_oscuro, tenue):
        import customtkinter as ctk
        inicial = not getattr(self, "_inicio_recordar_hecho", False)
        self._inicio_recordar_hecho = True
        guardado = cargar(self.APP_SESION)
        self.var_recordar = ctk.BooleanVar(value=bool(guardado))
        self.chk_recordar = ctk.CTkCheckBox(
            caja, text="Recordar usuario y contraseña", variable=self.var_recordar,
            font=fuente(16, True), text_color=texto, fg_color=verde, hover_color=verde_oscuro)
        self.chk_recordar.pack(anchor="w", padx=50, pady=(4, 6))
        self.btn_olvidar = ctk.CTkButton(
            caja, text="Olvidar datos", width=130, height=28, corner_radius=8,
            fg_color="transparent", hover_color="#F0E6D2", text_color=tenue,
            font=fuente(14), command=lambda: self._cerrar_sesion())
        if guardado:
            self.e_correo.insert(0, guardado[0])
            self.e_clave.insert(0, guardado[1])
            self.btn_olvidar.pack(pady=(0, 2))
            if inicial:
                caja_inicial = caja

                def auto():
                    if caja_inicial.winfo_exists():
                        self._entrar()
                self.after(300, auto)

    def _capturar_recordar(self):
        correo = self.e_correo.get().strip()
        clave = self.e_clave.get()
        recordar = bool(self.var_recordar.get())
        self._login_pendiente = (correo, clave, recordar)
        if not recordar:
            try:
                borrar(self.APP_SESION)
            except OSError:
                from tkinter import messagebox
                messagebox.showwarning(
                    "Recordar sesión", "No se pudieron borrar los datos guardados en esta computadora.", parent=self)

    def _guardar_tras_login(self):
        pendiente = getattr(self, "_login_pendiente", None)
        self._login_pendiente = None
        if not pendiente:
            return
        correo, clave, recordar = pendiente
        if recordar:
            try:
                guardar(self.APP_SESION, correo, clave)
            except Exception:
                from tkinter import messagebox
                messagebox.showwarning(
                    "Recordar sesión", "Entraste bien, pero no se pudieron guardar tus datos en esta computadora.",
                    parent=self)

    def _despues_login(self, intento, funcion):
        def aplicar():
            if getattr(self, "_generacion_sesion", 0) == intento:
                funcion()
        self.after(0, aplicar)

    def _error_recordar(self):
        self._login_pendiente = None

    def _cerrar_sesion(self):
        from tkinter import messagebox
        try:
            borrar(self.APP_SESION)
        except OSError:
            messagebox.showwarning(
                "Cerrar sesión", "No se pudieron borrar los datos guardados en esta computadora.", parent=self)
            return
        self._generacion_sesion = getattr(self, "_generacion_sesion", 0) + 1
        self._login_pendiente = None
        self.nube = None
        self._ocupado = False
        if hasattr(self, "_trabajo"):
            self._trabajo += 1
        if hasattr(self, "ultimo"):
            self.ultimo = None
            self.ultimo_ok = None
        self._mostrar_login()
