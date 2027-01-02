import customtkinter as ctk
from PIL import Image, ImageDraw
from datetime import datetime
import math
import json
import os
import sys
import ctypes

# =================================================================
# 🌐 NAVEGADOR INTEGRADO DE OFERTAS
# El programa se vuelve a abrir a sí mismo (el .exe compilado o main.py con este
# mismo Python) con --navegador-ofertas para mostrar la página dentro de la pestaña
# Ofertas. Va ANTES del candado de "una sola ventana" y no abre el programa principal.
# =================================================================
if len(sys.argv) > 1 and sys.argv[1] == "--navegador-ofertas":
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass
    import navegador_ofertas
    navegador_ofertas.ejecutar(sys.argv[2:])
    sys.exit(0)
# =================================================================

# =================================================================
# 🛡️ ESCUDO ANTI-DESESPERADOS (CANDADO MUTEX)
# =================================================================
if sys.platform == "win32":
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "LaRaya_Etiquetas_Unico")
    if ctypes.windll.kernel32.GetLastError() == 183:
        sys.exit(0)
# =================================================================

from logica.base_datos import obtener_conexion_db
from vistas.vista_impresion import VistaImpresion
from vistas.vista_kileados import VistaKileados
from vistas.vista_historial import VistaHistorial
from vistas.vista_personalizada import VistaPersonalizada
from vistas.vista_ajustes import VistaAjustes
from vistas.vista_ofertas import VistaOfertas
from vistas.vista_movimientos import VistaMovimientos
from vistas.vista_asistencia import VistaAsistencia
import admin
import actualizador
from version import VERSION


