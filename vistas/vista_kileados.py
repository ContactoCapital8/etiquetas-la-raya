import customtkinter as ctk
from tkinter import messagebox, Listbox
import re

from logica.base_datos import cargar_datos_desde_db
from logica.impresora_kileados import motor_de_impresion_kileados

class VistaKileados(ctk.CTkFrame):
    def __init__(self, master, colores):
        super().__init__(master, corner_radius=30, fg_color=colores["blanco_tarjetas"], 
                         border_width=1, border_color=colores["lila_claro"])
        self.colores = colores

        # --- ENCABEZADO ---
        frame_top = ctk.CTkFrame(self, fg_color="transparent")
        frame_top.pack(fill="x", padx=40, pady=(40, 10))
        
        encabezado = ctk.CTkFrame(frame_top, fg_color="transparent")
        encabezado.pack(side="left")
        ctk.CTkLabel(encabezado, text="Generador de QR", 
                     font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), 
                     text_color=colores["morado_intenso"]).pack(anchor="w")
        ctk.CTkLabel(encabezado, text="Kileados", 
                     font=ctk.CTkFont(family="Segoe UI", size=14), 
                     text_color=colores["texto_secundario"]).pack(anchor="w")

        # --- PANEL CENTRAL DE BÚSQUEDA ---
        panel_busqueda = ctk.CTkFrame(self, corner_radius=20, fg_color=colores["fondo_principal"])
        panel_busqueda.pack(fill="both", expand=True, padx=40, pady=20)

        ctk.CTkLabel(panel_busqueda, text="🔎 Busca el producto a kilear:", 
                     font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
                     text_color=colores["texto_principal"]).pack(anchor="w", padx=30, pady=(20, 10))

        self.entry_buscar = ctk.CTkEntry(panel_busqueda, placeholder_text="Nombre del producto...", font=ctk.CTkFont(family="Segoe UI", size=15), height=40)
        self.entry_buscar.pack(fill="x", padx=30, pady=(0, 10))
        self.entry_buscar.bind("<KeyRelease>", self.realizar_busqueda)

        # Listbox para los resultados
        self.listbox_res = Listbox(panel_busqueda, font=("Segoe UI", 12), selectbackground=colores["lavanda_medio"], 
                                   relief="flat", bg=colores["blanco_tarjetas"], highlightthickness=1, highlightcolor=colores["lila_claro"])
        self.listbox_res.pack(fill="both", expand=True, padx=30, pady=(0, 20))

        # --- SECCIÓN INFERIOR (CANTIDAD Y BOTÓN) ---
        panel_inferior = ctk.CTkFrame(self, fg_color="transparent")
        panel_inferior.pack(fill="x", padx=40, pady=(0, 40))

        # Cuadro de cantidad
        ctk.CTkLabel(panel_inferior, text="Cantidad de etiquetas:", font=ctk.CTkFont(family="Segoe UI", size=15)).pack(side="left")
        
        # En CTk usamos un Entry pequeño centrado como Spinbox numérico
        self.entry_cantidad = ctk.CTkEntry(panel_inferior, width=60, font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), justify="center")
        self.entry_cantidad.insert(0, "1")
        self.entry_cantidad.pack(side="left", padx=15)

        # Botón Imprimir
        self.btn_imprimir = ctk.CTkButton(panel_inferior, text="🖨️ IMPRIMIR CÓDIGOS", height=50, corner_radius=12,
                                          fg_color=colores["violeta_brillante"], hover_color=colores["morado_intenso"],
                                          font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), command=self.ejecutar_impresion)
        self.btn_imprimir.pack(side="right", fill="x", expand=True, padx=(20, 0))

    def realizar_busqueda(self, event):
        texto = self.entry_buscar.get().lower().strip()
        self.listbox_res.delete(0, ctk.END)
        if not texto: return
        df = cargar_datos_desde_db()
        if df.empty: return
        palabras = texto.split()
        mask = df['nombre'].astype(str).str.lower().apply(lambda x: all(p in x for p in palabras))
        for _, row in df[mask].head(40).iterrows():
            self.listbox_res.insert(ctk.END, f"{str(row.get('nombre', ''))} [{str(row.get('codigo', '')).replace('.0', '')}]")

    def ejecutar_impresion(self):
        seleccion = self.listbox_res.curselection()
        if not seleccion:
            messagebox.showwarning("Atención", "Selecciona un producto de la lista.")
            return
            
        texto_seleccionado = self.listbox_res.get(seleccion[0])
        match = re.search(r'\[(.*?)\]$', texto_seleccionado)
        
        if match:
            codigo_1 = match.group(1).strip()
            nombre = texto_seleccionado.rsplit('[', 1)[0].strip()
            
            try: cantidad = int(self.entry_cantidad.get())
            except: cantidad = 1
            
            exito, msj = motor_de_impresion_kileados(codigo_1, nombre, cantidad)
            if not exito: messagebox.showerror("Error", msj)