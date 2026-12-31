import customtkinter as ctk
from PIL import Image, ImageDraw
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
import admin
import actualizador
from version import VERSION

def obtener_ruta_raiz():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))

def cargar_configuracion():
    ruta = os.path.join(obtener_ruta_raiz(), "config.json")
    
    config_default = {
        "colores": {
            "fondo_principal": "#F0F7F4", "blanco_tarjetas": "#FFFFFF", "morado_intenso": "#1B5E20", 
            "violeta_brillante": "#2E7D32", "lavanda_medio": "#81C784", "lila_claro": "#C8E6C9", 
            "rosa_pastel": "#E8F5E9", "texto_principal": "#212121", "texto_secundario": "#546E7A", 
            "exito": "#00897B", "peligro": "#E53935"
        }
    }
    
    if os.path.exists(ruta):
        try:
            with open(ruta, "r") as archivo:
                config = json.load(archivo)
                
            if config.get("colores", {}).get("morado_intenso") == "#4A148C":
                config["colores"] = config_default["colores"]
                with open(ruta, "w") as f: json.dump(config, f, indent=4)
                    
            if "colores" not in config: config["colores"] = config_default["colores"]
            return config
        except: return config_default
    else: return config_default

config = cargar_configuracion()
colores = config["colores"]
ctk.set_appearance_mode("light")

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
        margen_x = int(24 * escala)
        margen_y = int((56 if area_windows else 100) * escala)
        ancho = max(950, min(1600, int((ancho_real - margen_x) / escala)))
        alto = max(650, min(960, int((alto_real - margen_y) / escala)))
        x = izq + max(0, (ancho_real - int(ancho * escala)) // 2)
        y = arriba + max(0, (alto_real - int(alto * escala) - int(40 * escala)) // 2)
        self.geometry(f"{ancho}x{alto}+{x}+{y}")
        self.configure(fg_color=colores["fondo_principal"])
        self.minsize(950, 650)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.barra_regreso = ctk.CTkFrame(self, corner_radius=0, fg_color=colores["violeta_brillante"], height=46)
        self.barra_regreso.grid_columnconfigure(2, weight=1)
        self.btn_inicio = ctk.CTkButton(self.barra_regreso, text="← Inicio", width=120, height=32, corner_radius=10,
                                        fg_color="#FFFFFF", hover_color=colores["lila_claro"],
                                        text_color=colores["morado_intenso"],
                                        font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                                        command=lambda: self.mostrar_vista("Inicio"))
        self.btn_inicio.grid(row=0, column=0, padx=(16, 14), pady=5)
        ctk.CTkLabel(self.barra_regreso, text="LA RAYA", text_color="#FFFFFF",
                     font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold")).grid(row=0, column=1, sticky="w")
        self.lbl_seccion = ctk.CTkLabel(self.barra_regreso, text="", text_color="#FFFFFF",
                                        font=ctk.CTkFont(family="Segoe UI", size=14))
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

    def al_cerrar(self):
        # Cierra el navegador integrado de Ofertas antes de salir.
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
        vistas[nombre_vista].grid(row=0, column=0, padx=16, pady=10, sticky="nsew")
        if nombre_vista == "Ofertas":
            self.vista_ofertas.mostrar()

    def _icono_tablero(self, tipo, color):
        """Iconos sencillos dibujados dentro de un círculo blanco."""
        n = 144
        im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((2, 2, n - 3, n - 3), fill="white")
        w = 8
        if tipo == "impresora":
            d.rectangle((48, 32, 96, 62), outline=color, width=w)
            d.rounded_rectangle((32, 60, 112, 96), radius=9, fill=color)
            d.rectangle((48, 88, 96, 114), fill="white", outline=color, width=w)
            d.line((60, 101, 84, 101), fill=color, width=5)
        elif tipo == "bascula":
            d.line((72, 34, 72, 108), fill=color, width=w)
            d.line((34, 48, 110, 48), fill=color, width=w)
            d.line((50, 110, 94, 110), fill=color, width=w)
            for x in (42, 102):
                d.line((x, 48, x - 18, 82), fill=color, width=5)
                d.line((x, 48, x + 18, 82), fill=color, width=5)
                d.pieslice((x - 20, 62, x + 20, 102), 0, 180, fill=color)
        elif tipo == "oferta":
            d.polygon([(34, 36), (76, 36), (112, 72), (72, 112), (34, 76)], outline=color, width=w)
            d.ellipse((49, 49, 63, 63), fill=color)
        elif tipo == "merma":
            d.line((40, 48, 104, 48), fill=color, width=w)
            d.line((60, 36, 84, 36), fill=color, width=w)
            d.polygon([(46, 52), (98, 52), (92, 110), (52, 110)], outline=color, width=w)
        elif tipo == "interno":
            d.polygon([(32, 52), (72, 32), (112, 52), (112, 94), (72, 114), (32, 94)], outline=color, width=w)
            d.line((32, 52, 72, 72, 112, 52), fill=color, width=6)
            d.line((72, 72, 72, 114), fill=color, width=6)
        elif tipo == "asistencia":
            d.ellipse((36, 36, 108, 108), outline=color, width=w)
            d.line((72, 52, 72, 74, 90, 84), fill=color, width=w)
        return ctk.CTkImage(light_image=im, dark_image=im, size=(48, 48))

    def generar_vista_inicio(self):
        frame = ctk.CTkFrame(self.contenedor_vistas, corner_radius=0, fg_color=colores["fondo_principal"])
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        barra = ctk.CTkFrame(frame, corner_radius=0, fg_color=colores["violeta_brillante"], height=68)
        barra.grid(row=0, column=0, sticky="ew")
        barra.grid_columnconfigure(2, weight=1)
        self.lbl_titulo = ctk.CTkLabel(barra, text="LA RAYA", text_color="#FFFFFF",
                                       font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"))
        self.lbl_titulo.grid(row=0, column=0, padx=(32, 28), pady=14)
        ctk.CTkLabel(barra, text="¿Qué quieres hacer?", text_color="#FFFFFF",
                     font=ctk.CTkFont(family="Segoe UI", size=17)).grid(row=0, column=1, sticky="w")
        self.lbl_imp_activa = ctk.CTkLabel(barra, text="Impresora: Cargando...", text_color="#FFFFFF",
                                           font=ctk.CTkFont(family="Segoe UI", size=14))
        self.lbl_imp_activa.grid(row=0, column=3, sticky="e", padx=(10, 6))
        ctk.CTkLabel(barra, text=f"·  v{VERSION}", text_color="#FFFFFF",
                     font=ctk.CTkFont(family="Segoe UI", size=14)).grid(row=0, column=4, padx=(0, 32))

        self.card_banner = ctk.CTkFrame(frame, corner_radius=14, fg_color="#FFFFFF")
        self.card_banner.grid(row=1, column=0, padx=32, pady=(14, 0), sticky="ew")
        self.card_banner.grid_columnconfigure(0, weight=1)
        self.lbl_banner = ctk.CTkLabel(self.card_banner, text="", height=1)
        self.lbl_banner.grid(row=0, column=0, pady=4)
        self._banner_img = None
        self._banner_tam = None

        tablero = ctk.CTkFrame(frame, corner_radius=0, fg_color="transparent")
        tablero.grid(row=2, column=0, padx=23, pady=12, sticky="nsew")
        tablero.grid_columnconfigure((0, 1, 2), weight=1, uniform="tablero")
        tablero.grid_rowconfigure((0, 1), weight=1, uniform="tablero")

        opciones = [
            ("Imprimir etiquetas", "Normal, oferta o promo", "Impresión", "#1B5E20", "#144A19", "impresora"),
            ("Kileados", "Venta por peso", "Kileados", "#2E7D32", "#246628", "bascula"),
            ("Ofertas", "Página de ofertas", "Ofertas", "#D17A0B", "#B56808", "oferta"),
            ("Mermas", "Próximamente", None, "#C9A3A2", None, "merma"),
            ("Uso interno", "Próximamente", None, "#B7A4C0", None, "interno"),
            ("Asistencia", "Próximamente", None, "#9FB3C4", None, "asistencia"),
        ]
        self.tarjetas_tablero = {}
        self._textos_tablero = []
        for i, (titulo, desc, destino, color, hover, icono) in enumerate(opciones):
            activo = destino is not None
            tarjeta = ctk.CTkFrame(tablero, corner_radius=18, fg_color=color, width=100, height=100)
            tarjeta.grid(row=i // 3, column=i % 3, padx=9, pady=7, sticky="nsew")
            tarjeta.grid_propagate(False)
            tarjeta.grid_columnconfigure(0, weight=1)
            tarjeta.grid_rowconfigure((0, 4), weight=1)

            lbl_icono = ctk.CTkLabel(tarjeta, text="", image=self._icono_tablero(icono, color), height=48)
            lbl_icono.grid(row=1, column=0, sticky="w", padx=24, pady=(8, 6))
            f_titulo = ctk.CTkFont(family="Segoe UI", size=24, weight="bold")
            f_desc = ctk.CTkFont(family="Segoe UI", size=14)
            lbl_titulo = ctk.CTkLabel(tarjeta, text=titulo, anchor="w", height=34,
                                      text_color="#FFFFFF" if activo else "#4A4A4A", font=f_titulo)
            lbl_titulo.grid(row=2, column=0, sticky="ew", padx=24)
            lbl_desc = ctk.CTkLabel(tarjeta, text=desc, anchor="w", height=22,
                                    text_color="#FFFFFF" if activo else "#4A4A4A", font=f_desc)
            lbl_desc.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 8))
            self._textos_tablero.extend([(f_titulo, 24, 32), (f_desc, 14, 18), (lbl_icono, 48, 64)])

            tarjeta.habilitado = activo
            self.tarjetas_tablero[titulo] = tarjeta
            if activo:
                def abrir(_e=None, v=destino):
                    self.mostrar_vista(v)

                def entrar(_e=None, t=tarjeta, h=hover):
                    t.configure(fg_color=h)

                def salir(_e=None, t=tarjeta, c=color):
                    def revisar():
                        try:
                            x, y = t.winfo_pointerxy()
                            dentro = (t.winfo_rootx() <= x < t.winfo_rootx() + t.winfo_width()
                                      and t.winfo_rooty() <= y < t.winfo_rooty() + t.winfo_height())
                            t.configure(fg_color=t._color_hover if dentro else c)
                        except Exception:
                            pass
                    t.after_idle(revisar)

                tarjeta._color_hover = hover
                for elemento in (tarjeta, lbl_icono, lbl_titulo, lbl_desc):
                    elemento.bind("<Button-1>", abrir)
                    elemento.bind("<Enter>", entrar)
                    elemento.bind("<Leave>", salir)
                    try:
                        elemento.configure(cursor="hand2")
                    except Exception:
                        pass

        pie = ctk.CTkFrame(frame, corner_radius=16, fg_color=colores["blanco_tarjetas"])
        pie.grid(row=3, column=0, padx=32, pady=(0, 0), sticky="ew")
        pie.grid_columnconfigure(0, weight=1)
        enlaces = ctk.CTkFrame(pie, fg_color="transparent")
        enlaces.grid(row=0, column=0, sticky="w", padx=(12, 0), pady=8)

        def separador(col):
            ctk.CTkLabel(enlaces, text="•", width=12, text_color=colores["texto_secundario"],
                         font=ctk.CTkFont(family="Segoe UI", size=14)).grid(row=0, column=col, padx=2)

        self.enlaces_inicio = {}
        for i, texto in enumerate(("Historial", "Personalizada", "Ajustes")):
            b = ctk.CTkButton(enlaces, text=texto, width=20, height=30, corner_radius=8,
                              fg_color="transparent", hover_color=colores["rosa_pastel"],
                              text_color=colores["morado_intenso"],
                              font=ctk.CTkFont(family="Segoe UI", size=14),
                              command=lambda t=texto: self.mostrar_vista(t))
            medida = ctk.CTkFont(family="Segoe UI", size=14).measure(texto)
            b.configure(width=medida + 18)
            b.grid(row=0, column=i * 2)
            separador(i * 2 + 1)
            self.enlaces_inicio[texto] = b

        self.btn_actualizar = ctk.CTkButton(
            enlaces, text="Buscar actualización", width=150, height=30, corner_radius=8,
            fg_color="transparent", hover_color=colores["rosa_pastel"],
            text_color=colores["morado_intenso"], anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            command=lambda: actualizador.buscar(self, colores, self.btn_actualizar))
        self.btn_actualizar.ancho_automatico = True
        actualizador._poner_texto(self.btn_actualizar, "Buscar actualización")
        self.btn_actualizar.grid(row=0, column=6)
        self.enlaces_inicio["Buscar actualización"] = self.btn_actualizar

        self.btn_negativos = ctk.CTkButton(
            pie, text="Productos en negativo: 0", width=20, height=30, corner_radius=8,
            fg_color="transparent", hover_color="#FFEBEE", text_color="#D32F2F",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=self.mostrar_negativos)
        self.btn_negativos.grid(row=0, column=1, sticky="e", padx=(6, 12), pady=8)
        self._negativos = []
        self._negativos_error = False
        self._ventana_negativos = None

        # Mismo acceso discreto de siempre; sigue pidiendo la contraseña.
        admin.agregar_enlace(frame, self, row=4, column=0, sticky="sw", padx=44, pady=(2, 6))

        self._modo_grande = None
        self._banner_alto = None
        self.after(4000, lambda: actualizador.buscar(self, colores, self.btn_actualizar, silencioso=True))
        frame.bind("<Configure>", self._acomodar_inicio)
        return frame

    def _acomodar_inicio(self, event=None):
        escala = self._get_window_scaling() or 1
        ancho = int(self.winfo_width() / escala)
        alto = int(self.winfo_height() / escala)
        if ancho < 100 or alto < 100:
            return
        grande = ancho >= 1500 and alto >= 850
        if grande != self._modo_grande:
            self._modo_grande = grande
            for obj, normal, maximo in self._textos_tablero:
                valor = maximo if grande else normal
                if isinstance(obj, ctk.CTkFont):
                    obj.configure(size=valor)
                else:
                    obj.cget("image").configure(size=(valor, valor))
                    obj.configure(height=valor)
        alto_banner = 108 if alto >= 850 else (70 if alto >= 720 else 54)
        if self._banner_img is not None:
            bw, bh = self._banner_img.size
            factor = min(alto_banner / bh, max(100, ancho - 100) / bw)
            tam = (max(1, int(bw * factor)), max(1, int(bh * factor)))
            if tam != self._banner_tam:
                self._banner_tam = tam
                imagen = ctk.CTkImage(light_image=self._banner_img, dark_image=self._banner_img, size=tam)
                self.lbl_banner.configure(image=imagen, text="")
                self._banner_ctk = imagen

    def _poner_aviso_negativos(self, texto, color):
        fuente = ctk.CTkFont(family="Segoe UI", size=14, weight="bold")
        self.btn_negativos.configure(text=texto, text_color=color, width=fuente.measure(texto) + 20)

    def mostrar_negativos(self):
        if self._ventana_negativos is not None and self._ventana_negativos.winfo_exists():
            self._ventana_negativos.lift()
            self._ventana_negativos.focus_force()
            return
        win = ctk.CTkToplevel(self)
        self._ventana_negativos = win
        win.title("Productos en negativo")
        win.geometry("560x520")
        win.configure(fg_color=colores["blanco_tarjetas"])
        win.transient(self)
        titulo = ("No se pudo leer la base de datos" if self._negativos_error
                  else f"Productos en negativo: {len(self._negativos)}")
        ctk.CTkLabel(win, text=titulo, text_color="#D32F2F",
                     font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold")).pack(anchor="w", padx=24, pady=(20, 12))
        ctk.CTkButton(win, text="Cerrar", width=120, height=36, fg_color=colores["violeta_brillante"],
                      hover_color=colores["morado_intenso"], command=win.destroy).pack(side="bottom", pady=(8, 18))

        # Tabla sencilla: abre rápido aunque haya cientos de productos.
        from tkinter import ttk
        cuerpo = ctk.CTkFrame(win, fg_color="#FFFFFF")
        cuerpo.pack(fill="both", expand=True, padx=20, pady=(0, 4))
        if self._negativos:
            tabla = ttk.Treeview(cuerpo, columns=("nombre", "codigo", "existencia"), show="headings", selectmode="browse")
            for col, texto, ancho, ancla in (
                ("nombre", "Producto", 310, "w"),
                ("codigo", "Código", 100, "center"),
                ("existencia", "Existencia", 90, "center"),
            ):
                tabla.heading(col, text=texto)
                tabla.column(col, width=ancho, minwidth=60, anchor=ancla)
            estilo = ttk.Style(win)
            estilo.configure("Treeview", font=("Segoe UI", 11), rowheight=28)
            estilo.configure("Treeview.Heading", font=("Segoe UI", 11, "bold"))
            barra = ctk.CTkScrollbar(cuerpo, command=tabla.yview)
            tabla.configure(yscrollcommand=barra.set)
            barra.pack(side="right", fill="y")
            tabla.pack(side="left", fill="both", expand=True)
            for nombre, exis, codigo in self._negativos:
                cantidad = int(exis) if float(exis).is_integer() else exis
                tabla.insert("", "end", values=(nombre, codigo, cantidad))
        else:
            texto = ("Revisa que la base de datos esté disponible." if self._negativos_error
                     else "¡Todo en orden! No hay productos en existencia negativa.")
            ctk.CTkLabel(cuerpo, text=texto, text_color=colores["texto_principal"]).pack(padx=20, pady=30)
        win.bind("<Escape>", lambda e: win.destroy())
        win.after(100, win.lift)

    def actualizar_dashboard_inicio(self):
        # Banner: primero junto al programa (por si una sucursal lo personaliza),
        # si no, el que viene incluido dentro del programa (_internal\banner.png).
        carpetas = [obtener_ruta_raiz()]
        interna = getattr(sys, "_MEIPASS", None)
        if interna and os.path.abspath(interna) != os.path.abspath(carpetas[0]):
            carpetas.append(interna)
        ruta_img = ""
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
        if len(impresora) > 42:
            impresora = impresora[:39] + "..."
        self.lbl_imp_activa.configure(text=f"Impresora: {impresora}")

        conn = None
        try:
            conn = obtener_conexion_db()
            c = conn.cursor()
            c.execute("SELECT nombre, existencia, codigo FROM Productos WHERE existencia < 0 ORDER BY existencia ASC")
            self._negativos = c.fetchall()
            self._negativos_error = False
            self._poner_aviso_negativos(f"Productos en negativo: {len(self._negativos)}",
                                        "#D32F2F" if self._negativos else colores["exito"])
        except Exception:
            self._negativos = []
            self._negativos_error = True
            self._poner_aviso_negativos("No se pudo leer la base de datos", "#D32F2F")
        finally:
            if conn is not None:
                conn.close()


if __name__ == "__main__":
    app = DashboardEtiquetas()
    app.mainloop()