def obtener_ruta_raiz():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def cargar_configuracion():
    env_dir = os.environ.get("LARAYA_CARPETA_DATOS", "").strip()
    base_cfg = env_dir if env_dir else obtener_ruta_raiz()
    ruta = os.path.join(base_cfg, "config.json")

    config_default = {
        "colores": {
            "fondo_principal": "#F0F6F1", "blanco_tarjetas": "#FFFFFF", "morado_intenso": "#1B5E20",
            "violeta_brillante": "#2E7D32", "lavanda_medio": "#81C784", "lila_claro": "#C8E6C9",
            "rosa_pastel": "#E8F5E9", "texto_principal": "#212121", "texto_secundario": "#546E7A",
            "exito": "#00897B", "peligro": "#E53935",
        }
    }

    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as archivo:
                config = json.load(archivo)
            if config.get("colores", {}).get("morado_intenso") == "#4A148C":
                config["colores"] = config_default["colores"]
                with open(ruta, "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=4)
            if "colores" not in config:
                config["colores"] = config_default["colores"]
            return config
        except Exception:
            return config_default
    return config_default


config = cargar_configuracion()
colores = config["colores"]
# v1.0.6: fondo crema y tarjetas cálidas en todas las pantallas (solo en memoria).
colores.update({
    "fondo_principal": "#F7F1E3", "blanco_tarjetas": "#FFFDF8", "lila_claro": "#E3D6BC",
    "rosa_pastel": "#F3EBDD", "texto_principal": "#1F2A1C", "texto_secundario": "#4A5546",
})
ctk.set_appearance_mode("light")


def _oscurecer(hex_color, factor=0.84):
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"#{int(r * factor):02x}{int(g * factor):02x}{int(b * factor):02x}"


# ============================================================ v1.0.6: aspecto nuevo
CREMA = "#F7F1E3"
TARJETA = "#FFFDF8"
BORDE_TARJETA = "#E3D6BC"
VERDE = "#146C2E"
VERDE_OSCURO = "#0E5222"
VERDE_SUAVE = "#EAF3E4"
TEXTO = "#1F2A1C"
TEXTO_SUAVE = "#4A5546"
ROJO = "#C62828"

PESTANAS = [
    # (texto, destino, icono, color del icono)
    ("Inicio", "Inicio", "casa", "#146C2E"),
    ("Imprimir etiquetas", "Impresión", "impresora", "#146C2E"),
    ("Generador de QR", "Kileados", "qr", "#1565C0"),
    ("Ofertas", "Ofertas", "oferta", "#D67B0C"),
    ("Mermas", "Mermas", "caja", "#6A1B9A"),
    ("Uso interno", "Uso interno", "tabla", "#00796B"),
    ("Asistencia", "Asistencia", "personas", "#C62828"),
]
# Pantallas que no tienen pestaña propia: se marca la pestaña de donde vienen.
PESTANA_PADRE = {"Personalizada": "Impresión", "Historial": None, "Ajustes": None}


def _buscar_recurso(nombre):
    carpetas = [obtener_ruta_raiz()]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and meipass not in carpetas:
        carpetas.append(meipass)
    for carpeta in carpetas:
        ruta = os.path.join(carpeta, nombre)
        if os.path.exists(ruta):
            return ruta
    return None


def _icono(tipo, color, tam=40):
    """Iconos de colores dibujados con PIL (sin complementos nuevos)."""
    n = 160
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    C = color
    w = 11
    if tipo == "casa":
        d.polygon([(14, 78), (80, 18), (146, 78), (128, 78), (128, 142), (32, 142), (32, 78)], fill=C)
        d.rectangle((66, 98, 94, 142), fill="#FFFFFF")
    elif tipo == "impresora":
        d.rounded_rectangle((44, 14, 116, 56), radius=6, fill=C)
        d.rounded_rectangle((16, 48, 144, 116), radius=14, fill=C)
        d.ellipse((118, 62, 132, 76), fill="#FFFFFF")
        d.rectangle((44, 92, 116, 148), fill="#FFFFFF", outline=C, width=w)
        for yy in (108, 124):
            d.line((56, yy, 104, yy), fill=C, width=7)
    elif tipo == "qr":
        for (x0, y0) in ((14, 14), (94, 14), (14, 94)):
            d.rectangle((x0, y0, x0 + 52, y0 + 52), outline=C, width=w)
            d.rectangle((x0 + 18, y0 + 18, x0 + 34, y0 + 34), fill=C)
        for (x0, y0) in ((94, 94), (126, 94), (94, 126), (126, 126), (110, 110)):
            d.rectangle((x0, y0, x0 + 20, y0 + 20), fill=C)
    elif tipo == "oferta":
        d.polygon([(18, 22), (84, 22), (146, 84), (86, 144), (18, 80)], outline=C, width=w)
        d.ellipse((38, 42, 62, 66), outline=C, width=8)
    elif tipo == "caja":
        d.polygon([(80, 12), (146, 44), (80, 76), (14, 44)], fill=C)
        d.polygon([(14, 52), (74, 82), (74, 150), (14, 118)], fill=C)
        d.polygon([(146, 52), (86, 82), (86, 150), (146, 118)], fill=C)
        d.line((44, 28, 112, 60), fill="#FFFFFF", width=8)
    elif tipo == "tabla":
        d.rounded_rectangle((26, 22, 134, 150), radius=12, outline=C, width=w)
        d.rounded_rectangle((56, 8, 104, 36), radius=8, fill=C)
        d.ellipse((62, 52, 98, 88), fill=C)
        d.pieslice((44, 92, 116, 150), 180, 360, fill=C)
    elif tipo == "personas":
        d.ellipse((58, 16, 102, 60), fill=C)
        d.pieslice((36, 66, 124, 150), 180, 360, fill=C)
        d.ellipse((12, 40, 46, 74), fill=C)
        d.pieslice((0, 80, 58, 140), 180, 360, fill=C)
        d.ellipse((114, 40, 148, 74), fill=C)
        d.pieslice((102, 80, 160, 140), 180, 360, fill=C)
    elif tipo == "reloj":
        d.ellipse((8, 8, 152, 152), fill=C)
        d.ellipse((30, 30, 130, 130), fill="#FFFFFF")
    elif tipo == "calendario":
        d.rounded_rectangle((16, 28, 144, 146), radius=14, fill=C)
        d.rectangle((16, 56, 144, 66), fill="#FFFFFF")
        d.rounded_rectangle((40, 12, 54, 42), radius=6, fill=C)
        d.rounded_rectangle((106, 12, 120, 42), radius=6, fill=C)
        for yy in (82, 110):
            for xx in (38, 70, 102):
                d.rectangle((xx, yy, xx + 18, yy + 16), fill="#FFFFFF")
    elif tipo == "flecha_abajo":
        d.line((80, 16, 80, 104), fill=C, width=22)
        d.polygon([(36, 86), (124, 86), (80, 140)], fill=C)
        d.line((30, 150, 130, 150), fill=C, width=12)
    return im.resize((tam, tam), Image.LANCZOS)


def _reloj_analogico(ahora, tam=150):
    n = 480
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((8, 8, n - 8, n - 8), outline=VERDE, width=26)
    c = n / 2
    for i in range(12):
        a = math.radians(i * 30)
        r1, r2 = (176, 206) if i % 3 == 0 else (188, 206)
        d.line((c + r1 * math.sin(a), c - r1 * math.cos(a), c + r2 * math.sin(a), c - r2 * math.cos(a)),
               fill=VERDE, width=12 if i % 3 == 0 else 7)
    ah = math.radians((ahora.hour % 12) * 30 + ahora.minute * 0.5)
    am = math.radians(ahora.minute * 6)
    d.line((c, c, c + 100 * math.sin(ah), c - 100 * math.cos(ah)), fill="#2B2B2B", width=22)
    d.line((c, c, c + 150 * math.sin(am), c - 150 * math.cos(am)), fill="#2B2B2B", width=16)
    d.ellipse((c - 18, c - 18, c + 18, c + 18), fill="#2B2B2B")
    return im.resize((tam, tam), Image.LANCZOS)


def empleado_por_pin(pin):
    from logica import asistencia as asi
    return asi.empleado_por_pin(pin)


# Fondo, borde e icono. Tonos claros con iconos oscuros para leerlos con facilidad.
COLORES_CIRCULOS = {
    "Impresión": ("#DDEED2", "#5D945D", "#145A28"),
    "Kileados": ("#DCECF8", "#6299C6", "#124C88"),
    "Ofertas": ("#FCE9C8", "#D59B45", "#824600"),
    "Mermas": ("#EBDEF3", "#A77EBE", "#60247F"),
    "Uso interno": ("#D6EFEB", "#559F94", "#075C53"),
    "Asistencia": ("#F9E0DC", "#D08078", "#982522"),
}


def _circulo_seccion(destino, tipo_ic, tam, encima=False):
    fondo, borde, tinta = COLORES_CIRCULOS.get(destino, ("#DDEED2", "#5D945D", "#145A28"))
    if encima:
        fondo = _oscurecer(fondo, 0.93)
    n = 480
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((6, 6, n - 7, n - 7), fill=fondo, outline=borde, width=9)
    # Pequeños calados como los del papel picado.
    for i in range(36):
        a = math.radians(i * 10)
        x = n / 2 + math.cos(a) * 207
        y = n / 2 + math.sin(a) * 207
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=TARJETA)
    ic = _icono(tipo_ic, tinta, 240)
    im.alpha_composite(ic, ((n - ic.width) // 2, (n - ic.height) // 2))
    return im.resize((tam * 2, tam * 2), Image.LANCZOS)


class DashboardEtiquetas(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("LA RAYA - Sistema de Etiquetas")
        # Abre la ventana centrada dentro del área libre de la pantalla (sin tapar la barra de tareas).
        escala = self._get_window_scaling() or 1
        izq, arriba = 0, 0
        ancho_real, alto_real = self.winfo_screenwidth(), self.winfo_screenheight()
        area_windows = False
        if sys.platform == "win32":
            try:
                from ctypes import wintypes
                area = wintypes.RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(area), 0):
                    izq, arriba = area.left, area.top
                    ancho_real = area.right - area.left
                    alto_real = area.bottom - area.top
                    area_windows = True
            except Exception:
                pass
        margen_x = int(20 * escala)
        margen_y = int((48 if area_windows else 80) * escala)
        ancho = max(950, min(1680, int((ancho_real - margen_x) / escala)))
        alto = max(650, min(980, int((alto_real - margen_y) / escala)))
        x = izq + max(0, (ancho_real - int(ancho * escala)) // 2)
        y = arriba + max(0, (alto_real - int(alto * escala) - int(32 * escala)) // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")
        self.configure(fg_color=CREMA)
        self.minsize(950, 650)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self._imagenes = []

        # 0. Tira de papel picado
        self.lbl_papel = ctk.CTkLabel(self, text="", fg_color=CREMA, height=40)
        self.lbl_papel.grid(row=0, column=0, sticky="ew")
        self._papel_img = None
        ruta_papel = _buscar_recurso("papel_picado.png")
        if ruta_papel:
            try:
                self._papel_img = Image.open(ruta_papel).convert("RGBA")
            except Exception:
                self._papel_img = None
        self._papel_tam = None

        # 2. Regreso a Inicio, visible en todas las secciones.
        self.barra_regreso = ctk.CTkFrame(self, fg_color="transparent")
        ic_casa = ctk.CTkImage(light_image=_icono("casa", "#FFFFFF", 48), size=(28, 28))
        self.btn_inicio = ctk.CTkButton(
            self.barra_regreso, text="Inicio", image=ic_casa, compound="left",
            width=190, height=48, corner_radius=14, fg_color=VERDE, hover_color=VERDE_OSCURO,
            text_color="#FFFFFF", font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            command=lambda: self.mostrar_vista("Inicio"),
        )
        self.btn_inicio.pack(side="left")
        self.lbl_seccion = ctk.CTkLabel(
            self.barra_regreso, text="", text_color=TEXTO,
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
        )
        self.lbl_seccion.pack(side="left", padx=20)

        # 3. Contenido
        self.contenedor_vistas = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.contenedor_vistas.grid(row=3, column=0, sticky="nsew")
        self.contenedor_vistas.grid_rowconfigure(0, weight=1)
        self.contenedor_vistas.grid_columnconfigure(0, weight=1)

        # 4. Barra inferior
        self._crear_barra_inferior()

        self.crear_vistas()
        self.mostrar_vista("Inicio")
        self.bind("<Configure>", self._programar_ajuste)
        self.after(200, self._acomodar)
        self.protocol("WM_DELETE_WINDOW", self.al_cerrar)
        try:
            import pyi_splash
            pyi_splash.close()
        except ImportError:
            pass

    def _crear_barra_inferior(self):
        pie = ctk.CTkFrame(self, corner_radius=14, fg_color=TARJETA, border_width=1, border_color=BORDE_TARJETA, height=46)
        pie.grid(row=4, column=0, sticky="ew", padx=24, pady=(4, 8))
        pie.grid_propagate(False)
        self.barra_inferior = pie
        fuente = ctk.CTkFont(family="Segoe UI", size=16, weight="bold")
        items = [
            ("Historial", lambda: self.mostrar_vista("Historial")),
            ("Ajustes", lambda: self.mostrar_vista("Ajustes")),
        ]
        primero = True
        for txt, cmd in items:
            if not primero:
                ctk.CTkLabel(pie, text="·", text_color="#8A8170", font=fuente).pack(side="left", padx=4)
            lbl = ctk.CTkLabel(pie, text=txt, text_color=VERDE, font=fuente, cursor="hand2")
            lbl.pack(side="left", padx=(18 if primero else 6, 6), pady=6)
            lbl.bind("<Button-1>", lambda _e, fn=cmd: fn())
            primero = False
        ctk.CTkLabel(pie, text="·", text_color="#8A8170", font=fuente).pack(side="left", padx=4)
        self.btn_actualizar = ctk.CTkButton(
            pie, text="Buscar actualización", width=170, height=34, corner_radius=8,
            fg_color="transparent", hover_color=VERDE_SUAVE, text_color=VERDE, cursor="hand2",
            font=fuente, command=lambda: actualizador.buscar(self, colores, self.btn_actualizar))
        self.btn_actualizar.ancho_automatico = True
        actualizador._poner_texto(self.btn_actualizar, "Buscar actualización")
        self.btn_actualizar.pack(side="left", padx=6, pady=5)

        # Acceso oculto «Administrador» (gris, pequeño), junto a los enlaces.
        self.lbl_admin = admin.agregar_enlace(pie, self)
        self.lbl_admin.grid_forget()
        self.lbl_admin.pack(side="left", padx=(18, 6))

        self.lbl_barra_der = ctk.CTkLabel(
            pie, text=f"Impresora: No configurada  ·  v{VERSION}", text_color=TEXTO,
            font=ctk.CTkFont(family="Segoe UI", size=15),
        )
        self.lbl_barra_der.pack(side="right", padx=18)
        # Estado de la nube (sincronización de asistencia), a la izquierda de impresora y versión.
        self.lbl_nube = ctk.CTkLabel(
            pie, text="Nube: conectando...", text_color=TEXTO_SUAVE,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
        )
        self.lbl_nube.pack(side="right", padx=(8, 4))
        self.after(4000, lambda: actualizador.buscar(self, colores, self.btn_actualizar, silencioso=True))
        self.after(1500, self._iniciar_nube)

    def _iniciar_nube(self):
        try:
            from logica import sincronizacion as sinc
            sinc.iniciar()
        except Exception:
            pass
        self._refrescar_nube()

    def _refrescar_nube(self):
        try:
            from logica import sincronizacion as sinc
            texto = sinc.texto_estado()
            color = ROJO if "sin internet" in texto else (VERDE if "conectada" in texto else TEXTO_SUAVE)
            self.lbl_nube.configure(text=texto, text_color=color)
        except Exception:
            pass
        self.after(3000, self._refrescar_nube)

    def crear_vistas(self):
        self.vista_inicio = self.generar_vista_inicio()
        self.vista_impresion = VistaImpresion(self.contenedor_vistas, colores)
        self.vista_kileados = VistaKileados(self.contenedor_vistas, colores)
        self.vista_historial = VistaHistorial(self.contenedor_vistas, colores)
        self.vista_personalizada = VistaPersonalizada(self.contenedor_vistas, colores)
        self.vista_ajustes = VistaAjustes(self.contenedor_vistas, colores)
        self.vista_ofertas = VistaOfertas(self.contenedor_vistas, colores, self)
        self.vista_mermas = VistaMovimientos(
            self.contenedor_vistas, colores,
            tipo="MERMA",
            titulo="Mermas",
            subtitulo="Registra productos dañados, caducados o rotos. Los registros no se borran ni se editan.",
        )
        self.vista_uso_interno = VistaMovimientos(
            self.contenedor_vistas, colores,
            tipo="USO_INTERNO",
            titulo="Uso interno",
            subtitulo="Registra productos tomados para uso de la tienda o bodega. Los registros no se borran ni se editan.",
        )
        self.vista_asistencia = VistaAsistencia(self.contenedor_vistas, colores, cambiar_pin=self._abrir_cambiar_pin)

    def al_cerrar(self):
        try:
            self.vista_ofertas.cerrar()
        except Exception:
            pass
        self.destroy()

    def _marcar_pestana(self, nombre_vista):
        if nombre_vista == "Inicio":
            self.barra_regreso.grid_forget()
            return
        nombres = {d: t for t, d, _ic, _c in PESTANAS}
        self.lbl_seccion.configure(text=nombres.get(nombre_vista, nombre_vista))
        self.barra_regreso.grid(row=2, column=0, sticky="ew", padx=24, pady=(8, 8))

    def mostrar_vista(self, nombre_vista):
        vistas = {
            "Inicio": self.vista_inicio,
            "Impresión": self.vista_impresion,
            "Kileados": self.vista_kileados,
            "Historial": self.vista_historial,
            "Personalizada": self.vista_personalizada,
            "Ajustes": self.vista_ajustes,
            "Ofertas": self.vista_ofertas,
            "Mermas": self.vista_mermas,
            "Uso interno": self.vista_uso_interno,
            "Asistencia": self.vista_asistencia,
        }
        for vista in vistas.values():
            vista.grid_forget()
        if nombre_vista != "Ofertas":
            self.vista_ofertas.ocultar()
        if nombre_vista not in vistas:
            return
        self._vista_actual = nombre_vista
        self._marcar_pestana(nombre_vista)

        if nombre_vista == "Inicio":
            self.actualizar_dashboard_inicio()
            self.vista_inicio.grid(row=0, column=0, sticky="nsew")
            return

        if nombre_vista == "Historial":
            self.vista_historial.cargar_historial()
        elif nombre_vista == "Mermas":
            self.vista_mermas.refrescar()
        elif nombre_vista == "Uso interno":
            self.vista_uso_interno.refrescar()
        elif nombre_vista == "Asistencia":
            self.vista_asistencia.refrescar()
        vistas[nombre_vista].grid(row=0, column=0, padx=24, pady=(0, 4), sticky="nsew")
        if nombre_vista == "Ofertas":
            self.vista_ofertas.mostrar()

    # ------------------------------------------------- vista Inicio
    def generar_vista_inicio(self):
        frame = ctk.CTkFrame(self.contenedor_vistas, fg_color="transparent", corner_radius=0)
        frame.grid_columnconfigure(0, weight=50, uniform="col")
        frame.grid_columnconfigure(1, weight=50, uniform="col")
        frame.grid_rowconfigure(0, weight=1)
        F = lambda s, b=False: ctk.CTkFont(family="Segoe UI", size=s, weight="bold" if b else "normal")

        # ---------------- Izquierda: Secciones ----------------
        izq = ctk.CTkFrame(frame, corner_radius=20, fg_color=TARJETA, border_width=1, border_color=BORDE_TARJETA)
        izq.grid(row=0, column=0, sticky="nsew", padx=(24, 8), pady=(0, 2))
        izq.grid_columnconfigure(0, weight=1)
        izq.grid_rowconfigure(1, weight=1)
        self.caja_secciones = izq

        cab = ctk.CTkFrame(izq, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 4))
        ctk.CTkLabel(cab, text="Secciones", text_color=VERDE, font=F(26, True)).pack(side="left")

        self.menu_circulos = ctk.CTkFrame(izq, fg_color="transparent", corner_radius=0)
        self.menu_circulos.grid(row=1, column=0, sticky="nsew", padx=14, pady=(4, 12))
        self.menu_circulos.grid_columnconfigure((0, 1, 2), weight=1, uniform="circulos")

        secciones = [p for p in PESTANAS if p[1] != "Inicio"]
        for fila in range((len(secciones) + 2) // 3):
            self.menu_circulos.grid_rowconfigure(fila, weight=1, uniform="filas_circulos")
        self.circulos = {}
        self._tam_circulo = 150
        for i, (texto, destino, tipo_ic, _color) in enumerate(secciones):
            celda = ctk.CTkFrame(self.menu_circulos, fg_color="transparent", corner_radius=0)
            celda.grid(row=i // 3, column=i % 3, sticky="nsew", padx=4, pady=4)
            centro = ctk.CTkFrame(celda, fg_color="transparent", corner_radius=0)
            centro.pack(expand=True)
            t = self._tam_circulo
            normal = ctk.CTkImage(light_image=_circulo_seccion(destino, tipo_ic, t), size=(t, t))
            hover = ctk.CTkImage(light_image=_circulo_seccion(destino, tipo_ic, t, True), size=(t, t))
            boton = ctk.CTkLabel(centro, text="", image=normal, width=t, height=t, cursor="hand2", fg_color="transparent")
            boton.pack(side="top", pady=(0, 8))
            nombre = ctk.CTkLabel(centro, text=texto, text_color=TEXTO, font=F(20, True), cursor="hand2")
            nombre.pack()
            self.circulos[destino] = {"boton": boton, "nombre": nombre, "tipo": tipo_ic, "normal": normal, "hover": hover, "celda": celda}

            def abrir(_e=None, d=destino):
                self.mostrar_vista(d)

            def entrar(_e=None, d=destino):
                c = self.circulos[d]
                c["boton"].configure(image=c["hover"])

            def salir(_e=None, d=destino):
                c = self.circulos[d]
                c["boton"].configure(image=c["normal"])

            for w in (celda, boton, nombre):
                w.bind("<Button-1>", abrir)
                w.bind("<Enter>", entrar, add="+")
                w.bind("<Leave>", salir, add="+")

        # ---------------- Derecha: Resumen ----------------
        der = ctk.CTkFrame(frame, corner_radius=20, fg_color=TARJETA, border_width=1, border_color=BORDE_TARJETA)
        self.resumen_inicio = der
        der.grid(row=0, column=1, sticky="nsew", padx=(8, 24), pady=(0, 2))
        der.grid_columnconfigure(0, weight=1)
        der.grid_rowconfigure(2, weight=1)

        cab2 = ctk.CTkFrame(der, fg_color="transparent")
        cab2.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 4))
        ctk.CTkLabel(cab2, image=ctk.CTkImage(light_image=_icono("calendario", "#D9720F", 40), size=(36, 36)), text="").pack(side="left", padx=(0, 10))
        ctk.CTkLabel(cab2, text="Resumen", text_color="#8A4B08", font=F(26, True)).pack(side="left")

        info_grid = ctk.CTkFrame(der, fg_color="transparent")
        info_grid.grid(row=1, column=0, sticky="ew", padx=18, pady=(4, 10))
        info_grid.grid_columnconfigure((0, 1), weight=1, uniform="inf")

        def _card_info(r, c, titulo, valor_ini, color_val, suave):
            bg = "#EEF5E8" if suave else "#FFFFFF"
            card = ctk.CTkFrame(info_grid, corner_radius=14, fg_color=bg, border_width=1, border_color="#E3DCCB")
            card.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 6, 6 if c == 0 else 0), pady=(0 if r == 0 else 6, 6 if r == 0 else 0))
            ctk.CTkLabel(card, text=titulo, text_color=TEXTO, font=F(16, True), anchor="w").pack(anchor="w", padx=14, pady=(8, 0))
            lbl_v = ctk.CTkLabel(card, text=valor_ini, text_color=color_val, font=F(22, True), anchor="w")
            lbl_v.pack(anchor="w", padx=14, pady=(0, 8))
            return lbl_v

        self.lbl_m1 = _card_info(0, 0, "Base de Datos:", "Conectada", "#0B7A68", False)
        self.lbl_m2 = _card_info(0, 1, "Precios Cambiados:", "0", TEXTO, True)
        self.lbl_m3 = _card_info(1, 0, "Productos Nuevos:", "0", TEXTO, False)
        self.lbl_m4 = _card_info(1, 1, "Última Actualización:", "Nunca", TEXTO, True)

        card_neg = ctk.CTkFrame(der, corner_radius=14, fg_color="#FDF1EA", border_width=1, border_color="#F0D9CC")
        card_neg.grid(row=2, column=0, sticky="nsew", padx=18, pady=(0, 16))
        card_neg.grid_columnconfigure(0, weight=1)
        card_neg.grid_rowconfigure(2, weight=1)
        tit = ctk.CTkFrame(card_neg, fg_color="transparent")
        tit.grid(row=0, column=0, sticky="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(tit, image=ctk.CTkImage(light_image=_icono("flecha_abajo", ROJO, 40), size=(30, 30)), text="").pack(side="left", padx=(0, 8))
        ctk.CTkLabel(tit, text="Productos en menos cero", text_color="#B3261E", font=F(20, True)).pack(side="left")
        ctk.CTkLabel(card_neg, text="Revisar productos con existencia en cero o negativo", text_color=TEXTO,
                     font=F(15), anchor="w").grid(row=1, column=0, sticky="w", padx=52, pady=(0, 4))
        self.scroll_negativos = ctk.CTkScrollableFrame(card_neg, fg_color="transparent")
        self.scroll_negativos.grid(row=2, column=0, sticky="nsew", padx=36, pady=(0, 10))
        return frame

    # ------------------------------------------------- reloj y checadas de Inicio
    # ------------------------------------------------- ajuste de tamaños
    def _programar_ajuste(self, evento=None):
        if evento is not None and evento.widget is not self:
            return
        if getattr(self, "_trabajo_ajuste", None):
            self.after_cancel(self._trabajo_ajuste)
        self._trabajo_ajuste = self.after(90, self._acomodar)

    def _acomodar(self):
        self._trabajo_ajuste = None
        escala = self._get_window_scaling() or 1
        ancho = self.winfo_width() / escala
        alto = self.winfo_height() / escala
        if ancho < 200:
            return
        if self._papel_img is not None:
            alto_p = 46 if alto >= 860 else 28
            orig_w, orig_h = self._papel_img.size
            nuevo = (max(1, int(ancho)), max(1, int(orig_h * ancho / orig_w)))
            if nuevo[1] > alto_p + 14:
                nuevo = (int(orig_w * (alto_p + 14) / orig_h), alto_p + 14)
            if nuevo != self._papel_tam:
                self._papel_tam = nuevo
                self.lbl_papel.configure(image=ctk.CTkImage(light_image=self._papel_img, size=nuevo), height=nuevo[1])

        por_ancho = int((ancho - 130) / 6) - 22
        por_alto = int((alto - 250) / 2) - 52
        t = max(80, min(210, por_ancho, por_alto))
        if t != self._tam_circulo:
            self._tam_circulo = t
            for destino, c in self.circulos.items():
                c["normal"] = ctk.CTkImage(light_image=_circulo_seccion(destino, c["tipo"], t), size=(t, t))
                c["hover"] = ctk.CTkImage(light_image=_circulo_seccion(destino, c["tipo"], t, True), size=(t, t))
                c["boton"].configure(image=c["normal"], width=t, height=t)
            for texto, destino, _i, _c in PESTANAS:
                if destino in self.circulos:
                    self.circulos[destino]["nombre"].configure(
                        font=ctk.CTkFont(family="Segoe UI", size=15 if ancho < 1150 else 20, weight="bold"),
                        wraplength=int((ancho - 140) / 6))

    def actualizar_dashboard_inicio(self):
        impresora = str(cargar_configuracion().get("impresora_activa", "No configurada"))
        if len(impresora) > 36:
            impresora = impresora[:33] + "..."
        self.lbl_barra_der.configure(text=f"Impresora: {impresora}  ·  v{VERSION}")

        for w in self.scroll_negativos.winfo_children():
            w.destroy()

        conn = None
        try:
            conn = obtener_conexion_db()
            c = conn.cursor()
            self.lbl_m1.configure(text="Conectada", text_color="#00806E")

            hoy_str = datetime.now().strftime("%Y-%m-%d")
            c.execute("SELECT COUNT(*) FROM Historial_Precios WHERE tipo_movimiento = 'CAMBIO PRECIO' AND fecha LIKE ?", (f"{hoy_str}%",))
            self.lbl_m2.configure(text=str(c.fetchone()[0]))

            c.execute("SELECT COUNT(*) FROM Historial_Precios WHERE tipo_movimiento = 'ALTA NUEVA' AND fecha LIKE ?", (f"{hoy_str}%",))
            self.lbl_m3.configure(text=str(c.fetchone()[0]))

            c.execute("SELECT MAX(fecha) FROM Historial_Precios")
            u_fecha_str = c.fetchone()[0]
            texto_sync = "Nunca"
            if u_fecha_str:
                try:
                    u_fecha = datetime.strptime(u_fecha_str[:19], "%Y-%m-%d %H:%M:%S")
                    dif = (datetime.now().date() - u_fecha.date()).days
                    if dif == 0:
                        texto_sync = f"Hoy {u_fecha.strftime('%I:%M %p').lstrip('0')}"
                    elif dif == 1:
                        texto_sync = "Ayer"
                    elif dif == 2:
                        texto_sync = "Antier"
                    else:
                        texto_sync = f"Hace {dif} días"
                except Exception:
                    pass
            self.lbl_m4.configure(text=texto_sync)

            c.execute("SELECT nombre, existencia FROM Productos WHERE existencia < 0 ORDER BY existencia ASC LIMIT 40")
            negativos = c.fetchall()
            if not negativos:
                ctk.CTkLabel(
                    self.scroll_negativos, text="¡Sin productos en menos cero!",
                    text_color=colores["exito"], font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
                ).pack(anchor="w", padx=8, pady=6)
            else:
                for nom, exis in negativos:
                    ex_txt = int(exis) if float(exis).is_integer() else round(float(exis), 2)
                    nom_corto = str(nom)
                    if len(nom_corto) > 34:
                        nom_corto = nom_corto[:31] + "..."
                    ctk.CTkLabel(
                        self.scroll_negativos, text=f"●  {nom_corto} [{ex_txt}]",
                        text_color="#1E462D",
                        font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
                        anchor="w",
                    ).pack(fill="x", padx=8, pady=3)
        except Exception:
            self.lbl_m1.configure(text="Sin conexión", text_color="#C62828")
            ctk.CTkLabel(
                self.scroll_negativos, text="No se pudo leer la base de datos.",
                text_color="#C62828", font=ctk.CTkFont(family="Segoe UI", size=13),
            ).pack(anchor="w", padx=8, pady=6)
        finally:
            if conn is not None:
                conn.close()


    def _abrir_cambiar_pin(self, numero=None, temporal=False):
        win = ctk.CTkToplevel(self)
        win.title("Cambiar mi PIN")
        win.geometry("560x680" if temporal else "560x620")
        win.configure(fg_color=CREMA)
        win.transient(self)
        win.grab_set()
        F = lambda s, b=False: ctk.CTkFont(family="Segoe UI", size=s, weight="bold" if b else "normal")
        ctk.CTkLabel(win, text="Cambiar mi PIN", font=F(28, True), text_color=VERDE).pack(pady=(22, 4))
        if temporal:
            ctk.CTkLabel(
                win, text="Tu PIN es temporal, cámbialo ahora",
                font=F(20, True), text_color="#B8610F", wraplength=500,
            ).pack(pady=(0, 8))
        ctk.CTkLabel(
            win, text="Escribe tu número de empleado, tu PIN actual y el PIN nuevo dos veces.",
            font=F(16), text_color=TEXTO, wraplength=500,
        ).pack(pady=(0, 12))

        campos = {}
        for clave, etiqueta, oculto in (
            ("numero", "Número de empleado", False),
            ("actual", "PIN actual", True),
            ("nuevo", "PIN nuevo (6 números)", True),
            ("repetir", "Repite el PIN nuevo", True),
        ):
            ctk.CTkLabel(win, text=etiqueta, font=F(17, True), text_color=TEXTO).pack(anchor="w", padx=48)
            ent = ctk.CTkEntry(win, height=46, font=F(20), show="•" if oculto else "", corner_radius=10)
            ent.pack(fill="x", padx=48, pady=(2, 10))
            campos[clave] = ent
        if numero:
            campos["numero"].insert(0, str(numero))

        aviso = ctk.CTkLabel(win, text="", font=F(16, True), text_color=ROJO, wraplength=480)
        aviso.pack(pady=(4, 8))

        def guardar():
            numero = campos["numero"].get().strip()
            actual = campos["actual"].get().strip()
            nuevo = campos["nuevo"].get().strip()
            repetir = campos["repetir"].get().strip()
            if not numero or not actual or not nuevo or not repetir:
                aviso.configure(text="Llena todos los datos.", text_color=ROJO)
                return
            if not nuevo.isdigit() or len(nuevo) != 6:
                aviso.configure(text="El PIN nuevo debe tener 6 números.", text_color=ROJO)
                return
            if nuevo != repetir:
                aviso.configure(text="Los dos PIN nuevos no son iguales.", text_color=ROJO)
                return
            if nuevo == actual:
                aviso.configure(text="El PIN nuevo debe ser diferente al PIN actual.", text_color=ROJO)
                return
            aviso.configure(text="Guardando…", text_color=TEXTO)
            win.update_idletasks()
            from logica import sincronizacion as sinc
            try:
                codigo = sinc.cambiar_pin_propio(numero, actual, nuevo)
            except sinc.ErrorNube as e:
                if e.sin_internet:
                    aviso.configure(text="Para cambiar tu PIN necesitas internet. Conéctate e inténtalo otra vez.", text_color=ROJO)
                else:
                    aviso.configure(text="No se pudo cambiar el PIN. Inténtalo otra vez.", text_color=ROJO)
                return
            except Exception:
                aviso.configure(text="No se pudo cambiar el PIN. Inténtalo otra vez.", text_color=ROJO)
                return
            texto = sinc.MENSAJES_PIN.get(codigo, "No se pudo cambiar el PIN. Inténtalo otra vez.")
            if codigo == "ok":
                try:
                    from logica import asistencia as asi
                    conn = asi.obtener_conexion()
                    try:
                        sal, h, vueltas = asi._hash_pin(nuevo)
                        conn.execute(
                            """UPDATE empleados SET pin_sal=?, pin_hash=?, pin_vueltas=?,
                                      pin_pendiente=0, pin_temporal=0 WHERE numero_empleado=?""",
                            (sal, h, vueltas, numero),
                        )
                        conn.commit()
                    finally:
                        conn.close()
                    sinc.sincronizar_pronto()
                except Exception:
                    pass
                aviso.configure(text=texto, text_color=VERDE)
            else:
                aviso.configure(text=texto, text_color=ROJO)

        ctk.CTkButton(
            win, text="Guardar mi PIN nuevo", height=52, corner_radius=12,
            fg_color=VERDE, hover_color=VERDE_OSCURO, font=F(20, True), command=guardar,
        ).pack(fill="x", padx=48, pady=(4, 8))
        ctk.CTkButton(
            win, text="Cancelar", height=44, corner_radius=12,
            fg_color="#E7DCC6", hover_color="#D8C9AA", text_color=TEXTO, font=F(18, True), command=win.destroy,
        ).pack(fill="x", padx=48, pady=(0, 18))

if __name__ == "__main__":
    app = DashboardEtiquetas()
    app.mainloop()
