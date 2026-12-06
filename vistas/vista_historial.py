import customtkinter as ctk
from tkinter import ttk
import pandas as pd
from datetime import datetime

from logica.base_datos import obtener_conexion_db

class VistaHistorial(ctk.CTkFrame):
    def __init__(self, master, colores):
        super().__init__(master, corner_radius=30, fg_color=colores["blanco_tarjetas"], 
                         border_width=1, border_color=colores["lila_claro"])
        self.colores = colores

        # --- ENCABEZADO ---
        frame_top = ctk.CTkFrame(self, fg_color="transparent")
        frame_top.pack(fill="x", padx=40, pady=(40, 20))
        
        ctk.CTkLabel(frame_top, text="Historial de Actualizaciones", font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), text_color=colores["morado_intenso"]).pack(side="left")
                     
        ctk.CTkButton(frame_top, text="🔄 REFRESCAR DATOS", height=40, corner_radius=12,
                      fg_color=colores["lavanda_medio"], hover_color=colores["violeta_brillante"],
                      font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                      command=self.cargar_historial).pack(side="right")

        # --- CONTENEDOR DE LA TABLA ---
        frame_tabla = ctk.CTkFrame(self, corner_radius=20, fg_color=colores["fondo_principal"])
        frame_tabla.pack(fill="both", expand=True, padx=40, pady=(0, 40))

        self.estilizar_tabla()

        scroll_y = ttk.Scrollbar(frame_tabla, orient="vertical")
        scroll_x = ttk.Scrollbar(frame_tabla, orient="horizontal")

        self.tree = ttk.Treeview(frame_tabla, columns=("Fecha", "Mov", "Nombre", "P. Anterior", "P. Nuevo"), 
                                 show="headings", yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        
        scroll_y.config(command=self.tree.yview)
        scroll_x.config(command=self.tree.xview)

        scroll_y.pack(side="right", fill="y", pady=15, padx=(0, 15))
        scroll_x.pack(side="bottom", fill="x", padx=15, pady=(0, 15))
        self.tree.pack(side="left", fill="both", expand=True, padx=(15, 0), pady=(15, 0))

        columnas = [
            ("Fecha", "Fecha", 80, "center"),
            ("Mov", "Movimiento", 100, "center"),
            ("Nombre", "Producto", 300, "w"),
            ("P. Anterior", "Precio Ant.", 100, "e"),
            ("P. Nuevo", "Precio Nuevo", 100, "e")
        ]

        for col, titulo, ancho, ancla in columnas:
            self.tree.heading(col, text=titulo)
            self.tree.column(col, width=ancho, anchor=ancla)

        self.tree.tag_configure('sube', foreground=colores["peligro"])
        self.tree.tag_configure('baja', foreground=colores["exito"])
        self.tree.tag_configure('nuevo', foreground=colores["violeta_brillante"])
        self.tree.tag_configure('normal', foreground=colores["texto_principal"])

        self.cargar_historial()

    def estilizar_tabla(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#FFFFFF", foreground=self.colores["texto_principal"], rowheight=35, fieldbackground="#FFFFFF", borderwidth=0, font=("Segoe UI", 11))
        style.configure("Treeview.Heading", background=self.colores["fondo_principal"], foreground=self.colores["morado_intenso"], font=("Segoe UI", 12, "bold"), borderwidth=0)
        style.map('Treeview', background=[('selected', self.colores["lila_claro"])], foreground=[('selected', self.colores["morado_intenso"])])

    def cargar_historial(self):
        for item in self.tree.get_children(): 
            self.tree.delete(item)
            
        try:
            conn = obtener_conexion_db()
            df_h = pd.read_sql_query("SELECT fecha, tipo_movimiento, nombre, precio_anterior, precio_nuevo FROM Historial_Precios ORDER BY id DESC LIMIT 200", conn)
            conn.close()

            if df_h.empty:
                # Si no hay datos, mostramos un mensaje amigable en la tabla
                self.tree.insert("", "end", values=("-", "-", "Aún no hay historial. Actualiza precios para ver los cambios.", "-", "-"), tags=('normal',))
                return

            for _, row in df_h.iterrows():
                fila = list(row)
                try:
                    fecha_obj = datetime.strptime(fila[0], "%Y-%m-%d %H:%M:%S")
                    fila[0] = fecha_obj.strftime("%d/%m  %H:%M")
                except: pass

                mov = str(fila[1]).upper()
                if "ALTA" in mov: fila[1] = "NUEVO"
                elif "CAMBIO" in mov: fila[1] = "CAMBIO"

                p_ant = float(fila[3])
                p_nue = float(fila[4])
                fila[3] = f"${p_ant:.2f}"
                
                etiqueta_color = 'normal'
                
                if "NUEVO" in fila[1]:
                    etiqueta_color = 'nuevo'
                    fila[4] = f"${p_nue:.2f}"
                elif p_nue > p_ant and p_ant != 0.0:
                    etiqueta_color = 'sube'
                    fila[4] = f"▲ ${p_nue:.2f}" 
                elif p_nue < p_ant and p_ant != 0.0:
                    etiqueta_color = 'baja'
                    fila[4] = f"▼ ${p_nue:.2f}" 
                else:
                    fila[4] = f"${p_nue:.2f}"

                self.tree.insert("", "end", values=fila, tags=(etiqueta_color,))
        except Exception as e:
            self.tree.insert("", "end", values=("-", "-", "Aún no hay historial de cambios registrados.", "-", "-"), tags=('normal',))