import customtkinter as ctk
from tkinter import messagebox
import win32print
import json
import os
import sys

def obtener_ruta_raiz():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class VistaAjustes(ctk.CTkFrame):
    def __init__(self, master, colores):
        super().__init__(master, corner_radius=30, fg_color=colores["blanco_tarjetas"], 
                         border_width=1, border_color=colores["lila_claro"])
        self.colores = colores
        self.ruta_config = os.path.join(obtener_ruta_raiz(), "config.json")

        frame_top = ctk.CTkFrame(self, fg_color="transparent")
        frame_top.pack(fill="x", padx=40, pady=(40, 20))
        
        ctk.CTkLabel(frame_top, text="Ajustes del Sistema", 
                     font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), 
                     text_color=colores["morado_intenso"]).pack(side="left")

        panel_impresora = ctk.CTkFrame(self, corner_radius=20, fg_color=colores["fondo_principal"])
        panel_impresora.pack(fill="both", expand=True, padx=40, pady=20)

        ctk.CTkLabel(panel_impresora, text="🖨️ Impresora Térmica Seleccionada:", 
                     font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"), 
                     text_color=colores["texto_principal"]).pack(anchor="w", padx=30, pady=(30, 10))

        self.combo_impresoras = ctk.CTkComboBox(panel_impresora, values=self.obtener_impresoras(), 
                                                font=ctk.CTkFont(family="Segoe UI", size=15), height=45,
                                                fg_color=colores["blanco_tarjetas"], border_color=colores["lila_claro"])
        self.combo_impresoras.pack(fill="x", padx=30, pady=(0, 20))

        config_actual = self.cargar_config_guardada()
        imp_guardada = config_actual.get("impresora_activa", "")
        if imp_guardada and imp_guardada in self.combo_impresoras.cget("values"): self.combo_impresoras.set(imp_guardada)
        elif self.combo_impresoras.cget("values"): self.combo_impresoras.set(self.combo_impresoras.cget("values")[0])


        self.btn_guardar = ctk.CTkButton(panel_impresora, text="💾 GUARDAR CONFIGURACIÓN", height=50, corner_radius=12,
                                          fg_color=colores["exito"], hover_color="#00A892",
                                          font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), command=self.guardar_ajustes)
        self.btn_guardar.pack(anchor="w", padx=30, pady=(10, 25))

        ctk.CTkLabel(panel_impresora, text="Nota: Si tu impresora no aparece, asegúrate de que esté encendida \ny conectada antes de abrir el programa.", 
                     font=ctk.CTkFont(family="Segoe UI", size=13, slant="italic"), text_color=colores["texto_secundario"], justify="left").pack(anchor="w", padx=30)

    def obtener_impresoras(self):
        try:
            impresoras = [imp[2] for imp in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
            return impresoras if impresoras else ["No se encontraron impresoras"]
        except: return ["Error al buscar impresoras"]

    def cargar_config_guardada(self):
        try:
            if os.path.exists(self.ruta_config):
                with open(self.ruta_config, "r") as f: return json.load(f)
        except: pass
        return {}

    def guardar_ajustes(self):
        imp_seleccionada = self.combo_impresoras.get()
        if imp_seleccionada in ["No se encontraron impresoras", "Error al buscar impresoras"]: return
        try:
            config = self.cargar_config_guardada()
            config["impresora_activa"] = imp_seleccionada
            with open(self.ruta_config, "w") as f: json.dump(config, f, indent=4)
            messagebox.showinfo("Éxito", f"Configuración guardada:\n• Impresora: {imp_seleccionada}")
        except Exception as e: messagebox.showerror("Error", str(e))