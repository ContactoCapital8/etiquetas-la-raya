# -*- coding: utf-8 -*-
"""Etiqueta de precios: DISEÑO 35 "Tienda de conveniencia" (el ganador del
probador 04). Dibujo idéntico al del probador: nombre COMPLETO en banda negra
arriba, precio enorme abajo, ID/fecha a la derecha y cajas de precios extra.
Para los kileados se agrega la etiqueta de GRANEL estilo "invertido"
con fuente Arial Black, igual que en el probador.
"""
import os
import sys

from PIL import Image

from .dibujo import (Lienzo, ANCHO, fuente, asc, desc, alto_linea, ajustar,
                     limpiar, num)

W = ANCHO
M = 14                      # margen general (igual que el probador)

NUMERO = 35
NOMBRE = "Tienda de conveniencia"
TITULO = f"Diseño {NUMERO} - {NOMBRE}"
GRANEL_ESTILO = "invertido"
GRANEL_FUENTE = "arialblack"

# Logo "3B": logo blanco pequeño (~95 px de ancho) en la esquina derecha de la
# franja negra del nombre. El nombre usa solo el espacio que queda a la izquierda.
LOGO_ARCHIVO = "logo_ticket.png"
LOGO_ANCHO = 95
LOGO_MARGEN_DER = 14        # separación del logo al borde derecho
LOGO_SEPARACION = 16        # separación mínima entre el nombre y el logo
_logo_cache = {}


def _rutas_logo():
    aqui = os.path.dirname(os.path.abspath(__file__))          # carpeta logica
    rutas = []
    if getattr(sys, "_MEIPASS", None):                          # compilado
        rutas.append(os.path.join(sys._MEIPASS, LOGO_ARCHIVO))
    if getattr(sys, "frozen", False):
        rutas.append(os.path.join(os.path.dirname(sys.executable), LOGO_ARCHIVO))
    rutas += [os.path.join(os.path.dirname(aqui), LOGO_ARCHIVO), os.path.join(aqui, LOGO_ARCHIVO)]
    return rutas


def cargar_logo_ticket():
    """Logo blanco con transparencia (imagen 'L' = qué tan blanco es cada punto), o None si no está."""
    if "img" not in _logo_cache:
        img = None
        for ruta in _rutas_logo():
            if os.path.isfile(ruta):
                try:
                    im = Image.open(ruta)
                    im.load()
                    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                        img = im.convert("RGBA").getchannel("A")
                    else:
                        img = im.convert("L")
                    break
                except Exception:
                    img = None
        _logo_cache["img"] = img
    return _logo_cache["img"]


def _pegar_logo(lz, h_banda):
    """Pega el logo a la derecha de la franja negra (alto h_banda), centrado verticalmente.
    Regresa el ancho reservado a la derecha (0 si no hay logo)."""
    try:
        logo = cargar_logo_ticket()
        if logo is None:
            return 0
        alto = max(1, round(logo.height * LOGO_ANCHO / logo.width))
        if alto > h_banda - 6:                      # franja muy baja: se ajusta al alto
            alto = max(1, h_banda - 6)
            ancho = max(1, round(logo.width * alto / logo.height))
        else:
            ancho = LOGO_ANCHO
        mascara = logo.resize((ancho, alto), Image.LANCZOS)
        x = W - LOGO_MARGEN_DER - ancho
        y = max(0, (h_banda - alto) // 2)
        lz.img.paste(255, (int(x), int(y)), mascara)
        lz.items.append(("logo", "", (x, y, x + ancho, y + alto)))
        return LOGO_MARGEN_DER + ancho + LOGO_SEPARACION
    except Exception:
        return 0


def _reservado_logo():
    """Ancho que se aparta a la derecha para el logo (0 si no hay logo)."""
    try:
        return (LOGO_MARGEN_DER + LOGO_ANCHO + LOGO_SEPARACION) if cargar_logo_ticket() is not None else 0
    except Exception:
        return 0


def dibujar_principal(lz, p):
    """Etiqueta principal (copiada de disenos.d_conveniencia del probador)."""
    reservado = _reservado_logo()
    f, lin = ajustar(limpiar(p["nombre"]).upper(), "arial", W - 2 * M - reservado, 34, 18, 3)
    h = alto_linea(f) * (len(lin) - 1) + asc(f) + desc(f) + 22
    lz.rect(0, 0, W, h, fill=0)
    lz.nombre(p, M, W - M - reservado, 11, "arial", 34, 18, 3, "l", fill=255)
    if reservado:
        _pegar_logo(lz, h)
    y = h + 8
    y = lz.precio(p["precio_unitario"], M, W - M, y, "arialblack", 170, "l") + 4
    lz.texto(M, y + 4, "precio por pieza", fuente("arial_r", 20), tipo="txt")
    y = lz.id_fecha(p, W // 2, W - M, y + 4, "arial", 20, "apilado_der") + 10
    y = lz.extras_cajas(p, M, W - M, y, "arial", "arialblack", 18, 32)
    return y + M


def dibujar_granel(lz, p, clave=GRANEL_FUENTE):
    """Etiqueta de granel estilo 'invertido' (copiada de disenos.dibujar_granel)."""
    pu = num(p.get("precio_unitario"))
    filas = [("1 Kg", pu), ("1/2 Kg", pu / 2), ("1/4 Kg", pu / 4)]
    y = M
    titulo = "VENTA POR PESO (GRANEL)"
    h = 58
    lz.rect(0, y, W, y + h, fill=0)
    lz.texto_ajustado(M, W - M, y + 12, titulo, clave, 40, fill=255, alto_max=36)
    y += h + 10
    y = lz.nombre(p, M, W - M, y, clave, 34, 20, 2) + 14
    for et, v in filas:
        f = fuente(clave, 50)
        lz.texto(M + 20, y + 4, et, f, 0, tipo="granel")
        lz.precio(v, M + 220, W - M - 20, y, clave, 64, "r", alto_max=56)
        y += 74
    return y + M - 10


def normalizar(p):
    """Limpia el nombre (\\xa0 y espacios dobles, SIN recortar) y los precios."""
    p = dict(p)
    p["nombre"] = limpiar(p.get("nombre"))
    p["codigo"] = limpiar(p.get("codigo"))
    for k in ("precio_unitario", "precio_3_piezas", "precio_mayoreo", "precio_caja"):
        p[k] = num(p.get(k))
    return p


def render(p, kileado=False):
    """Lista de imágenes 1 bit de 576 px: [principal] o [principal, granel]."""
    p = normalizar(p)
    lz = Lienzo()
    salida = [lz.terminar(dibujar_principal(lz, p))]
    if kileado:
        lg = Lienzo(1200)
        salida.append(lg.terminar(dibujar_granel(lg, p)))
    return salida
