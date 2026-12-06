# -*- coding: utf-8 -*-
"""Selector "Tipo de etiqueta": Normal | ¡Oferta! | Promo grande.

Tres botones tipo "pastilla" con la paleta verde del programa: el elegido se
pinta verde fuerte con letra blanca; los demás quedan blancos con borde verde.
Incluye un botón "Ver cómo sale" que abre una vista previa de la etiqueta.
"""
import customtkinter as ctk
from tkinter import messagebox

from logica.impresora_precios import TIPOS_ETIQUETA, TIPO_NORMAL, generar_imagenes


class SelectorTipoEtiqueta(ctk.CTkFrame):
    def __init__(self, master, colores, al_cambiar=None, obtener_fila=None):
        super().__init__(master, fg_color="transparent")
        self.colores = colores
        self.al_cambiar = al_cambiar
        self.obtener_fila = obtener_fila
        self.tipo = TIPO_NORMAL
        self.botones = {}

        ctk.CTkLabel(self, text="Tipo de etiqueta:",
                     font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                     text_color=colores["texto_principal"]).pack(side="left", padx=(0, 10))

        for clave, texto in TIPOS_ETIQUETA:
            b = ctk.CTkButton(self, text=texto, height=38, corner_radius=19, border_width=2,
                              font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
                              command=lambda c=clave: self.set(c))
            b.pack(side="left", padx=4)
            self.botones[clave] = b

        if obtener_fila is not None:
            ctk.CTkButton(self, text="👁 Ver cómo sale", height=38, width=130, corner_radius=19,
                          fg_color="transparent", hover_color=colores["rosa_pastel"],
                          text_color=colores["violeta_brillante"],
                          font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold", underline=True),
                          command=self.vista_previa).pack(side="left", padx=(10, 0))
        self._pintar()

    # ------------------------------------------------------------ estado
    def get(self):
        return self.tipo

    def es_promo(self):
        return self.tipo != TIPO_NORMAL

    def set(self, tipo):
        self.tipo = tipo
        self._pintar()
        if self.al_cambiar:
            self.al_cambiar(tipo)

    def _pintar(self):
        c = self.colores
        for clave, b in self.botones.items():
            if clave == self.tipo:
                b.configure(fg_color=c["violeta_brillante"], border_color=c["violeta_brillante"],
                            hover_color=c["morado_intenso"], text_color="#FFFFFF")
            else:
                b.configure(fg_color=c["blanco_tarjetas"], border_color=c["lavanda_medio"],
                            hover_color=c["rosa_pastel"], text_color=c["morado_intenso"])

    # ------------------------------------------------------- vista previa
    def vista_previa(self):
        try:
            fila = self.obtener_fila() if self.obtener_fila else None
            if fila is None:
                return
            imagenes = generar_imagenes(fila, self.tipo)
        except Exception as e:
            messagebox.showerror("Vista previa", f"No se pudo dibujar la etiqueta.\n{e}")
            return
        mostrar_imagenes(self.winfo_toplevel(), self.colores, imagenes)


def mostrar_imagenes(padre, colores, imagenes, ancho=300):
    top = ctk.CTkToplevel(padre)
    top.title("Así se verá la etiqueta")
    top.configure(fg_color=colores["fondo_principal"])
    top.transient(padre)
    top.resizable(False, False)
    cont = ctk.CTkFrame(top, fg_color="transparent")
    cont.pack(padx=20, pady=(20, 10))
    top._imgs = []
    for im in imagenes:
        im = im.convert("RGB")
        alto = int(im.height * ancho / im.width)
        if alto > 560:                       # que quepa en pantalla
            alto, a = 560, int(im.width * 560 / im.height)
        else:
            a = ancho
        ci = ctk.CTkImage(light_image=im, size=(a, alto))
        top._imgs.append(ci)
        marco = ctk.CTkFrame(cont, fg_color="#FFFFFF", corner_radius=8,
                             border_width=1, border_color=colores["lila_claro"])
        marco.pack(side="left", padx=8, anchor="n")
        ctk.CTkLabel(marco, image=ci, text="").pack(padx=8, pady=8)
    ctk.CTkButton(top, text="Cerrar", width=120, fg_color=colores["violeta_brillante"],
                  hover_color=colores["morado_intenso"], command=top.destroy).pack(pady=(0, 16))
    top.after(150, top.lift)
    return top
