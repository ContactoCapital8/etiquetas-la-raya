# -*- coding: utf-8 -*-
"""Motor de impresión de etiquetas de precios.

La etiqueta normal es la "Tienda de conveniencia" (opción 35 del probador 04)
y hay dos formatos de PROMOCIÓN (opciones 08 y 37, ver logica/promociones.py).
Se dibujan con Pillow a 576 px y se mandan a la impresora como IMAGEN por GDI
(win32ui + PIL.ImageWin.Dib), una etiqueta por documento.

La firma y lo que regresa motor_de_impresion son los mismos de antes:
    motor_de_impresion(df, impresora_seleccionada=None, nombre_diseno=None,
                       nombre_plantilla=None) -> (bool, mensaje)
'nombre_diseno' ahora indica el TIPO de etiqueta: "normal" (o None),
"oferta" (opción 08) o "grande" (opción 37). Si el DataFrame trae la columna
'precio_promo' con un valor > 0, ese precio se imprime en las promociones.
"""
import os
import sys
import json

import pandas as pd

from . import diseno35
from . import promociones

NOMBRE_LOGO = "LOGO.bmp"

# Tipos de etiqueta (clave interna, texto del botón). Sin números de diseño:
# a los usuarios solo les importa si es normal o promoción.
TIPO_NORMAL = "normal"
TIPOS_ETIQUETA = [
    (TIPO_NORMAL, "🏷️  Normal"),
    ("oferta", "⭐  ¡Oferta!"),
    ("grande", "📣  Promo grande"),
]

# Compatibilidad con imports viejos (ya no se muestra en pantalla).
DISEÑOS = [diseno35.TITULO]

# Misma regla de kileados que el programa original.
CATS_GRAMAJE = ["bolsas para basura", "bolsas de papel", "camiseta", "rollos",
                "celofan", "planas", "kileado"]


def obtener_ruta_raiz():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cargar_config_json():
    ruta_config = os.path.join(obtener_ruta_raiz(), "config.json")
    try:
        with open(ruta_config, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def cargar_impresora_config():
    return cargar_config_json().get("impresora_activa", "")


# ---------------------------------------------------------------- datos
def _texto(v):
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    return str(v)


def _numero(v):
    try:
        if v is None or pd.isna(v) or str(v).strip() == "":
            return 0.0
        return float(str(v).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return 0.0


def _codigo(v):
    raw = _texto(v)
    if raw.endswith(".0"):
        raw = raw[:-2]
    raw = raw.strip()
    return "" if raw.lower() == "nan" else raw


def es_kileado(fila):
    """Regla del programa original: grupo de gramaje o 'bolsa negra/plana'
    en el nombre, y precio unitario mayor a 0."""
    categoria = _texto(fila.get('grupo', '')).lower().strip()
    nombre_lower = " ".join(_texto(fila.get('nombre', '')).replace("\xa0", " ").split()).lower()
    if not ((categoria in CATS_GRAMAJE) or ("bolsa negra" in nombre_lower) or ("bolsa plana" in nombre_lower)):
        return False
    return _numero(fila.get('precio_unitario')) > 0


def fila_a_producto(fila):
    """Fila del DataFrame -> diccionario para el dibujo (nombre COMPLETO)."""
    return {
        "codigo": _codigo(fila.get("codigo", "")),
        "nombre": _texto(fila.get("nombre", "")),     # sin [:22]: va completo
        "grupo": _texto(fila.get("grupo", "")),
        "precio_unitario": _numero(fila.get("precio_unitario")),
        "precio_3_piezas": _numero(fila.get("precio_3_piezas")),
        "precio_mayoreo": _numero(fila.get("precio_mayoreo")),
        "precio_caja": _numero(fila.get("precio_caja")),
        "precio_promo": _numero(fila.get("precio_promo")),
    }


def tipo_valido(tipo):
    return tipo if tipo in promociones.PROMOS else TIPO_NORMAL


def generar_imagenes(fila, tipo=TIPO_NORMAL):
    """Imágenes (PIL, 1 bit, 576 px) de UNA fila: [etiqueta] o
    [etiqueta, granel]. Es lo mismo que se manda a imprimir."""
    p = fila_a_producto(fila)
    kileado = es_kileado(fila)
    tipo = tipo_valido(tipo)
    if tipo == TIPO_NORMAL:
        return diseno35.render(p, kileado=kileado)
    return promociones.render(p, tipo, kileado=kileado)


# ------------------------------------------------------------- impresión
def _preparar(im, ancho_dev):
    from PIL import Image
    im = im.convert("L")
    # Si el driver reporta otro ancho (p. ej. 512 en modo 72 mm) se escala
    # para que la etiqueta quepa completa.
    if ancho_dev and im.width > ancho_dev:
        esc = ancho_dev / im.width
        im = im.resize((ancho_dev, max(1, int(im.height * esc))), Image.LANCZOS)
        im = im.point(lambda v: 255 if v >= 128 else 0)
    return im.convert("RGB")


def imprimir_imagen(im, nombre_impresora, nombre_doc):
    """Un documento por etiqueta (el driver de la TM-T20 corta al final)."""
    import win32ui
    from PIL import ImageWin
    hdc = win32ui.CreateDC()
    hdc.CreatePrinterDC(nombre_impresora)
    try:
        ancho_dev = hdc.GetDeviceCaps(8)          # HORZRES
        im = _preparar(im, ancho_dev)
        hdc.StartDoc(nombre_doc)
        hdc.StartPage()
        ImageWin.Dib(im).draw(hdc.GetHandleOutput(), (0, 0, im.width, im.height))
        hdc.EndPage()
        hdc.EndDoc()
    finally:
        hdc.DeleteDC()


def motor_de_impresion(productos_a_imprimir, impresora_seleccionada=None, nombre_diseno=None, nombre_plantilla=None):
    # nombre_diseno = tipo de etiqueta ("normal", "oferta", "grande").
    # nombre_plantilla se acepta por compatibilidad y no se usa.
    if productos_a_imprimir.empty:
        return False, "No hay productos para imprimir."

    tipo = tipo_valido(nombre_diseno)
    try:
        import win32print
        if not impresora_seleccionada:
            impresora_seleccionada = cargar_impresora_config()
        nombre_impresora = impresora_seleccionada if impresora_seleccionada else win32print.GetDefaultPrinter()

        for _, fila in productos_a_imprimir.iterrows():
            codigo_valor = _codigo(fila.get("codigo", ""))
            imagenes = generar_imagenes(fila, tipo)
            pref = "Etq" if tipo == TIPO_NORMAL else "Promo"
            for i, im in enumerate(imagenes):
                doc = f"{pref}_{codigo_valor}" if i == 0 else f"{pref}_Peso_{codigo_valor}"
                imprimir_imagen(im, nombre_impresora, doc)

        return True, "Impresión de precios completada con éxito."

    except Exception as e:
        return False, f"Error en el motor de impresión: {str(e)}"
