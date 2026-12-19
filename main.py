import customtkinter as ctk
from PIL import Image
import json
import os
import sys
import random
from datetime import datetime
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
        self.geometry("1100x750")
        self.configure(fg_color=colores["fondo_principal"])
        self.minsize(950, 650)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.contenedor_vistas = ctk.CTkFrame(self, fg_color="transparent")
        self.contenedor_vistas.grid(row=0, column=1, sticky="nsew")
        self.contenedor_vistas.grid_rowconfigure(0, weight=1)
        self.contenedor_vistas.grid_columnconfigure(0, weight=1)

        self.crear_vistas()
        self.crear_menu_lateral()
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
        self.vista_inicio.grid_forget()
        self.vista_impresion.grid_forget()
        self.vista_kileados.grid_forget()
        self.vista_historial.grid_forget()
        self.vista_personalizada.grid_forget()
        self.vista_ajustes.grid_forget() 
        self.vista_ofertas.grid_forget()
        if nombre_vista != "Ofertas":
            self.vista_ofertas.ocultar()

        for btn, nombre in self.botones_menu:
            if nombre == nombre_vista:
                btn.configure(fg_color=colores["lila_claro"], text_color=colores["morado_intenso"])
            else:
                btn.configure(fg_color="transparent", text_color=colores["texto_secundario"])

        if nombre_vista == "Inicio":
            self.actualizar_dashboard_inicio()
            self.vista_inicio.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
        elif nombre_vista == "Impresión":
            self.vista_impresion.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
        elif nombre_vista == "Kileados":
            self.vista_kileados.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
        elif nombre_vista == "Historial":
            self.vista_historial.cargar_historial()
            self.vista_historial.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
        elif nombre_vista == "Personalizada":
            self.vista_personalizada.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
        elif nombre_vista == "Ajustes":
            self.vista_ajustes.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
        elif nombre_vista == "Ofertas":
            self.vista_ofertas.grid(row=0, column=0, padx=(10, 30), pady=30, sticky="nsew")
            self.vista_ofertas.mostrar()

    def crear_menu_lateral(self):
        self.frame_menu = ctk.CTkFrame(self, corner_radius=0, fg_color=colores["blanco_tarjetas"])
        self.frame_menu.grid(row=0, column=0, sticky="nsew")
        self.frame_menu.grid_rowconfigure(8, weight=1) 

        self.lbl_titulo = ctk.CTkLabel(self.frame_menu, text="LA RAYA", font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), text_color=colores["morado_intenso"])
        self.lbl_titulo.grid(row=0, column=0, padx=30, pady=(40, 40))

        opciones_menu = [("Inicio", 1), ("Impresión", 2), ("Kileados", 3), ("Historial", 4), ("Personalizada", 5), ("Ofertas", 6), ("Ajustes", 7)]
        self.botones_menu = []
        for texto, fila in opciones_menu:
            btn = ctk.CTkButton(self.frame_menu, text=texto, corner_radius=12, height=45, text_color=colores["texto_secundario"], fg_color="transparent", hover_color=colores["rosa_pastel"], font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), anchor="w", command=lambda t=texto: self.mostrar_vista(t))
            btn.grid(row=fila, column=0, sticky="ew", padx=20, pady=5)
            self.botones_menu.append((btn, texto))

        # Texto discreto para entrar a las herramientas de administrador.
        # Botón discreto "Buscar actualización" (con la versión) y, abajo, "Administrador".
        actualizador.agregar_boton(self.frame_menu, self, colores, row=9)
        admin.agregar_enlace(self.frame_menu, self, row=10, column=0, sticky="sw", padx=34, pady=(0, 14))

    def generar_vista_inicio(self):
        frame = ctk.CTkFrame(self.contenedor_vistas, corner_radius=30, fg_color=colores["blanco_tarjetas"], border_width=1, border_color=colores["lila_claro"])
        frame.grid_columnconfigure(0, weight=6); frame.grid_columnconfigure(1, weight=4); frame.grid_rowconfigure(2, weight=1)

        self.card_banner = ctk.CTkFrame(frame, corner_radius=20, fg_color=colores["violeta_brillante"])
        self.card_banner.grid(row=0, column=0, padx=(30, 10), pady=(30, 10), sticky="nsew")
        self.card_banner.grid_rowconfigure(0, weight=1); self.card_banner.grid_columnconfigure(0, weight=1)
        
        self.lbl_banner = ctk.CTkLabel(self.card_banner, text="", corner_radius=20)
        self.lbl_banner.grid(row=0, column=0, sticky="nsew")

        card_header_der = ctk.CTkFrame(frame, corner_radius=20, fg_color=colores["rosa_pastel"])
        card_header_der.grid(row=0, column=1, padx=(10, 30), pady=(30, 10), sticky="nsew")
        ctk.CTkLabel(card_header_der, text="Impresora Seleccionada:", font=ctk.CTkFont(family="Segoe UI", size=13), text_color=colores["texto_secundario"]).pack(anchor="w", padx=20, pady=(20, 0))
        self.lbl_imp_activa = ctk.CTkLabel(card_header_der, text="Cargando...", font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=colores["morado_intenso"])
        self.lbl_imp_activa.pack(anchor="w", padx=20, pady=(5, 20))

        frame_grid = ctk.CTkFrame(frame, fg_color="transparent")
        frame_grid.grid(row=1, column=0, columnspan=2, padx=30, pady=10, sticky="nsew")
        frame_grid.grid_columnconfigure((0, 1, 2, 3), weight=1)

        def crear_metrica(titulo, col, color_fondo, color_texto):
            t = ctk.CTkFrame(frame_grid, corner_radius=15, fg_color=color_fondo, border_width=1, border_color=colores["lila_claro"])
            t.grid(row=0, column=col, padx=10, pady=10, sticky="nsew")
            ctk.CTkLabel(t, text=titulo, font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), text_color=colores["texto_secundario"]).pack(anchor="w", padx=15, pady=(15, 0))
            lbl_valor = ctk.CTkLabel(t, text="0", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"), text_color=color_texto)
            lbl_valor.pack(anchor="w", padx=15, pady=(5, 15))
            return lbl_valor

        self.lbl_m1 = crear_metrica("Base de Datos", 0, colores["blanco_tarjetas"], colores["exito"])
        self.lbl_m2 = crear_metrica("Precios Cambiados", 1, colores["lila_claro"], colores["morado_intenso"])
        self.lbl_m3 = crear_metrica("Productos Nuevos", 2, colores["blanco_tarjetas"], colores["morado_intenso"])
        self.lbl_m4 = crear_metrica("Última Actualización", 3, colores["rosa_pastel"], colores["violeta_brillante"])
        self.lbl_m4.configure(font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"))

        card_bottom_izq = ctk.CTkFrame(frame, corner_radius=20, fg_color=colores["fondo_principal"])
        card_bottom_izq.grid(row=2, column=0, padx=(30, 10), pady=(10, 30), sticky="nsew")
        card_bottom_izq.grid_rowconfigure(1, weight=1); card_bottom_izq.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card_bottom_izq, text="⚠ PRODUCTOS EN MENOS CERO", font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), text_color=colores["peligro"]).grid(row=0, column=0, sticky="w", padx=20, pady=15)
        
        self.scroll_negativos = ctk.CTkScrollableFrame(card_bottom_izq, fg_color="transparent")
        self.scroll_negativos.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 15))

        card_bottom_der = ctk.CTkFrame(frame, corner_radius=20, fg_color=colores["lila_claro"])
        card_bottom_der.grid(row=2, column=1, padx=(10, 30), pady=(10, 30), sticky="nsew")
        card_bottom_der.grid_rowconfigure(1, weight=1); card_bottom_der.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(card_bottom_der, text="💡 INSPIRACIÓN", font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), text_color=colores["violeta_brillante"]).grid(row=0, column=0, sticky="w", padx=20, pady=(15, 0))
        
        self.lbl_frase = ctk.CTkLabel(card_bottom_der, text="", font=ctk.CTkFont(family="Segoe UI", size=17, slant="italic"), text_color=colores["morado_intenso"], wraplength=250, justify="left")
        self.lbl_frase.grid(row=1, column=0, sticky="w", padx=20, pady=(10, 5))
        
        self.lbl_autor = ctk.CTkLabel(card_bottom_der, text="", font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), text_color=colores["texto_secundario"])
        self.lbl_autor.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 20))

        return frame

    def actualizar_dashboard_inicio(self):
        ruta_img = os.path.join(obtener_ruta_raiz(), "banner.png")
        if not os.path.exists(ruta_img): ruta_img = os.path.join(obtener_ruta_raiz(), "banner.jpg")
        
        if os.path.exists(ruta_img):
            try:
                img = Image.open(ruta_img)
                img_ctk = ctk.CTkImage(light_image=img, size=(500, 110))
                self.lbl_banner.configure(image=img_ctk, text="")
            except: pass
        else:
            self.lbl_banner.configure(text="Guarda una foto llamada 'banner.png' en \nla carpeta del programa para verla aquí.", text_color="white", font=ctk.CTkFont(family="Segoe UI", size=14))

        self.lbl_imp_activa.configure(text=cargar_configuracion().get("impresora_activa", "No configurada"))

        try:
            conn = obtener_conexion_db()
            c = conn.cursor()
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
                    u_fecha = datetime.strptime(u_fecha_str, "%Y-%m-%d %H:%M:%S")
                    diferencia_dias = (datetime.now().date() - u_fecha.date()).days
                    
                    if diferencia_dias == 0:
                        hora = u_fecha.strftime("%I:%M %p").lstrip("0")
                        texto_sync = f"Hoy a las {hora}"
                    elif diferencia_dias == 1:
                        texto_sync = "Ayer"
                    elif diferencia_dias == 2:
                        texto_sync = "Antier"
                    else:
                        texto_sync = f"Hace {diferencia_dias} días"
                except: pass
            self.lbl_m4.configure(text=texto_sync)

            for widget in self.scroll_negativos.winfo_children(): widget.destroy()
            
            c.execute("SELECT nombre, existencia, codigo FROM Productos WHERE existencia < 0 ORDER BY existencia ASC")
            negativos = c.fetchall()
            
            if negativos:
                for nombre, exis, codigo in negativos:
                    nom_corto = str(nombre)[:30] + "..." if len(str(nombre)) > 30 else str(nombre)
                    texto = f"{nom_corto}  [{int(exis)}]"
                    ctk.CTkLabel(self.scroll_negativos, text=texto, font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"), text_color=colores["texto_principal"]).pack(anchor="w", pady=2)
            else:
                ctk.CTkLabel(self.scroll_negativos, text="¡Todo en orden! No hay productos en existencia negativa.", font=ctk.CTkFont(family="Segoe UI", size=13), text_color=colores["exito"]).pack(anchor="w", pady=10)

            conn.close()
            self.lbl_m1.configure(text="Conectada")
        except:
            self.lbl_m1.configure(text="Error", text_color=colores["peligro"])

        frases = [
            ("El éxito es la suma de pequeños esfuerzos repetidos día tras día.", "Robert Collier"),
            ("La calidad no es un acto, es un hábito.", "Aristóteles"),
            ("Tus clientes más insatisfechos son tu mayor fuente de aprendizaje.", "Bill Gates"),
            ("No busques clientes para tus productos, busca productos para tus clientes.", "Seth Godin"),
            ("Un negocio que no hace más que dinero, es un negocio pobre.", "Henry Ford"),
            ("Si no cuidas a tus clientes, tu competidor lo hará.", "Bob Hooey"),
            ("El buen servicio al cliente cuesta menos que el mal servicio.", "Sally Gronow"),
            ("Donde hay una empresa de éxito, alguien tomó alguna vez una decisión valiente.", "Peter Drucker")
        ]
        frase, autor = random.choice(frases)
        self.lbl_frase.configure(text=f'"{frase}"')
        self.lbl_autor.configure(text=f"- {autor}")

if __name__ == "__main__":
    app = DashboardEtiquetas()
    app.mainloop()