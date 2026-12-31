import customtkinter as ctk
from PIL import Image, ImageDraw
from datetime import datetime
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
ctk.set_appearance_mode("light")


def _oscurecer(hex_color, factor=0.84):
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"#{int(r * factor):02x}{int(g * factor):02x}{int(b * factor):02x}"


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
        self.configure(fg_color=colores["fondo_principal"])
        self.minsize(950, 650)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.barra_regreso = ctk.CTkFrame(self, corner_radius=0, fg_color=colores["violeta_brillante"], height=46)
        self.barra_regreso.grid_columnconfigure(2, weight=1)
        self.btn_inicio = ctk.CTkButton(
            self.barra_regreso, text="← Inicio", width=120, height=32, corner_radius=10,
            fg_color="#FFFFFF", hover_color=colores["lila_claro"],
            text_color=colores["morado_intenso"],
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            command=lambda: self.mostrar_vista("Inicio"),
        )
        self.btn_inicio.grid(row=0, column=0, padx=(16, 14), pady=5)
        ctk.CTkLabel(
            self.barra_regreso, text="LA RAYA", text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
        ).grid(row=0, column=1, sticky="w")
        self.lbl_seccion = ctk.CTkLabel(
            self.barra_regreso, text="", text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=14),
        )
        self.lbl_seccion.grid(row=0, column=2, sticky="e", padx=20)

        self.contenedor_vistas = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.contenedor_vistas.grid(row=1, column=0, sticky="nsew")
        self.contenedor_vistas.grid_rowconfigure(0, weight=1)
        self.contenedor_vistas.grid_columnconfigure(0, weight=1)

        self.crear_vistas()
        self.mostrar_vista("Inicio")
        self.protocol("WM_DELETE_WINDOW", self.al_cerrar)

        try:
            import pyi_splash
            pyi_splash.close()
        except ImportError:
            pass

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

        if nombre_vista == "Inicio":
            self.barra_regreso.grid_remove()
            self.actualizar_dashboard_inicio()
            self.vista_inicio.grid(row=0, column=0, sticky="nsew")
            return

        self.lbl_seccion.configure(text="Imprimir etiquetas" if nombre_vista == "Impresión" else nombre_vista)
        self.barra_regreso.grid(row=0, column=0, sticky="ew")
        if nombre_vista == "Historial":
            self.vista_historial.cargar_historial()
        elif nombre_vista == "Mermas":
            self.vista_mermas.refrescar()
        elif nombre_vista == "Uso interno":
            self.vista_uso_interno.refrescar()
        elif nombre_vista == "Asistencia":
            self.vista_asistencia.refrescar()
        vistas[nombre_vista].grid(row=0, column=0, padx=16, pady=10, sticky="nsew")
        if nombre_vista == "Ofertas":
            self.vista_ofertas.mostrar()

    # ------------------------------------------------- iconos redondos v2
    def _icono_redondo(self, tipo, color_hex, tam=132):
        """Círculo de color con icono blanco (versión 2 aprobada)."""
        n = 288
        im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, n - 7, n - 7), fill=color_hex)
        w = 14
        W = "#FFFFFF"
        if tipo == "impresora":
            d.rectangle((96, 66, 192, 122), outline=W, width=w)
            d.rounded_rectangle((66, 118, 222, 186), radius=18, fill=W)
            d.rectangle((96, 168, 192, 222), fill=color_hex, outline=W, width=w)
            d.line((116, 196, 172, 196), fill=W, width=10)
        elif tipo == "bascula":
            d.line((144, 68, 144, 214), fill=W, width=w)
            d.line((70, 96, 218, 96), fill=W, width=w)
            d.line((100, 216, 188, 216), fill=W, width=w)
            for cx in (86, 202):
                d.line((cx, 96, cx - 32, 160), fill=W, width=9)
                d.line((cx, 96, cx + 32, 160), fill=W, width=9)
                d.pieslice((cx - 36, 124, cx + 36, 196), 0, 180, fill=W)
        elif tipo == "oferta":
            d.polygon([(70, 74), (150, 74), (220, 144), (144, 220), (70, 146)], outline=W, width=w)
            d.ellipse((100, 100, 126, 126), fill=W)
        elif tipo == "merma":
            d.line((82, 98, 206, 98), fill=W, width=w)
            d.line((120, 74, 168, 74), fill=W, width=w)
            d.polygon([(94, 104), (194, 104), (182, 216), (106, 216)], outline=W, width=w)
            d.line((126, 130, 130, 192), fill=W, width=10)
            d.line((162, 130, 158, 192), fill=W, width=10)
        elif tipo == "interno":
            d.polygon([(68, 106), (144, 66), (220, 106), (220, 184), (144, 224), (68, 184)], outline=W, width=w)
            d.line((68, 106, 144, 146, 220, 106), fill=W, width=12)
            d.line((144, 146, 144, 224), fill=W, width=12)
        elif tipo == "asistencia":
            d.ellipse((74, 74, 214, 214), outline=W, width=w)
            d.line((144, 104, 144, 148, 180, 168), fill=W, width=w)
        return im.resize((tam, tam), Image.LANCZOS)

    # ------------------------------------------------- vista Inicio v2
    def generar_vista_inicio(self):
        frame = ctk.CTkFrame(self.contenedor_vistas, fg_color=colores["fondo_principal"], corner_radius=0)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        # 1. Barra verde superior (impresora + versión aquí)
        barra = ctk.CTkFrame(frame, fg_color=colores["violeta_brillante"], corner_radius=0, height=54)
        barra.grid(row=0, column=0, sticky="ew")
        barra.grid_columnconfigure(2, weight=1)
        ctk.CTkLabel(
            barra, text="LA RAYA", text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
        ).grid(row=0, column=0, padx=(24, 14), pady=10, sticky="w")
        ctk.CTkLabel(
            barra, text="¿Qué quieres hacer?", text_color="#E8F5E9",
            font=ctk.CTkFont(family="Segoe UI", size=15),
        ).grid(row=0, column=1, pady=10, sticky="w")
        self.lbl_barra_der = ctk.CTkLabel(
            barra, text=f"Impresora: No configurada  ·  v{VERSION}", text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=13),
        )
        self.lbl_barra_der.grid(row=0, column=2, padx=(10, 24), pady=10, sticky="e")

        # 2. Banner arriba a todo lo ancho
        self.card_banner = ctk.CTkFrame(
            frame, corner_radius=16, fg_color=colores["blanco_tarjetas"], height=78,
        )
        self.card_banner.grid(row=1, column=0, padx=24, pady=(12, 10), sticky="ew")
        self.card_banner.grid_propagate(False)
        self.card_banner.grid_columnconfigure(0, weight=1)
        self.card_banner.grid_rowconfigure(0, weight=1)
        self.lbl_banner = ctk.CTkLabel(self.card_banner, text="")
        self.lbl_banner.grid(row=0, column=0, padx=10, pady=4)
        self._banner_img = None
        self._banner_tam = None

        # 3. Cuerpo principal: izquierda 6 botones redondos (3x2), derecha 4 recuadros + menos cero
        cuerpo = ctk.CTkFrame(frame, fg_color="transparent")
        cuerpo.grid(row=2, column=0, padx=24, pady=(0, 8), sticky="nsew")
        cuerpo.grid_columnconfigure(0, weight=58, uniform="col")
        cuerpo.grid_columnconfigure(1, weight=42, uniform="col")
        cuerpo.grid_rowconfigure(0, weight=1)

        # ---- Izquierda: 6 botones redondos sin cuadro detrás ----
        izq = ctk.CTkFrame(cuerpo, fg_color="transparent")
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        for col in range(3):
            izq.grid_columnconfigure(col, weight=1, uniform="btn")
        for fil in range(2):
            izq.grid_rowconfigure(fil, weight=1, uniform="btnr")

        self._botones_inicio = []
        especs = [
            ("Imprimir etiquetas", "etiquetas", "impresora", "#1B5E20", "Impresión"),
            ("Kileados", "venta por peso", "bascula", "#2E7D32", "Kileados"),
            ("Ofertas", "página", "oferta", "#D67B0C", "Ofertas"),
            ("Mermas", "dañados o caducados", "merma", "#C62828", "Mermas"),
            ("Uso interno", "consumo tienda", "interno", "#6A1B9A", "Uso interno"),
            ("Asistencia", "checador y RRHH", "asistencia", "#1565C0", "Asistencia"),
        ]
        for idx, (titulo, sub, tipo_ic, color_hex, destino) in enumerate(especs):
            celda = ctk.CTkFrame(izq, fg_color="transparent")
            celda.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=6, pady=4)
            celda.grid_columnconfigure(0, weight=1)
            celda.grid_rowconfigure(0, weight=1)

            interior = ctk.CTkFrame(celda, fg_color="transparent")
            interior.grid(row=0, column=0)

            im_n = self._icono_redondo(tipo_ic, color_hex, tam=128)
            im_h = self._icono_redondo(tipo_ic, _oscurecer(color_hex), tam=128)
            ctk_n = ctk.CTkImage(light_image=im_n, size=(128, 128))
            ctk_h = ctk.CTkImage(light_image=im_h, size=(128, 128))

            lbl_ic = ctk.CTkLabel(interior, image=ctk_n, text="", cursor="hand2")
            lbl_ic.pack(pady=(0, 6))
            lbl_t = ctk.CTkLabel(
                interior, text=titulo, text_color="#1B3B2B",
                font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), cursor="hand2",
            )
            lbl_t.pack()
            lbl_s = ctk.CTkLabel(
                interior, text=sub, text_color=colores["texto_secundario"],
                font=ctk.CTkFont(family="Segoe UI", size=12), cursor="hand2",
            )
            lbl_s.pack()

            def _bind(lbls, c_n, c_h, dest):
                for w in lbls:
                    w.bind("<Button-1>", lambda _e, d=dest: self.mostrar_vista(d))
                    w.bind("<Enter>", lambda _e, li=lbls[0], ih=c_h: li.configure(image=ih))
                    w.bind("<Leave>", lambda _e, li=lbls[0], in_=c_n: li.configure(image=in_))

            _bind((lbl_ic, lbl_t, lbl_s), ctk_n, ctk_h, destino)
            self._botones_inicio.append((lbl_ic, tipo_ic, color_hex, lbl_t, lbl_s, ctk_n, ctk_h))

        # ---- Derecha: 4 recuadros de información + PRODUCTOS EN MENOS CERO ----
        der = ctk.CTkFrame(cuerpo, fg_color="transparent")
        der.grid(row=0, column=1, sticky="nsew")
        der.grid_columnconfigure(0, weight=1)
        der.grid_rowconfigure(1, weight=1)

        info_grid = ctk.CTkFrame(der, fg_color="transparent")
        info_grid.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        info_grid.grid_columnconfigure((0, 1), weight=1, uniform="inf")

        def _card_info(r, c, titulo, valor_ini, color_val, suave):
            bg = "#DAEEDE" if suave else colores["blanco_tarjetas"]
            card = ctk.CTkFrame(info_grid, corner_radius=14, fg_color=bg, border_width=1, border_color="#DCE6DE")
            card.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 5, 5 if c == 0 else 0), pady=(0 if r == 0 else 5, 5 if r == 0 else 0))
            ctk.CTkLabel(
                card, text=titulo, text_color=colores["texto_secundario"],
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), anchor="w",
            ).pack(anchor="w", padx=14, pady=(10, 2))
            lbl_v = ctk.CTkLabel(
                card, text=valor_ini, text_color=color_val,
                font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"), anchor="w",
            )
            lbl_v.pack(anchor="w", padx=14, pady=(0, 10))
            return lbl_v

        self.lbl_m1 = _card_info(0, 0, "Base de Datos", "Conectada", "#00806E", False)
        self.lbl_m2 = _card_info(0, 1, "Precios Cambiados", "0", "#1E462D", True)
        self.lbl_m3 = _card_info(1, 0, "Productos Nuevos", "0", "#1E462D", False)
        self.lbl_m4 = _card_info(1, 1, "Última Actualización", "Nunca", "#1E462D", True)

        # Lista PRODUCTOS EN MENOS CERO
        card_neg = ctk.CTkFrame(der, corner_radius=14, fg_color=colores["blanco_tarjetas"], border_width=1, border_color="#DCE6DE")
        card_neg.grid(row=1, column=0, sticky="nsew")
        card_neg.grid_columnconfigure(0, weight=1)
        card_neg.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            card_neg, text="⚠ PRODUCTOS EN MENOS CERO",
            text_color="#D23232",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 6))

        self.scroll_negativos = ctk.CTkScrollableFrame(card_neg, fg_color="transparent")
        self.scroll_negativos.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 10))

        # 4. Barra blanca inferior con enlaces + acceso secreto Administrador
        pie_wrap = ctk.CTkFrame(frame, fg_color="transparent")
        pie_wrap.grid(row=3, column=0, padx=24, pady=(0, 8), sticky="ew")
        pie_wrap.grid_columnconfigure(0, weight=1)

        enlaces = ctk.CTkFrame(pie_wrap, corner_radius=12, fg_color=colores["blanco_tarjetas"], height=40)
        enlaces.grid(row=0, column=0, sticky="ew")
        enlaces.grid_propagate(False)

        items_pie = [
            ("Historial", lambda: self.mostrar_vista("Historial")),
            ("Personalizada", lambda: self.mostrar_vista("Personalizada")),
            ("Ajustes", lambda: self.mostrar_vista("Ajustes")),
            ("Buscar actualización", lambda: actualizador.buscar(self, colores, self.btn_actualizar)),
        ]
        for idx, (txt, cmd) in enumerate(items_pie):
            if idx > 0:
                ctk.CTkLabel(
                    enlaces, text="·", text_color="#90A4AE",
                    font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                ).pack(side="left", padx=6)
            if txt == "Buscar actualización":
                self.btn_actualizar = ctk.CTkButton(
                    enlaces, text=txt, width=150, height=30, corner_radius=8,
                    fg_color="transparent", hover_color=colores["rosa_pastel"],
                    text_color=colores["violeta_brillante"], anchor="w", cursor="hand2",
                    font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), command=cmd)
                self.btn_actualizar.ancho_automatico = True
                actualizador._poner_texto(self.btn_actualizar, txt)
                self.btn_actualizar.pack(side="left", padx=6, pady=5)
                continue
            lbl = ctk.CTkLabel(
                enlaces, text=txt, text_color=colores["violeta_brillante"],
                font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), cursor="hand2",
            )
            lbl.pack(side="left", padx=(18 if idx == 0 else 6, 6), pady=8)
            lbl.bind("<Button-1>", lambda _e, fn=cmd: fn())
            lbl.bind("<Enter>", lambda _e, w=lbl: w.configure(text_color=colores["morado_intenso"]))
            lbl.bind("<Leave>", lambda _e, w=lbl: w.configure(text_color=colores["violeta_brillante"]))

        admin.agregar_enlace(pie_wrap, self, row=1, column=0, sticky="w", padx=6, pady=(3, 0))

        self.after(4000, lambda: actualizador.buscar(self, colores, self.btn_actualizar, silencioso=True))

        self._tam_icono_actual = 128
        self._trabajo_ajuste = None
        frame.bind("<Configure>", self._programar_ajuste_inicio)
        return frame

    def _programar_ajuste_inicio(self, _evento=None):
        if self._trabajo_ajuste:
            self.after_cancel(self._trabajo_ajuste)
        self._trabajo_ajuste = self.after(90, self._acomodar_inicio)

    def _acomodar_inicio(self):
        self._trabajo_ajuste = None
        escala = self._get_window_scaling() or 1
        ancho = self.vista_inicio.winfo_width() / escala
        alto = self.vista_inicio.winfo_height() / escala
        if ancho < 200:
            return

        # Banner responsivo
        alto_ban = 92 if alto >= 860 else 76
        self.card_banner.configure(height=alto_ban)
        if self._banner_img is not None:
            an_max = max(320, int(ancho - 80))
            al_max = alto_ban - 10
            orig_w, orig_h = self._banner_img.size
            prop = min(an_max / orig_w, al_max / orig_h)
            nuevo = (max(1, int(orig_w * prop)), max(1, int(orig_h * prop)))
            if nuevo != self._banner_tam:
                self._banner_tam = nuevo
                self.lbl_banner.configure(image=ctk.CTkImage(light_image=self._banner_img, size=nuevo), text="")

        # Tamaño de círculos según resolución (1366x768 vs 1920x1080)
        tam_ic = 152 if (ancho >= 1500 and alto >= 840) else 124
        if tam_ic != self._tam_icono_actual:
            self._tam_icono_actual = tam_ic
            tam_tit = 18 if tam_ic >= 150 else 15
            for idx, (lbl_ic, tipo_ic, color_hex, lbl_t, lbl_s, _cn, _ch) in enumerate(self._botones_inicio):
                cn = ctk.CTkImage(light_image=self._icono_redondo(tipo_ic, color_hex, tam_ic), size=(tam_ic, tam_ic))
                ch = ctk.CTkImage(light_image=self._icono_redondo(tipo_ic, _oscurecer(color_hex), tam_ic), size=(tam_ic, tam_ic))
                lbl_ic.configure(image=cn)
                lbl_t.configure(font=ctk.CTkFont(family="Segoe UI", size=tam_tit, weight="bold"))
                for w in (lbl_ic, lbl_t, lbl_s):
                    w.bind("<Enter>", lambda _e, li=lbl_ic, ih=ch: li.configure(image=ih))
                    w.bind("<Leave>", lambda _e, li=lbl_ic, in_=cn: li.configure(image=in_))
                self._botones_inicio[idx] = (lbl_ic, tipo_ic, color_hex, lbl_t, lbl_s, cn, ch)

    def actualizar_dashboard_inicio(self):
        carpetas = [obtener_ruta_raiz()]
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and meipass not in carpetas:
            carpetas.append(meipass)
        ruta_img = None
        for carpeta in carpetas:
            for nombre in ("banner.png", "banner.jpg"):
                candidata = os.path.join(carpeta, nombre)
                if os.path.exists(candidata):
                    ruta_img = candidata
                    break
            if ruta_img:
                break

        if ruta_img and os.path.exists(ruta_img):
            try:
                with Image.open(ruta_img) as original:
                    rgba = original.convert("RGBA")
                    fondo = Image.new("RGBA", rgba.size, "white")
                    fondo.alpha_composite(rgba)
                    self._banner_img = fondo.convert("RGB")
                self._banner_tam = None
                self.card_banner.grid()
                self._acomodar_inicio()
            except Exception:
                pass
        else:
            self._banner_img = None
            self.card_banner.grid_remove()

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
                    text_color=colores["exito"], font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                ).pack(anchor="w", padx=8, pady=6)
            else:
                for nom, exis in negativos:
                    ex_txt = int(exis) if float(exis).is_integer() else round(float(exis), 2)
                    nom_corto = str(nom)
                    if len(nom_corto) > 34:
                        nom_corto = nom_corto[:31] + "..."
                    ctk.CTkLabel(
                        self.scroll_negativos, text=f"{nom_corto} [{ex_txt}]",
                        text_color="#1E462D",
                        font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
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


if __name__ == "__main__":
    app = DashboardEtiquetas()
    app.mainloop()
