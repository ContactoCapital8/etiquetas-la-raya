# -*- coding: utf-8 -*-
"""Exporta el reporte de asistencia a PDF usando únicamente Pillow (PIL).

Así no requiere instalar librerías externas en la PC del usuario y funciona
idéntico en Windows y Linux.
"""
import os
from PIL import Image, ImageDraw, ImageFont


def _cargar_fuente(tam, negrita=False):
    candidatos = []
    if os.name == "nt":
        win = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        candidatos += [
            os.path.join(win, "arialbd.ttf" if negrita else "arial.ttf"),
            os.path.join(win, "segoeuib.ttf" if negrita else "segoeui.ttf"),
        ]
    candidatos += [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrita else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for ruta in candidatos:
        if os.path.isfile(ruta):
            try:
                return ImageFont.truetype(ruta, tam)
            except Exception:
                pass
    return ImageFont.load_default()


def _cortar(txt, max_c):
    s = str(txt or "")
    return s if len(s) <= max_c else s[:max_c - 1] + "…"


def exportar_reporte_pdf(ruta_archivo, reporte):
    # Carta a 150 DPI: 1275 x 1650 px
    W, H = 1275, 1650
    M = 60
    f_tit = _cargar_fuente(28, True)
    f_sub = _cargar_fuente(18, True)
    f_txt = _cargar_fuente(16, False)
    f_th = _cargar_fuente(14, True)
    f_td = _cargar_fuente(14, False)

    emp = reporte.get("empresa", {})
    fil = reporte.get("filtros", {})
    paginas = []

    def nueva_pagina():
        im = Image.new("RGB", (W, H), "white")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, W, 92), fill="#1B5E20")
        d.text((M, 20), "LA RAYA — Reporte de Asistencia", fill="white", font=f_tit)
        d.text((M, 56), f"Periodo: {fil.get('fecha_ini', '')} al {fil.get('fecha_fin', '')}   |   Generado: {reporte.get('generado_en', '')}",
               fill="#E8F5E9", font=f_txt)
        paginas.append(im)
        return d, 114

    d, y = nueva_pagina()
    razon = emp.get("razon_social") or "Sin razón social configurada"
    rfc = emp.get("rfc") or "-"
    rp = emp.get("registro_patronal") or "-"
    d.text((M, y), f"Empresa: {razon}   |   RFC: {rfc}   |   Reg. Patronal: {rp}", fill="#212121", font=f_txt)
    y += 28
    d.text((M, y), f"Filtros — Empleado: {fil.get('numero_empleado', 'Todos')}   |   Sucursal: {fil.get('sucursal', 'Todas')}",
           fill="#546E7A", font=f_txt)
    y += 34

    # Resumen por empleado
    d.text((M, y), "Resumen por empleado", fill="#1B5E20", font=f_sub)
    y += 28
    cols_r = [
        ("Núm.", 70), ("Nombre", 270), ("CURP", 220), ("Sucursal", 155),
        ("H. Ord.", 85), ("H. Ext.", 85), ("Ret.", 70), ("Faltas", 80), ("Inc.", 65),
    ]
    d.rectangle((M, y, W - M, y + 28), fill="#E8F5E9")
    x = M + 6
    for tit, an in cols_r:
        d.text((x, y + 6), tit, fill="#1B5E20", font=f_th)
        x += an
    y += 30
    for row in reporte.get("resumen", []):
        if y > H - 100:
            d, y = nueva_pagina()
        vals = [
            _cortar(row["numero_empleado"], 8), _cortar(row["nombre"], 26),
            _cortar(row["curp"], 19), _cortar(row["sucursal"], 15),
            str(row["horas_ordinarias"]), str(row["horas_extra"]),
            str(row["retardos"]), str(row["faltas"]), str(row["incidencias"]),
        ]
        x = M + 6
        for val, (_, an) in zip(vals, cols_r):
            d.text((x, y + 4), val, fill="#212121", font=f_td)
            x += an
        d.line((M, y + 24, W - M, y + 24), fill="#E0E0E0", width=1)
        y += 26

    y += 22
    if y > H - 160:
        d, y = nueva_pagina()
    d.text((M, y), "Detalle diario", fill="#1B5E20", font=f_sub)
    y += 28
    cols_d = [
        ("Fecha", 110), ("Núm.", 65), ("Nombre", 220), ("Ent.", 65),
        ("S.Com", 65), ("R.Com", 65), ("Sal.", 65), ("Ord.", 65),
        ("Ext.", 60), ("Estado", 160), ("Incidencia", 160),
    ]

    def enc_detalle(dr, yy):
        dr.rectangle((M, yy, W - M, yy + 28), fill="#E8F5E9")
        xx = M + 6
        for tit, an in cols_d:
            dr.text((xx, yy + 6), tit, fill="#1B5E20", font=f_th)
            xx += an
        return yy + 30

    y = enc_detalle(d, y)
    for row in reporte.get("detalle", []):
        if y > H - 90:
            d, y = nueva_pagina()
            y = enc_detalle(d, y)
        vals = [
            row["fecha"], _cortar(row["numero_empleado"], 7), _cortar(row["nombre"], 20),
            row["entrada"], row["salida_comida"], row["regreso_comida"], row["salida"],
            str(row["horas_ordinarias"]), str(row["horas_extra"]),
            _cortar(row["estado"], 16), _cortar(row["incidencias"], 16),
        ]
        x = M + 6
        for val, (_, an) in zip(vals, cols_d):
            d.text((x, y + 4), val, fill="#212121", font=f_td)
            x += an
        d.line((M, y + 23, W - M, y + 23), fill="#EEEEEE", width=1)
        y += 25

    paginas[0].save(
        ruta_archivo,
        "PDF",
        resolution=150.0,
        save_all=True,
        append_images=paginas[1:],
    )
