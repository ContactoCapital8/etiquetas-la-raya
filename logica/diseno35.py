# -*- coding: utf-8 -*-
"""Etiqueta de precios: DISEÑO 35 "Tienda de conveniencia" (el ganador del
probador 04). Dibujo idéntico al del probador: nombre COMPLETO en banda negra
arriba, precio enorme abajo, ID/fecha a la derecha y cajas de precios extra.
Para los kileados se agrega la etiqueta de GRANEL estilo "invertido"
con fuente Arial Black, igual que en el probador.
"""
from .dibujo import (Lienzo, ANCHO, fuente, asc, desc, alto_linea, ajustar,
                     limpiar, num)

W = ANCHO
M = 14                      # margen general (igual que el probador)

NUMERO = 35
NOMBRE = "Tienda de conveniencia"
TITULO = f"Diseño {NUMERO} - {NOMBRE}"
GRANEL_ESTILO = "invertido"
GRANEL_FUENTE = "arialblack"


def dibujar_principal(lz, p):
    """Etiqueta principal (copiada de disenos.d_conveniencia del probador)."""
    f, lin = ajustar(limpiar(p["nombre"]).upper(), "arial", W - 2 * M, 34, 18, 3)
    h = alto_linea(f) * (len(lin) - 1) + asc(f) + desc(f) + 22
    lz.rect(0, 0, W, h, fill=0)
    lz.nombre(p, M, W - M, 11, "arial", 34, 18, 3, "l", fill=255)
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
