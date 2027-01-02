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


def _icono_boton_checada(tipo, tam=34):
    """Iconos blancos de los 4 botones de checada (entrada, comida, regreso, salida)."""
    n = 160
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W = "#FFFFFF"
    w = 12
    if tipo == "ENTRADA":  # puerta con flecha hacia adentro
        d.line((30, 146, 30, 16, 104, 16, 104, 146), fill=W, width=w)
        d.line((16, 146, 146, 146), fill=W, width=w)
        d.ellipse((84, 76, 96, 88), fill=W)
        d.line((150, 80, 112, 80), fill=W, width=w)
        d.polygon([(124, 60), (124, 100), (104, 80)], fill=W)
    elif tipo == "SALIDA_COMIDA":  # tenedor y cuchillo
        d.line((48, 16, 48, 146), fill=W, width=w)
        for xx in (30, 48, 66):
            d.line((xx, 14, xx, 58), fill=W, width=9)
        d.line((30, 56, 66, 56), fill=W, width=9)
        d.polygon([(112, 14), (128, 40), (122, 80), (104, 80), (100, 40)], fill=W)
        d.line((113, 78, 113, 146), fill=W, width=w)
    elif tipo == "REGRESO_COMIDA":  # caja (cubo) de regreso
        d.polygon([(80, 12), (146, 46), (80, 80), (14, 46)], outline=W, width=w)
        d.line((14, 46, 14, 116, 80, 150, 146, 116, 146, 46), fill=W, width=w)
        d.line((80, 80, 80, 150), fill=W, width=w)
    elif tipo == "SALIDA":  # puerta con flecha hacia afuera
        d.line((30, 146, 30, 16, 96, 16, 96, 146), fill=W, width=w)
        d.line((16, 146, 120, 146), fill=W, width=w)
        d.ellipse((76, 76, 88, 88), fill=W)
        d.line((104, 80, 140, 80), fill=W, width=w)
        d.polygon([(128, 60), (128, 100), (150, 80)], fill=W)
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
    """Encuentra al colaborador activo cuyo PIN coincide (el PIN va cifrado; se compara igual que en Asistencia)."""
    from logica import asistencia as asi
    pin = str(pin or "").strip()
    if not pin:
        raise ValueError("Escribe tu PIN.")
    conn = asi.obtener_conexion()
    try:
        filas = conn.execute("SELECT * FROM empleados").fetchall()
    finally:
        conn.close()
    coinciden = [dict(f) for f in filas if asi._verificar_pin_row(f, pin)]
    activos = [f for f in coinciden if f["activo"]]
    if len(activos) == 1:
        return activos[0]
    if len(activos) > 1:
        raise ValueError("Este PIN coincide con más de un colaborador. Checa en la pestaña Asistencia con tu número de empleado.")
    if coinciden:
        raise ValueError("Este empleado está dado de baja.")
    raise ValueError("PIN incorrecto.")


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

        # 2. Pestañas de navegación (siempre visibles)
        self.barra_pestanas = ctk.CTkFrame(self, fg_color="transparent")
        self.barra_pestanas.grid(row=2, column=0, sticky="ew", padx=24, pady=(4, 6))
        self.pestanas = {}
        for i, (texto, destino, tipo_ic, color_ic) in enumerate(PESTANAS):
            self.barra_pestanas.grid_columnconfigure(i, weight=1, uniform="tab")
            ic = ctk.CTkImage(light_image=_icono(tipo_ic, color_ic, 44), size=(44, 44))
            ic_act = ctk.CTkImage(light_image=_icono(tipo_ic, "#FFFFFF", 44), size=(44, 44))
            b = ctk.CTkButton(
                self.barra_pestanas, text=texto, image=ic, compound="top",
                height=92, corner_radius=16, border_width=2, border_color=BORDE_TARJETA,
                fg_color=TARJETA, hover_color="#F1E8D4", text_color=TEXTO,
                font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
                command=lambda d=destino: self.mostrar_vista(d),
            )
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 5, 0 if i == len(PESTANAS) - 1 else 5))
            self.pestanas[destino] = (b, ic, ic_act)

        # Barra antigua de «← Inicio»: se conserva oculta (las pestañas son la navegación).
        self.barra_regreso = ctk.CTkFrame(self, corner_radius=0, fg_color=VERDE, height=1)
        self.btn_inicio = ctk.CTkButton(self.barra_regreso, text="← Inicio", command=lambda: self.mostrar_vista("Inicio"))
        self.lbl_seccion = ctk.CTkLabel(self.barra_regreso, text="")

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
        self._tick_reloj_inicio()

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
            pie, text="Nube: conectando…", text_color=TEXTO_SUAVE,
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
        self.vista_asistencia = VistaAsistencia(self.contenedor_vistas, colores)

    def al_cerrar(self):
        try:
            self.vista_ofertas.cerrar()
        except Exception:
            pass
        self.destroy()

    def _marcar_pestana(self, nombre_vista):
        activa = PESTANA_PADRE.get(nombre_vista, nombre_vista)
        for destino, (b, ic, ic_act) in self.pestanas.items():
            if destino == activa:
                b.configure(fg_color=VERDE, hover_color=VERDE_OSCURO, text_color="#FFFFFF",
                            border_color=VERDE_OSCURO, image=ic_act)
            else:
                b.configure(fg_color=TARJETA, hover_color="#F1E8D4", text_color=TEXTO,
                            border_color=BORDE_TARJETA, image=ic)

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
            self._actualizar_sugerencia_inicio()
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

    # ------------------------------------------------- vista Inicio v1.0.6
    def generar_vista_inicio(self):
        frame = ctk.CTkFrame(self.contenedor_vistas, fg_color="transparent", corner_radius=0)
        frame.grid_columnconfigure(0, weight=50, uniform="col")
        frame.grid_columnconfigure(1, weight=50, uniform="col")
        frame.grid_rowconfigure(0, weight=1)
        F = lambda s, b=False: ctk.CTkFont(family="Segoe UI", size=s, weight="bold" if b else "normal")

        # ---------------- Izquierda: Registrar asistencia ----------------
        izq = ctk.CTkFrame(frame, corner_radius=20, fg_color=TARJETA, border_width=1, border_color=BORDE_TARJETA)
        izq.grid(row=0, column=0, sticky="nsew", padx=(24, 8), pady=(0, 2))
        izq.grid_columnconfigure(0, weight=1)
        izq.grid_rowconfigure(1, weight=1)

        cab = ctk.CTkFrame(izq, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 4))
        ctk.CTkLabel(cab, image=ctk.CTkImage(light_image=_icono("reloj", VERDE, 40), size=(36, 36)), text="").pack(side="left", padx=(0, 10))
        ctk.CTkLabel(cab, text="Registrar asistencia", text_color=VERDE, font=F(26, True)).pack(side="left")

        ctk.CTkButton(
            cab, text="Cambiar mi PIN", width=190, height=46, corner_radius=12,
            fg_color="#D97818", hover_color="#B8610F", text_color="#FFFFFF",
            font=F(18, True), command=self._abrir_cambiar_pin,
        ).pack(side="left", padx=(18, 0))

        cuerpo = ctk.CTkFrame(izq, fg_color="transparent")
        cuerpo.grid(row=1, column=0, sticky="nsew", padx=20, pady=(4, 6))
        cuerpo.grid_columnconfigure(0, weight=0)
        cuerpo.grid_columnconfigure(1, weight=1)
        cuerpo.grid_rowconfigure(0, weight=0)

        self.lbl_reloj_analogico = ctk.CTkLabel(cuerpo, text="")
        self.lbl_reloj_analogico.grid(row=0, column=0, padx=(4, 18), sticky="n")
        self._reloj_minuto = None

        der_reloj = ctk.CTkFrame(cuerpo, fg_color="transparent")
        der_reloj.grid(row=0, column=1, sticky="new")
        fila_hora = ctk.CTkFrame(der_reloj, fg_color="transparent")
        fila_hora.pack(anchor="w", pady=(4, 0))
        self.lbl_hora_grande = ctk.CTkLabel(fila_hora, text="00:00", text_color=TEXTO, font=F(64, True))
        self.lbl_hora_grande.pack(side="left")
        self.lbl_ampm = ctk.CTkLabel(fila_hora, text="a. m.", text_color=TEXTO, font=F(24, True))
        self.lbl_ampm.pack(side="left", padx=(10, 0), pady=(22, 0))
        self.lbl_fecha_inicio = ctk.CTkLabel(der_reloj, text="", text_color=TEXTO_SUAVE, font=F(16))
        self.lbl_fecha_inicio.pack(anchor="w")

        self.ent_pin_inicio = ctk.CTkEntry(
            der_reloj, placeholder_text="Escribe tu PIN", show="•", height=52, corner_radius=12,
            border_width=2, border_color="#CFC3A8", fg_color="#FFFFFF", text_color=TEXTO,
            font=F(20),
        )
        self.ent_pin_inicio.pack(fill="x", pady=(12, 0))
        self.ent_pin_inicio.bind("<KeyRelease>", self._actualizar_sugerencia_inicio)

        botones = ctk.CTkFrame(cuerpo, fg_color="transparent")
        botones.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        cuerpo.grid_rowconfigure(2, weight=1)
        botones.grid_columnconfigure((0, 1), weight=1, uniform="chk")
        estilos = {
            "ENTRADA": ("#146C2E", "#0E5222"),
            "SALIDA_COMIDA": ("#D9720F", "#B55C08"),
            "REGRESO_COMIDA": ("#1565C0", "#0F4E96"),
            "SALIDA": ("#C62828", "#A51F1F"),
        }
        self.botones_inicio_checada = {}
        self._iconos_checada = {}
        for i, (clave, texto) in enumerate((("ENTRADA", "Entrada"), ("SALIDA_COMIDA", "Salida a comida"),
                                            ("REGRESO_COMIDA", "Regreso de comida"), ("SALIDA", "Salida"))):
            fg, hv = estilos[clave]
            ic = ctk.CTkImage(light_image=_icono_boton_checada(clave, 40), size=(32, 32))
            self._iconos_checada[clave] = ic
            b = ctk.CTkButton(
                botones, text=texto, image=ic, compound="left", height=64, corner_radius=14,
                fg_color=fg, hover_color=hv, text_color="#FFFFFF", border_width=0, border_color="#FFD54F",
                font=F(20, True), command=lambda t=clave: self._checar_inicio(t),
            )
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0 if i % 2 == 0 else 6, 6 if i % 2 == 0 else 0), pady=5)
            self.botones_inicio_checada[clave] = b

        self.lbl_te_toca = ctk.CTkLabel(izq, text="Te toca: Entrada", text_color=TEXTO, font=F(16, True))
        self.lbl_te_toca.grid(row=3, column=0, pady=(0, 2))
        self.lbl_resultado_inicio = ctk.CTkLabel(
            izq, text="Escribe tu PIN y presiona el botón que te toca.", text_color=TEXTO_SUAVE, font=F(15, True),
            wraplength=560,
        )
        self.lbl_resultado_inicio.grid(row=4, column=0, pady=(0, 10), padx=16)

        # ---------------- Derecha: Resumen ----------------
        der = ctk.CTkFrame(frame, corner_radius=20, fg_color=TARJETA, border_width=1, border_color=BORDE_TARJETA)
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
    def _tick_reloj_inicio(self):
        ahora = datetime.now()
        h12 = ahora.hour % 12 or 12
        self.lbl_hora_grande.configure(text=f"{h12}:{ahora.minute:02d}")
        self.lbl_ampm.configure(text="a. m." if ahora.hour < 12 else "p. m.")
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        self.lbl_fecha_inicio.configure(text=f"{dias[ahora.weekday()].capitalize()} {ahora.strftime('%d/%m/%Y')}")
        minuto = (ahora.hour, ahora.minute, self._tam_reloj())
        if minuto != self._reloj_minuto:
            self._reloj_minuto = minuto
            t = minuto[2]
            self.lbl_reloj_analogico.configure(image=ctk.CTkImage(light_image=_reloj_analogico(ahora, t * 3), size=(t, t)))
        self.after(1000, self._tick_reloj_inicio)

    def _tam_reloj(self):
        return getattr(self, "_tam_reloj_actual", 150)

    def _actualizar_sugerencia_inicio(self, _e=None):
        from logica import asistencia as asi
        sug = "ENTRADA"
        pin = self.ent_pin_inicio.get().strip()
        if pin:
            try:
                emp = empleado_por_pin(pin)
                sug = asi.sugerir_siguiente_checada(emp["numero_empleado"])
            except Exception:
                sug = "ENTRADA"
        self.lbl_te_toca.configure(text=f"Te toca: {asi.ETIQUETAS_TIPO.get(sug, 'Entrada')}")
        for k, b in self.botones_inicio_checada.items():
            b.configure(border_width=4 if (pin and k == sug) else 0)

    def _checar_inicio(self, tipo):
        """Misma validación y mismo guardado (cadena de hashes) que el checador de Asistencia."""
        from logica import asistencia as asi
        pin = self.ent_pin_inicio.get().strip()
        self.ent_pin_inicio.delete(0, "end")
        if not pin:
            self.lbl_resultado_inicio.configure(text="Escribe tu PIN.", text_color=ROJO)
            self._actualizar_sugerencia_inicio()
            return
        try:
            emp = empleado_por_pin(pin)
            reg = asi.registrar_checada(emp["numero_empleado"], pin, tipo)
        except Exception as ex:
            self.lbl_resultado_inicio.configure(text=str(ex), text_color=ROJO)
            self._actualizar_sugerencia_inicio()
            return
        etiq = asi.ETIQUETAS_TIPO[tipo]
        texto = f"✓ {reg['nombre_empleado']} — {etiq} registrada a las {reg['hora']} ({reg['sucursal']})"
        propia = str(emp.get("sucursal") or "").strip()
        aqui = str(reg.get("sucursal") or "").strip()
        if propia and aqui and propia != aqui and propia != "Sin sucursal":
            texto = f"✓ {reg['nombre_empleado']} — {etiq} registrada. Registrado en {aqui} (tu sucursal es {propia})"
        self.lbl_resultado_inicio.configure(text=texto, text_color=VERDE)
        sig = asi.sugerir_siguiente_checada(emp["numero_empleado"])
        self.lbl_te_toca.configure(text=f"Siguiente: {asi.ETIQUETAS_TIPO.get(sig, 'Entrada')}")
        for b in self.botones_inicio_checada.values():
            b.configure(border_width=0)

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

        alto_tab = 92 if alto >= 860 else (80 if alto >= 800 else 70)
        if alto_tab != getattr(self, "_alto_tab", None):
            self._alto_tab = alto_tab
            t_ic = 44 if alto_tab >= 92 else (38 if alto_tab >= 80 else 32)
            for destino, (b, _i, _a) in self.pestanas.items():
                tipo_ic = dict((d, t) for _x, d, t, _c in PESTANAS)[destino]
                color_ic = dict((d, c) for _x, d, _t, c in PESTANAS)[destino]
                ic = ctk.CTkImage(light_image=_icono(tipo_ic, color_ic, 44), size=(t_ic, t_ic))
                ic_act = ctk.CTkImage(light_image=_icono(tipo_ic, "#FFFFFF", 44), size=(t_ic, t_ic))
                b.configure(height=alto_tab)
                self.pestanas[destino] = (b, ic, ic_act)
            self._marcar_pestana(getattr(self, "_vista_actual", "Inicio"))
        grande = alto >= 860 and ancho >= 1500
        t = 170 if grande else 124
        if t != getattr(self, "_tam_reloj_actual", None):
            self._tam_reloj_actual = t
            self._reloj_minuto = None
            self.lbl_hora_grande.configure(font=ctk.CTkFont(family="Segoe UI", size=76 if grande else 56, weight="bold"))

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


    def _abrir_cambiar_pin(self):
        win = ctk.CTkToplevel(self)
        win.title("Cambiar mi PIN")
        win.geometry("560x620")
        win.configure(fg_color=CREMA)
        win.transient(self)
        win.grab_set()
        F = lambda s, b=False: ctk.CTkFont(family="Segoe UI", size=s, weight="bold" if b else "normal")
        ctk.CTkLabel(win, text="Cambiar mi PIN", font=F(28, True), text_color=VERDE).pack(pady=(22, 4))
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
                        conn.execute(
                            "UPDATE empleados SET pin_pendiente = 0 WHERE numero_empleado = ?",
                            (numero,),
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
