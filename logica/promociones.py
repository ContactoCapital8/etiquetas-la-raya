# -*- coding: utf-8 -*-
"""Etiquetas de PROMOCIÓN (opciones 08 y 37 del probador 04).

- "oferta"  -> opción 08 "¡OFERTA! con estrella": banda ¡OFERTA!, nombre y
               precio dentro de una estrella negra.
- "grande"  -> opción 37 "Grande de anaquel": todo grande, para verse lejos.

Dibujo idéntico al del probador (disenos.d_oferta_estrella / d_grande) y su
etiqueta de GRANEL para los kileados (08: invertido/Impact, 37: simple/Impact).
Si se da 'precio_promo' (> 0) ese precio sustituye al precio normal en la
etiqueta (y se ocultan los precios extra que sean iguales o mayores a la
promo); si no, se usa el precio normal del producto.
"""
from .dibujo import Lienzo, ANCHO, fuente, num, limpiar

W = ANCHO
M = 14


# ------------------------------------------------------------ diseños
def _oferta_estrella(lz, p):          # opción 08
    lz.rect(0, 0, W, 64, fill=0)
    lz.texto_ajustado(0, W, 10, "¡ OFERTA !", "impact", 50, fill=255, alto_max=44)
    y = 76
    y = lz.nombre(p, M, W - M, y, "impact", 44, 20, 3) + 6
    cy, r = y + 150, 150
    lz.estrella(W / 2, cy, r, r * 0.80, 22)
    lz.precio(p["precio_unitario"], W / 2 - r * 0.74, W / 2 + r * 0.74, cy - 55,
              "impact", 130, fill=255, alto_max=110)
    y = cy + r + 10
    y = lz.extras_linea(p, M, W - M, y, "impact", 34) + 8
    y = lz.id_fecha(p, M, W - M, y, "arial", 18, "lados")
    return y + M


def _grande(lz, p):                   # opción 37
    y = M
    y = lz.nombre(p, M, W - M, y, "impact", 80, 30, 4) + 14
    y = lz.precio(p["precio_unitario"], M, W - M, y, "impact", 280, ratio=0.38) + 14
    y = lz.extras_cajas(p, M, W - M, y, "impact", "impact", 28, 56, borde=4) + 10
    y = lz.id_fecha(p, M, W - M, y, "impact", 26, "lados")
    return y + M


def _granel(lz, p, estilo="simple", clave="impact"):
    """Copia de disenos.dibujar_granel (estilos 'invertido' y 'simple')."""
    pu = num(p.get("precio_unitario"))
    filas = [("1 Kg", pu), ("1/2 Kg", pu / 2), ("1/4 Kg", pu / 4)]
    y = M
    titulo = "VENTA POR PESO (GRANEL)"
    if estilo == "invertido":
        h = 58
        lz.rect(0, y, W, y + h, fill=0)
        lz.texto_ajustado(M, W - M, y + 12, titulo, clave, 40, fill=255, alto_max=36)
        y += h + 10
    else:
        y = lz.texto_ajustado(M, W - M, y, titulo, clave, 42, alto_max=40) + 8
        lz.linea(M, y, W - M, 3)
        y += 12
    y = lz.nombre(p, M, W - M, y, clave, 34, 20, 2) + 14
    for et, v in filas:
        f = fuente(clave, 50)
        lz.texto(M + 20, y + 4, et, f, 0, tipo="granel")
        lz.precio(v, M + 220, W - M - 20, y, clave, 64, "r", alto_max=56)
        y += 74
    return y + M - 10


# tipo -> (función, estilo granel, fuente granel)
PROMOS = {
    "oferta": (_oferta_estrella, "invertido", "impact"),
    "grande": (_grande, "simple", "impact"),
}


def normalizar(p):
    p = dict(p)
    p["nombre"] = limpiar(p.get("nombre"))
    p["codigo"] = limpiar(p.get("codigo"))
    for k in ("precio_unitario", "precio_3_piezas", "precio_mayoreo", "precio_caja"):
        p[k] = num(p.get(k))
    promo = num(p.get("precio_promo"))
    if promo > 0:
        p["precio_unitario"] = promo
        # Precios extra que ya no convienen frente a la promo no se muestran.
        for k in ("precio_3_piezas", "precio_mayoreo", "precio_caja"):
            if p[k] >= promo:
                p[k] = 0.0
    return p


def render(p, tipo="oferta", kileado=False):
    """Lista de imágenes 1 bit de 576 px: [principal] o [principal, granel]."""
    func, estilo_g, clave_g = PROMOS[tipo]
    p = normalizar(p)
    lz = Lienzo()
    salida = [lz.terminar(func(lz, p))]
    if kileado:
        lg = Lienzo(1200)
        salida.append(lg.terminar(_granel(lg, p, estilo_g, clave_g)))
    return salida
