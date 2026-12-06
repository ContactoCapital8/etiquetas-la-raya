# -*- coding: utf-8 -*-
"""Utilidades de dibujo de la etiqueta de precios LA RAYA (traídas del probador 04).

Todo se dibuja con Pillow en una imagen de 576 px de ancho (rollo de 80 mm,
203 dpi). Lo que se ve en la vista previa es exactamente lo que se imprime.
"""
import os
import re
import sys
import datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

ANCHO = 576            # ancho imprimible de la EPSON TM-T20 (puntos)
DPI = 203
BASE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
# Cada clave tiene una lista de archivos candidatos. Primero los de Windows
# (C:\Windows\Fonts); después respaldos libres que solo existen en Linux.
# Un candidato puede ser (archivo, "Variante") para fuentes variables.
FUENTES = {
    "impact":       ["impact.ttf", "Anton-Regular.ttf", "BebasNeue-Regular.ttf"],
    "arialblack":   ["ariblk.ttf", "ArchivoBlack-Regular.ttf"],
    "arialnarrow":  ["ARIALNB.TTF", "arialnb.ttf", "BarlowCondensed-Bold.ttf"],
    "arialnarrow_r": ["ARIALN.TTF", "arialn.ttf", "BarlowCondensed-Medium.ttf"],
    "arial":        ["arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
    "arial_r":      ["arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"],
    "bahnschrift":  [("bahnschrift.ttf", "Bold"), "BarlowSemiCondensed-Bold.ttf"],
    "bahn_cond":    [("bahnschrift.ttf", "Bold Condensed"), "BarlowCondensed-SemiBold.ttf"],
    "segoe":        ["segoeuib.ttf", "FiraSans-Bold.ttf"],
    "segoe_black":  ["seguibl.ttf", "FiraSans-Black.ttf"],
    "tahoma":       ["tahomabd.ttf", "DejaVuSans-Bold.ttf"],
    "verdana":      ["verdanab.ttf", "DejaVuSans-Bold.ttf"],
    "franklin":     ["framd.ttf", "FiraSans-SemiBold.ttf"],
    "calibri":      ["calibrib.ttf", "Carlito-Bold.ttf"],
    "consolas":     ["consolab.ttf", "DejaVuSansMono-Bold.ttf"],
    "georgia":      ["georgiab.ttf", "DejaVuSerif-Bold.ttf"],
    "times":        ["timesbd.ttf", "LiberationSerif-Bold.ttf"],
    "trebuchet":    ["trebucbd.ttf", "FiraSans-ExtraBold.ttf"],
    "courier":      ["courbd.ttf", "CourierPrime-Bold.ttf", "LiberationMono-Bold.ttf"],
    "comic":        ["comicbd.ttf", "ComicNeue-Bold.ttf"],
    "cambria":      ["cambriab.ttf", "Caladea-Bold.ttf"],
}
RESPALDO = ["arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]

_indice = None
FUENTES_USADAS = {}    # clave -> archivo realmente usado (para avisar)


def _carpetas_fuentes():
    c = [os.path.join(BASE, "fuentes")]
    win = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
    c.append(os.path.join(win, "Fonts"))
    la = os.environ.get("LOCALAPPDATA")
    if la:
        c.append(os.path.join(la, "Microsoft", "Windows", "Fonts"))
    c += ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"),
          os.path.expanduser("~/.local/share/fonts")]
    return c


def _indice_fuentes():
    global _indice
    if _indice is None:
        _indice = {}
        for carpeta in _carpetas_fuentes():
            if not os.path.isdir(carpeta):
                continue
            for raiz, _, archivos in os.walk(carpeta):
                for a in archivos:
                    if a.lower().endswith((".ttf", ".otf", ".ttc")):
                        _indice.setdefault(a.lower(), os.path.join(raiz, a))
    return _indice


def _abrir(cand, tam):
    var = None
    if isinstance(cand, tuple):
        cand, var = cand
    ruta = _indice_fuentes().get(cand.lower())
    if not ruta:
        return None
    try:
        f = ImageFont.truetype(ruta, tam)
    except OSError:
        return None
    if var:
        try:
            nombres = f.get_variation_names()
            for n in nombres:
                nn = n.decode("latin-1") if isinstance(n, bytes) else n
                if nn.lower() == var.lower():
                    f.set_variation_by_name(n)
                    break
        except Exception:
            pass
    return f, os.path.basename(ruta) + (f" ({var})" if var else "")


@lru_cache(maxsize=4096)
def fuente(clave, tam):
    """Regresa un ImageFont para la clave y tamaño (px). Nunca truena."""
    tam = max(6, int(tam))
    for cand in FUENTES.get(clave, []) + RESPALDO:
        r = _abrir(cand, tam)
        if r:
            FUENTES_USADAS.setdefault(clave, r[1])
            return r[0]
    FUENTES_USADAS.setdefault(clave, "fuente interna de Pillow")
    try:
        return ImageFont.load_default(tam)
    except TypeError:
        return ImageFont.load_default()


def reporte_fuentes():
    """Lista legible de qué archivo se usó para cada clave (sirve para ver
    si en esta PC falta alguna fuente de Windows)."""
    for k in FUENTES:
        fuente(k, 20)
    lin = []
    for k in FUENTES:
        usado = FUENTES_USADAS.get(k, "?")
        primero = FUENTES[k][0]
        primero = primero[0] if isinstance(primero, tuple) else primero
        marca = "" if usado.lower().startswith(primero.lower()) else "  (respaldo)"
        lin.append(f"{k:14s} -> {usado}{marca}")
    return lin


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
KILEADOS_GRUPOS = ["bolsas para basura", "bolsas de papel", "camiseta", "rollos",
                   "celofan", "planas", "kileado"]


def limpiar(s):
    """Quita los espacios duros (\\xa0) que vienen del SRV y espacios dobles."""
    return re.sub(r"\s+", " ", str(s or "").replace("\xa0", " ")).strip()


def num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def es_kileado(p):
    g = limpiar(p.get("grupo")).lower()
    n = limpiar(p.get("nombre")).lower()
    if g and any(k in g or g in k for k in KILEADOS_GRUPOS):
        return True
    return "bolsa negra" in n or "bolsa plana" in n


def extras(p):
    """[(corto, largo, valor)] solo de los precios extra > 0."""
    r = []
    for corto, largo, campo in (("3pz", "3 PIEZAS", "precio_3_piezas"),
                                ("May", "MAYOREO", "precio_mayoreo"),
                                ("Caj", "CAJA", "precio_caja")):
        v = num(p.get(campo))
        if v > 0:
            r.append((corto, largo, v))
    return r


def dinero(v, signo="$", espacio=False):
    return f"{signo}{' ' if espacio else ''}{num(v):,.2f}"


def partes_precio(v):
    ent, cen = f"{num(v):,.2f}".split(".")
    return ent, cen


def fecha_hoy():
    return datetime.date.today().strftime("%d/%m/%Y")


# ---------------------------------------------------------------------------
# Medidas de texto
# ---------------------------------------------------------------------------
@lru_cache(maxsize=4096)
def _metricas(f):
    asc = -f.getbbox("HÁÑÉ0", anchor="ls")[1]
    desc = f.getbbox("gjpqy,()", anchor="ls")[3]
    return asc, max(desc, 0)


def asc(f):
    return _metricas(f)[0]


def desc(f):
    return _metricas(f)[1]


def ancho(s, f):
    if not s:
        return 0
    l, _, r, _ = f.getbbox(s, anchor="ls")
    return r - l


def alto_linea(f, inter=0.18):
    a, d = _metricas(f)
    return a + d + int(round((a + d) * inter))


def partir(texto, f, ancho_max):
    """Corte de palabras 'greedy'. Si una palabra sola no cabe, la parte."""
    palabras = texto.split(" ")
    lineas, actual = [], ""
    for p in palabras:
        prueba = p if not actual else actual + " " + p
        if ancho(prueba, f) <= ancho_max:
            actual = prueba
            continue
        if actual:
            lineas.append(actual)
        actual = ""
        if ancho(p, f) <= ancho_max:
            actual = p
        else:                       # palabra larguísima: por letras
            trozo = ""
            for ch in p:
                if ancho(trozo + ch, f) <= ancho_max:
                    trozo += ch
                else:
                    lineas.append(trozo)
                    trozo = ch
            actual = trozo
    if actual:
        lineas.append(actual)
    return lineas or [""]


def ajustar(texto, clave, ancho_max, tam_max, tam_min=18, max_lineas=3,
            alto_max=None, inter=0.18, balancear=True):
    """Busca el tamaño más grande con el que el texto COMPLETO cabe en
    max_lineas (y en alto_max si se da). Si ni con tam_min cabe, usa tam_min
    con las líneas que hagan falta: nunca se corta el texto."""
    texto = limpiar(texto)
    palabras = len(texto.split(" "))

    def entero(lin):          # True si ninguna palabra quedó partida
        return sum(len(l.split(" ")) for l in lin) == palabras

    for tam in range(int(tam_max), int(tam_min) - 1, -2):
        f = fuente(clave, tam)
        lin = partir(texto, f, ancho_max)
        h = alto_linea(f, inter) * (len(lin) - 1) + asc(f) + desc(f)
        if len(lin) <= max_lineas and entero(lin) and (alto_max is None or h <= alto_max):
            break
    else:
        f = fuente(clave, tam_min)
        lin = partir(texto, f, ancho_max)
    if balancear and len(lin) > 1:
        n, w = len(lin), ancho_max
        mejor = lin
        while w > ancho_max * 0.5:
            w -= 6
            prueba = partir(texto, f, w)
            if len(prueba) != n or (entero(lin) and not entero(prueba)):
                break
            mejor = prueba
        lin = mejor
    return f, lin


# ---------------------------------------------------------------------------
# Lienzo
# ---------------------------------------------------------------------------
class Lienzo:
    def __init__(self, alto_max=3000, ancho=ANCHO):
        self.W = ancho
        self.img = Image.new("L", (ancho, alto_max), 255)
        self.d = ImageDraw.Draw(self.img)
        self.items = []        # (tipo, texto, bbox) para verificar encimados

    # --- texto básico -----------------------------------------------------
    def texto(self, x, top, s, f, fill=0, alinear="l", x1=None, tipo="txt",
              stroke=0, stroke_fill=None):
        """Dibuja s con la parte alta de las mayúsculas en 'top'.
        alinear: 'l' (x = izquierda), 'c' (centrado entre x y x1),
        'r' (borde derecho en x1, o en x si no hay x1)."""
        if not s:
            return (x, top, x, top)
        l, _, r, _ = f.getbbox(s, anchor="ls", stroke_width=stroke)
        w = r - l
        if alinear == "c":
            x1 = self.W if x1 is None else x1
            xi = x + (x1 - x - w) / 2
        elif alinear == "r":
            xi = (x1 if x1 is not None else x) - w
        else:
            xi = x
        base = top + asc(f)
        self.d.text((xi - l, base), s, font=f, fill=fill, anchor="ls",
                    stroke_width=stroke,
                    stroke_fill=stroke_fill if stroke_fill is not None else fill)
        bb = self.d.textbbox((xi - l, base), s, font=f, anchor="ls", stroke_width=stroke)
        self.items.append((tipo, s, bb))
        return bb

    def texto_ajustado(self, x0, x1, top, s, clave, tam_max, tam_min=10,
                       alinear="c", fill=0, tipo="txt", alto_max=None):
        """Una sola línea que se reduce hasta caber en x1-x0. Regresa y final."""
        tam = tam_max
        while tam > tam_min:
            f = fuente(clave, tam)
            if ancho(s, f) <= (x1 - x0) and (alto_max is None or asc(f) + desc(f) <= alto_max):
                break
            tam -= 1
        f = fuente(clave, tam)
        self.texto(x0, top, s, f, fill, alinear, x1, tipo)
        return top + asc(f) + desc(f)

    def parrafo(self, texto, x0, x1, top, clave, tam_max, tam_min=18,
                max_lineas=3, alinear="c", fill=0, alto_max=None, inter=0.18,
                tipo="nombre", balancear=True):
        """Texto multilínea que siempre sale completo. Regresa y final."""
        f, lin = ajustar(texto, clave, x1 - x0, tam_max, tam_min, max_lineas,
                         alto_max, inter, balancear)
        y = top
        for i, l in enumerate(lin):
            self.texto(x0, y, l, f, fill, alinear, x1, tipo)
            y += alto_linea(f, inter) if i < len(lin) - 1 else asc(f) + desc(f)
        return y

    def nombre(self, p, x0, x1, top, clave, tam_max, tam_min=20, max_lineas=3,
               alinear="c", fill=0, alto_max=None, inter=0.18, mayus=True):
        n = limpiar(p.get("nombre"))
        if mayus:
            n = n.upper()
        return self.parrafo(n, x0, x1, top, clave, tam_max, tam_min, max_lineas,
                            alinear, fill, alto_max, inter, "nombre")

    # --- precio -------------------------------------------------------------
    def _partes(self, v, clave, tam, estilo, ratio, signo, clave_cent):
        ent, cen = partes_precio(v)
        fb = fuente(clave, tam)
        fs = fuente(clave_cent or clave, max(8, int(tam * ratio)))
        gap = max(2, int(tam * 0.04))
        if estilo == "linea":
            s = f"{signo}{ent}.{cen}" if signo else f"{ent}.{cen}"
            return [(s, fb, "big")], ancho(s, fb), fb, fs
        partes = []
        if signo:
            partes.append((signo, fs if estilo != "signo_grande" else fb, "sig"))
        partes.append((ent, fb, "big"))
        partes.append(("." + cen if estilo == "base" else cen, fs, "cen"))
        w = sum(ancho(s, f) for s, f, _ in partes) + gap * (len(partes) - 1)
        return partes, w, fb, fs

    def precio(self, v, x0, x1, top, clave="impact", tam_max=160, alinear="c",
               estilo="super", ratio=0.45, fill=0, alto_max=None, signo="$",
               clave_cent=None, tam_min=16, subrayar=False):
        """Precio con centavos chicos. estilo: 'super' (centavos arriba),
        'base' (.56 abajo), 'linea' (todo igual), 'signo_grande'.
        Se reduce solo hasta caber en x1-x0 y en alto_max. Regresa y final."""
        tam = int(tam_max)
        while True:
            partes, w, fb, fs = self._partes(v, clave, tam, estilo, ratio, signo, clave_cent)
            if tam <= tam_min or (w <= (x1 - x0) and (alto_max is None or asc(fb) <= alto_max)):
                break
            tam -= 2
        gap = max(2, int(tam * 0.04))
        if alinear == "c":
            x = x0 + (x1 - x0 - w) / 2
        elif alinear == "r":
            x = x1 - w
        else:
            x = x0
        y_fin = top + asc(fb)
        for s, f, t in partes:
            if t == "cen" and estilo == "base":
                t_top = top + asc(fb) - asc(f)
            else:
                t_top = top
            bb = self.texto(x, t_top, s, f, fill, "l", tipo="precio")
            if t == "cen" and subrayar:
                yy = t_top + asc(f) + max(3, int(asc(f) * 0.12))
                self.d.rectangle((bb[0], yy, bb[2], yy + max(2, int(asc(f) * 0.1))), fill=fill)
            y_fin = max(y_fin, bb[3])
            x += ancho(s, f) + gap
        return y_fin

    def medir_precio(self, v, clave, tam, estilo="super", ratio=0.45, signo="$"):
        partes, w, fb, fs = self._partes(v, clave, tam, estilo, ratio, signo, None)
        return w, asc(fb)

    # --- figuras --------------------------------------------------------------
    def rect(self, x0, y0, x1, y1, fill=None, borde=0, radio=0, color=0):
        if radio:
            self.d.rounded_rectangle((x0, y0, x1, y1), radius=radio, fill=fill,
                                     outline=color if borde else None, width=borde or 1)
        else:
            self.d.rectangle((x0, y0, x1, y1), fill=fill,
                             outline=color if borde else None, width=borde or 1)

    def linea(self, x0, y, x1, grosor=2, fill=0):
        self.d.rectangle((x0, y, x1, y + grosor - 1), fill=fill)

    def vlinea(self, x, y0, y1, grosor=2, fill=0):
        self.d.rectangle((x, y0, x + grosor - 1, y1), fill=fill)

    def punteada(self, x0, y, x1, grosor=2, paso=10, trazo=5, fill=0):
        x = x0
        while x < x1:
            self.d.rectangle((x, y, min(x + trazo, x1), y + grosor - 1), fill=fill)
            x += paso

    def vpunteada(self, x, y0, y1, grosor=2, paso=10, trazo=5, fill=0):
        y = y0
        while y < y1:
            self.d.rectangle((x, y, x + grosor - 1, min(y + trazo, y1)), fill=fill)
            y += paso

    def marco_punteado(self, x0, y0, x1, y1, grosor=3, paso=14, trazo=8):
        self.punteada(x0, y0, x1, grosor, paso, trazo)
        self.punteada(x0, y1 - grosor + 1, x1, grosor, paso, trazo)
        self.vpunteada(x0, y0, y1, grosor, paso, trazo)
        self.vpunteada(x1 - grosor + 1, y0, y1, grosor, paso, trazo)

    def rayas(self, x0, y0, x1, y1, paso=12, grosor=4):
        w, h = int(x1 - x0), int(y1 - y0)
        tmp = Image.new("L", (w, h), 255)
        dt = ImageDraw.Draw(tmp)
        for k in range(-h, w + h, paso):
            dt.line((k, h, k + h, 0), fill=0, width=grosor)
        self.img.paste(tmp, (int(x0), int(y0)))

    def estrella(self, cx, cy, r_ext, r_int, puntas=18, fill=0):
        import math
        pts = []
        for i in range(puntas * 2):
            r = r_ext if i % 2 == 0 else r_int
            a = math.pi * i / puntas - math.pi / 2
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.d.polygon(pts, fill=fill)

    def rombo(self, cx, cy, r, fill=0):
        self.d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)

    def circulo(self, cx, cy, r, fill=None, borde=0):
        self.d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill,
                       outline=0 if borde else None, width=borde or 1)

    def texto_vertical(self, s, x0, y0, x1, y1, clave, fill=255, fondo=0, tam_max=60):
        """Texto girado 90° dentro de la caja (para franjas laterales)."""
        w, h = int(x1 - x0), int(y1 - y0)
        tam = tam_max
        while tam > 8:
            f = fuente(clave, tam)
            if ancho(s, f) <= h - 10 and asc(f) + desc(f) <= w - 8:
                break
            tam -= 1
        tmp = Image.new("L", (h, w), fondo)
        dt = ImageDraw.Draw(tmp)
        tw = ancho(s, f)
        l = f.getbbox(s, anchor="ls")[0]
        dt.text(((h - tw) / 2 - l, (w - asc(f)) / 2 + asc(f)), s, font=f, fill=fill, anchor="ls")
        tmp = tmp.rotate(90, expand=True)
        self.img.paste(tmp, (int(x0), int(y0)))
        self.items.append(("rot", s, (x0, y0, x1, y1)))

    # --- logo -------------------------------------------------------------
    def logo(self, x0, top, x1, alto, alinear="c", invertido=False):
        """Pega LOGO.bmp (o .png) escalado. Si no existe, pone 'LA RAYA' en
        letras. Regresa (y_final, x_izq, x_der)."""
        img = cargar_logo()
        if img is not None:
            esc = min(alto / img.height, (x1 - x0) / img.width)
            w, h = max(1, int(img.width * esc)), max(1, int(img.height * esc))
            im = img.resize((w, h), Image.LANCZOS)
            if invertido:
                from PIL import ImageOps
                im = ImageOps.invert(im)
            x = x0 if alinear == "l" else (x1 - w if alinear == "r" else x0 + (x1 - x0 - w) // 2)
            self.img.paste(im, (int(x), int(top)))
            self.items.append(("logo", "", (x, top, x + w, top + h)))
            return top + h, x, x + w
        # Respaldo en texto
        tam = int(alto * 1.25)
        while tam > 8:
            f = fuente("arialblack", tam)
            if asc(f) <= alto * 0.8 and ancho("LA RAYA", f) <= (x1 - x0) - 16:
                break
            tam -= 1
        w = ancho("LA RAYA", f) + 16
        x = x0 if alinear == "l" else (x1 - w if alinear == "r" else x0 + (x1 - x0 - w) // 2)
        if invertido:
            self.rect(x, top, x + w, top + alto, borde=2, color=255, radio=8)
            self.texto(x + 8, top + (alto - asc(f)) / 2, "LA RAYA", f, fill=255, tipo="logo")
        else:
            self.rect(x, top, x + w, top + alto, fill=0, radio=8)
            self.texto(x + 8, top + (alto - asc(f)) / 2, "LA RAYA", f, fill=255, tipo="logo")
        return top + alto, x, x + w

    # --- elementos comunes ------------------------------------------------
    def id_fecha(self, p, x0, x1, top, clave="arial", tam=22, modo="lados", fill=0,
                 prefijo="ID: "):
        f = fuente(clave, tam)
        ide = f"{prefijo}{limpiar(p.get('codigo'))}"
        fe = p.get("fecha") or fecha_hoy()
        if modo == "lados":
            while ancho(ide, f) + ancho(fe, f) + 20 > x1 - x0 and tam > 10:
                tam -= 1
                f = fuente(clave, tam)
            self.texto(x0, top, ide, f, fill, "l", tipo="id")
            self.texto(x0, top, fe, f, fill, "r", x1, tipo="fecha")
            return top + asc(f) + desc(f)
        if modo == "apilado":
            self.texto(x0, top, ide, f, fill, "l", tipo="id")
            y = top + alto_linea(f)
            self.texto(x0, y, fe, f, fill, "l", tipo="fecha")
            return y + asc(f) + desc(f)
        if modo == "apilado_der":
            self.texto(x0, top, ide, f, fill, "r", x1, tipo="id")
            y = top + alto_linea(f)
            self.texto(x0, y, fe, f, fill, "r", x1, tipo="fecha")
            return y + asc(f) + desc(f)
        s = f"{ide}   ·   {fe}" if modo == "centro" else f"{ide}  {fe}"
        return self.texto_ajustado(x0, x1, top, s, clave, tam, alinear="c" if modo == "centro" else "l",
                                   fill=fill, tipo="id")

    def extras_linea(self, p, x0, x1, top, clave="arial", tam=30, largo=False,
                     sep="   ", fill=0, alinear="c"):
        ex = extras(p)
        if not ex:
            return top
        s = sep.join(f"{(l if largo else c)} {dinero(v)}" for c, l, v in ex)
        return self.texto_ajustado(x0, x1, top, s, clave, tam, alinear=alinear, fill=fill, tipo="extra")

    def extras_cajas(self, p, x0, x1, top, clave_et="arial", clave_val="impact",
                     tam_et=20, tam_val=40, gap=8, borde=3, invertir=True,
                     largo=True, radio=0, alto_val=None):
        ex = extras(p)
        if not ex:
            return top
        n = len(ex)
        wcaja = (x1 - x0 - gap * (n - 1)) / n
        fe = fuente(clave_et, tam_et)
        h_et = asc(fe) + desc(fe) + 10
        # valor: mismo tamaño para todas las cajas (el que quepa en todas)
        tam = tam_val
        while tam > 12:
            fv = fuente(clave_val, tam)
            if all(ancho(dinero(v), fv) <= wcaja - 14 for _, _, v in ex):
                break
            tam -= 1
        fv = fuente(clave_val, tam)
        h_val = alto_val or asc(fv) + desc(fv) + 14
        y1 = top + h_et + h_val
        for i, (c, l, v) in enumerate(ex):
            xa = x0 + i * (wcaja + gap)
            xb = xa + wcaja
            et = l if largo else c
            if ancho(et, fe) > wcaja - 8:
                et = c
            if invertir:
                self.rect(xa, top, xb, top + h_et, fill=0, radio=radio)
                self.texto(xa, top + 5, et, fe, 255, "c", xb, tipo="extra")
            else:
                self.texto(xa, top + 5, et, fe, 0, "c", xb, tipo="extra")
            self.rect(xa, top, xb, y1, borde=borde, radio=radio)
            self.texto(xa, top + h_et + (h_val - asc(fv)) / 2 - desc(fv) / 2, dinero(v), fv, 0, "c", xb, tipo="extra")
        return y1

    def extras_tabla(self, p, x0, x1, top, clave="arial", tam=28, largo=True,
                     puntos=True, lineas=False, fill=0, inter=0.35, clave_val=None):
        ex = extras(p)
        if not ex:
            return top
        f = fuente(clave, tam)
        fv = fuente(clave_val or clave, tam)
        y = top
        for i, (c, l, v) in enumerate(ex):
            et = l if largo else c
            b1 = self.texto(x0, y, et, f, fill, "l", tipo="extra")
            b2 = self.texto(x0, y, dinero(v), fv, fill, "r", x1, tipo="extra")
            if puntos:
                yy = y + asc(f) - 3
                xx = b1[2] + 8
                while xx < b2[0] - 10:
                    self.d.rectangle((xx, yy, xx + 2, yy + 2), fill=fill)
                    xx += 8
            y += asc(f) + desc(f)
            if lineas and i < len(ex) - 1:
                y += int(asc(f) * inter / 2)
                self.linea(x0, y, x1, 1, fill)
                y += int(asc(f) * inter / 2)
            elif i < len(ex) - 1:
                y += int(asc(f) * inter)
        return y

    def extras_pildoras(self, p, x0, x1, top, clave="arial", tam=26, gap=10, largo=False):
        ex = extras(p)
        if not ex:
            return top
        while tam > 10:
            f = fuente(clave, tam)
            textos = [f"{(l if largo else c)} {dinero(v)}" for c, l, v in ex]
            pad = int(tam * 0.6)
            total = sum(ancho(t, f) + 2 * pad for t in textos) + gap * (len(textos) - 1)
            if total <= x1 - x0:
                break
            tam -= 1
        h = asc(f) + desc(f) + int(tam * 0.5)
        x = x0 + (x1 - x0 - total) / 2
        for t in textos:
            w = ancho(t, f) + 2 * pad
            self.rect(x, top, x + w, top + h, fill=0, radio=h // 2)
            self.texto(x, top + (h - asc(f) - desc(f)) / 2, t, f, 255, "c", x + w, tipo="extra")
            x += w + gap
        return top + h

    def marca(self, y, numero, nombre):
        """Número de diseño chiquito para identificar la etiqueta impresa."""
        f = fuente("arial", 16)
        s = f"Diseño #{numero:02d} - {nombre}"
        self.punteada(8, y + 4, self.W - 8, 1, 6, 3)
        self.texto(0, y + 10, s, f, 0, "c", self.W, tipo="marca")
        return y + 10 + asc(f) + desc(f) + 2

    # --- terminar ---------------------------------------------------------
    def terminar(self, alto, umbral=128):
        alto = int(min(max(alto, 20), self.img.height))
        im = self.img.crop((0, 0, self.W, alto))
        return im.point(lambda v: 255 if v >= umbral else 0).convert("1")

    def problemas(self, alto, nombre_esperado=None, tolerancia=1):
        """Revisión automática: texto fuera del ancho/alto y textos encimados."""
        prob = []
        for t, s, (a, b, c, d) in self.items:
            if a < -tolerancia or c > self.W + tolerancia or b < -tolerancia or d > alto + tolerancia:
                prob.append(f"fuera de la etiqueta: {t} '{s}' {a, b, c, d}")
        it = [i for i in self.items if i[0] not in ("rot",)]
        for i in range(len(it)):
            for j in range(i + 1, len(it)):
                a, b = it[i][2], it[j][2]
                ix = min(a[2], b[2]) - max(a[0], b[0])
                iy = min(a[3], b[3]) - max(a[1], b[1])
                if ix > tolerancia and iy > tolerancia:
                    prob.append(f"encimado: '{it[i][1]}' con '{it[j][1]}'")
        if nombre_esperado is not None:
            puesto = " ".join(s for t, s, _ in self.items if t == "nombre")
            if puesto.replace(" ", "") != limpiar(nombre_esperado).upper().replace(" ", "") and \
               puesto.replace(" ", "") != limpiar(nombre_esperado).replace(" ", ""):
                prob.append(f"nombre incompleto: '{puesto}'")
        return prob


_logo_cache = {}


def cargar_logo():
    if "img" not in _logo_cache:
        img = None
        carpetas = [BASE, os.path.dirname(BASE)]
        if getattr(sys, "frozen", False):          # junto al .exe
            carpetas.insert(0, os.path.dirname(sys.executable))
        for carpeta in carpetas:
            for n in ("LOGO.bmp", "logo.bmp", "LOGO.png", "logo.png"):
                ruta = os.path.join(carpeta, n)
                if os.path.exists(ruta):
                    try:
                        im = Image.open(ruta)
                        if im.mode in ("RGBA", "LA", "P"):
                            im = im.convert("RGBA")
                            fondo = Image.new("RGBA", im.size, (255, 255, 255, 255))
                            fondo.alpha_composite(im)
                            im = fondo
                        img = im.convert("L")
                        break
                    except Exception:
                        img = None
            if img is not None:
                break
        _logo_cache["img"] = img
    return _logo_cache["img"]
