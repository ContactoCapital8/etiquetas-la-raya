import customtkinter as ctk
from tkinter import messagebox
import pandas as pd

from logica.impresora_precios import motor_de_impresion
from vistas.selector_tipo import SelectorTipoEtiqueta

class VistaPersonalizada(ctk.CTkFrame):
    def __init__(self, master, colores):
        super().__init__(master, corner_radius=30, fg_color=colores["blanco_tarjetas"], 
                         border_width=1, border_color=colores["lila_claro"])
        self.colores = colores

        frame_top = ctk.CTkFrame(self, fg_color="transparent")
        frame_top.pack(fill="x", padx=40, pady=(35, 15))
        
        ctk.CTkLabel(frame_top, text="Etiqueta Personalizada", 
                     font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), 
                     text_color=colores["morado_intenso"]).pack(side="left")
        self.btn_volver = ctk.CTkButton(
            frame_top, text="← Volver a Impresión", width=170, height=34, corner_radius=10,
            fg_color=colores["violeta_brillante"], hover_color=colores["morado_intenso"],
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=lambda: self.winfo_toplevel().mostrar_vista("Impresión"))
        self.btn_volver.pack(side="right")

        # Tipo de etiqueta: Normal | ¡Oferta! | Promo grande
        self.selector_tipo = SelectorTipoEtiqueta(self, colores, al_cambiar=self.cambio_tipo,
                                                  obtener_fila=self.fila_para_vista_previa)
        self.selector_tipo.pack(anchor="w", padx=40, pady=(0, 12))

        form_frame = ctk.CTkFrame(self, corner_radius=20, fg_color=colores["fondo_principal"])
        form_frame.pack(fill="both", expand=True, padx=40, pady=(0, 20))
        form_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.campos = {}
        
        def crear_campo(parent, texto, clave, row, col):
            f = ctk.CTkFrame(parent, fg_color="transparent")
            f.grid(row=row, column=col, padx=20, pady=12, sticky="ew")
            
            ctk.CTkLabel(f, text=texto, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), 
                         text_color=colores["texto_principal"]).pack(anchor="w", pady=(0, 5))
                         
            e = ctk.CTkEntry(f, font=ctk.CTkFont(family="Segoe UI", size=15), height=42, 
                             fg_color=colores["blanco_tarjetas"], border_color=colores["lila_claro"])
            e.pack(fill="x")
            self.campos[clave] = e

        crear_campo(form_frame, "Nombre del Producto:", "nombre", 0, 0)
        crear_campo(form_frame, "Código / ID:", "codigo", 0, 1)

        ctk.CTkLabel(form_frame, text="Precios (Solo es obligatorio el Precio 1)", 
                     font=ctk.CTkFont(family="Segoe UI", size=14, slant="italic"), 
                     text_color=colores["texto_secundario"]).grid(row=1, column=0, columnspan=2, pady=(10, 0), sticky="w", padx=25)

        crear_campo(form_frame, "Precio 1 (Base/Kilo):", "p1", 2, 0)
        crear_campo(form_frame, "Precio 2 (3 Pzs):", "p2", 2, 1)
        crear_campo(form_frame, "Precio 3 (Mayoreo):", "p3", 3, 0)
        crear_campo(form_frame, "Precio Caja:", "p5", 3, 1)

        self.var_es_kileado = ctk.IntVar(value=0)
        self.chk_kileado = ctk.CTkCheckBox(form_frame, text="Imprimir también 2da etiqueta de peso (Kilo / Medio / Cuartito)", 
                                           variable=self.var_es_kileado, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                                           text_color=colores["morado_intenso"], fg_color=colores["exito"])
        self.chk_kileado.grid(row=4, column=0, columnspan=2, padx=25, pady=(10, 15), sticky="w")

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=40, pady=(0, 35))

        ctk.CTkButton(btn_frame, text="🧹 LIMPIAR CAMPOS", height=55, corner_radius=12,
                      fg_color=colores["lavanda_medio"], hover_color=colores["violeta_brillante"],
                      font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                      command=self.limpiar_campos).pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.btn_imprimir = ctk.CTkButton(btn_frame, text="🖨️ IMPRIMIR ETIQUETA", height=55, corner_radius=12,
                      fg_color=colores["exito"], hover_color="#00A892",
                      font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                      command=self.imprimir_personalizada)
        self.btn_imprimir.pack(side="right", fill="x", expand=True, padx=(10, 0))

    def cambio_tipo(self, tipo):
        self.btn_imprimir.configure(text="🖨️ IMPRIMIR PROMOCIÓN" if self.selector_tipo.es_promo()
                                    else "🖨️ IMPRIMIR ETIQUETA")

    def armar_df(self):
        grupo_val = 'kileado' if self.var_es_kileado.get() == 1 else ''
        datos = {
            'codigo': [self.campos["codigo"].get()], 'nombre': [self.campos["nombre"].get()], 'grupo': [grupo_val], 'existencia': [0],
            'precio_unitario': [self.campos["p1"].get()], 'precio_3_piezas': [self.campos["p2"].get()],
            'precio_mayoreo': [self.campos["p3"].get()], 'precio_caja': [self.campos["p5"].get()]
        }
        return pd.DataFrame(datos)

    def fila_para_vista_previa(self):
        df = self.armar_df()
        if str(df.iloc[0]["nombre"]).strip() == "" and str(df.iloc[0]["precio_unitario"]).strip() == "":
            # Ejemplo para que se vea el formato aunque el formulario esté vacío
            df.loc[0, "nombre"] = "Nombre del producto"
            df.loc[0, "precio_unitario"] = "99.90"
        return df.iloc[0]

    def limpiar_campos(self):
        for entry in self.campos.values(): entry.delete(0, ctk.END)
        self.var_es_kileado.set(0)
        self.campos["nombre"].focus_set()

    def imprimir_personalizada(self):
        df_custom = self.armar_df()
        
        if str(df_custom.iloc[0]['nombre']).strip() == "" and str(df_custom.iloc[0]['precio_unitario']).strip() == "":
            messagebox.showwarning("Atención", "Por favor ingresa al menos un nombre y un precio.")
            return

        exito, msj = motor_de_impresion(df_custom, nombre_diseno=self.selector_tipo.get())
        if not exito: messagebox.showerror("Error", msj)