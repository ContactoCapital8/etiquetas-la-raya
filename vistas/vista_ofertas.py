# -*- coding: utf-8 -*-
"""Vista 'Ofertas': la página de ofertas de LA RAYA dentro del programa.

La página se muestra con un navegador integrado (WebView2) que corre en un
proceso aparte con el Python que tiene pywebview (ver ofertas.py). Si ese
Python no existe, se muestra un aviso y un botón para abrirla en el
navegador normal.
"""
import customtkinter as ctk

from ofertas import PestanaOfertas


class VistaOfertas(ctk.CTkFrame):
    def __init__(self, master, colores, root):
        super().__init__(master, corner_radius=30, fg_color=colores["blanco_tarjetas"],
                         border_width=1, border_color=colores["lila_claro"])
        self.colores = colores

        ctk.CTkLabel(self, text="Página de Ofertas",
                     font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"),
                     text_color=colores["morado_intenso"]).pack(anchor="w", padx=40, pady=(30, 8))

        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=34, pady=(0, 26))
        self.pagina = PestanaOfertas(cuerpo, root, colores)

    def mostrar(self):
        # Se espera a que el marco tenga tamaño antes de meter la página.
        self.after(60, self.pagina.mostrar)

    def ocultar(self):
        self.pagina.ocultar()

    def cerrar(self):
        self.pagina.cerrar()
