# -*- coding: utf-8 -*-
"""Lee y genera la página de ofertas de LA RAYA.

- leer_datos_de_html(ruta): saca el objeto DATOS (JavaScript) de un HTML existente.
- generar_html(datos, con_volantes): arma el HTML completo con el diseño nuevo
  (oct 2026: encabezado de fechas, menú pegajoso, tarjetas con imagen opcional)
  y agrega el código de producto ("Cód. ####") cuando existe.
"""
import json
import re
import copy

INICIO = "const DATOS = {"
FIN = "/* ===================== NO HACE FALTA EDITAR ABAJO"

PLANTILLA = """<!DOCTYPE html>
<html lang="es-MX">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ofertas La Raya</title>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root {
    --color-primario: #1B5E20;
    --color-secundario: #4CAF50;
    --color-fondo: #f4f7f6;
    --color-texto: #333;
    --color-tarjeta: #ffffff;
    --sombra: 0 4px 12px rgba(0,0,0,0.08);
    --sombra-hover: 0 8px 24px rgba(0,0,0,0.15);
  }

  body { 
    font-family: 'Poppins', sans-serif; 
    margin: 0; 
    background: var(--color-fondo); 
    color: var(--color-texto); 
  }
  
  /* Nuevo encabezado enfocado en las fechas */
  .encabezado-fechas {
    padding: 24px 20px 16px;
    text-align: center;
    background: var(--color-fondo);
  }
  
  .encabezado-fechas h1 {
    margin: 0;
    font-size: 14px;
    font-weight: 500;
    color: #777;
    text-transform: uppercase;
    letter-spacing: 1px;
  }
  
  .encabezado-fechas p {
    margin: 4px 0 0;
    font-size: 24px;
    font-weight: 700;
    color: var(--color-primario);
  }
  
  nav { 
    z-index: 5; 
    display: flex; 
    flex-wrap: nowrap; 
    overflow-x: auto;
    gap: 10px; 
    padding: 16px 20px; 
    background: #fff; 
    box-shadow: 0 2px 10px rgba(0,0,0,0.05);
    position: sticky; 
    top: 0; 
    scrollbar-width: none; 
  }
  
  nav::-webkit-scrollbar {
    display: none; 
  }
  
  nav button { 
    border: none; 
    background: #e8ecef; 
    color: #555; 
    padding: 8px 18px; 
    border-radius: 20px; 
    cursor: pointer; 
    font-size: 14px; 
    font-family: 'Poppins', sans-serif;
    font-weight: 500;
    transition: all 0.3s ease;
    white-space: nowrap;
  }
  
  nav button:hover {
    background: #d1d8dc;
  }
  
  nav button.activo { 
    background: var(--color-primario); 
    color: #fff; 
    box-shadow: 0 4px 8px rgba(27, 94, 32, 0.3);
  }
  
  main { 
    padding: 24px 20px; 
    max-width: 1200px;
    margin: 0 auto;
  }
  
  h2 { 
    margin: 0 0 20px; 
    font-size: 22px; 
    font-weight: 600;
    color: var(--color-primario);
    border-bottom: 2px solid #e0e0e0;
    padding-bottom: 8px;
  }
  
  .rejilla { 
    display: grid; 
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); 
    gap: 20px; 
  }
  
  .tarjeta { 
    background: var(--color-tarjeta); 
    border: none; 
    border-radius: 12px; 
    padding: 20px; 
    box-shadow: var(--sombra);
    transition: transform 0.3s ease, box-shadow 0.3s ease;
    display: flex;
    flex-direction: column;
  }
  
  .tarjeta:hover {
    transform: translateY(-5px);
    box-shadow: var(--sombra-hover);
  }
  
  .tarjeta img { 
    width: 100%; 
    height: 140px; 
    object-fit: contain; 
    margin-bottom: 12px; 
  }
  
  .codigo {
    font-size: 13px;
    color: #777;
    letter-spacing: .3px;
    margin-bottom: 2px;
  }
  
  .nombre { 
    font-weight: 600; 
    font-size: 17px; 
    color: #222;
    line-height: 1.3;
  }
  
  .detalle { 
    font-size: 14px; 
    color: #777; 
    min-height: 20px; 
    margin-top: 4px;
    flex-grow: 1;
  }
  
  .precio { 
    font-size: 28px; 
    font-weight: 700; 
    color: var(--color-primario); 
    margin-top: 12px; 
  }
  
  .ahorro { 
    font-size: 13px; 
    color: #2E7D32; 
    background: #E8F5E9;
    padding: 4px 8px;
    border-radius: 6px;
    display: inline-block;
    font-weight: 600;
    margin-top: 8px;
    align-self: flex-start;
  }
  
  .pendiente { 
    color: #D32F2F; 
    font-size: 16px; 
    font-weight: 500;
    background: #FFEBEE;
    padding: 4px 8px;
    border-radius: 6px;
  }
  
  .volante { 
    margin-top: 30px; 
    background: #fff;
    padding: 15px;
    border-radius: 8px;
    box-shadow: var(--sombra);
  }
  
  .volante summary { 
    cursor: pointer; 
    color: var(--color-primario); 
    font-weight: 600;
    font-size: 15px;
  }
  
  .volante img { 
    max-width: 100%; 
    width: 100%; 
    margin-top: 15px; 
    border-radius: 8px;
  }
  
  footer { 
    font-size: 13px; 
    color: #888; 
    padding: 20px; 
    text-align: center;
    background: #fff;
    border-top: 1px solid #e0e0e0;
    margin-top: 40px;
  }
</style>
</head>
<body>
<div class="encabezado-fechas">
  <h1 id="titulo"></h1>
  <p id="vigencia"></p>
</div>
<nav id="menu"></nav>
<main id="contenido"></main>
<footer id="pie"></footer>

<script>
/* =====================================================================
   AQUÍ SE EDITAN LAS OFERTAS
   - Cada producto: { codigo, nombre, detalle, precio, ahorro, imagen }
   - "codigo", "detalle", "ahorro" e "imagen" son opcionales (déjalos "" si no van).
   - "precio" va como número (26 o 19.50). Usa null si aún no hay precio.
   - "imagen" es la ruta de una foto, p.ej. "imagenes/dart.png".
   ===================================================================== */
__DATOS__
/* ===================== NO HACE FALTA EDITAR ABAJO ===================== */
const dinero = n => "$" + Number(n).toLocaleString("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const diaHoy = ["domingo", "lunes", "martes", "miercoles", "jueves", "viernes", "sabado"][new Date().getDay()];

function mostrar(id) {
  const s = DATOS.secciones.find(x => x.id === id) || DATOS.secciones[0];
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("activo", b.dataset.id === s.id));
  const tarjetas = s.productos.map(p => `
    <div class="tarjeta">
      ${p.imagen ? `<img src="${esc(p.imagen)}" alt="${esc(p.nombre)}">` : ""}
      ${p.codigo ? `<div class="codigo">Cód. ${esc(p.codigo)}</div>` : ""}
      <div class="nombre">${esc(p.nombre)}</div>
      <div class="detalle">${esc(p.detalle)}</div>
      <div class="precio">${p.precio == null ? '<span class="pendiente">Precio por confirmar</span>' : dinero(p.precio)}</div>
      ${p.ahorro ? `<div class="ahorro">${esc(p.ahorro)}</div>` : ""}
    </div>`).join("");
  document.getElementById("contenido").innerHTML = `
    <h2>${esc(s.titulo)}</h2>
    <div class="rejilla">${tarjetas}</div>
    ${s.volante ? `<details class="volante"><summary>Ver volante original</summary><img src="${esc(s.volante)}" alt="Volante ${esc(s.titulo)}"></details>` : ""}`;
}

document.getElementById("titulo").textContent = DATOS.titulo;
document.getElementById("vigencia").textContent = DATOS.vigencia;
document.getElementById("pie").textContent = "Visítanos en: " + DATOS.sucursales;
document.getElementById("menu").innerHTML = DATOS.secciones
  .map(s => `<button data-id="${s.id}" onclick="mostrar('${s.id}')">${esc(s.titulo.split(":")[0])}</button>`).join("");
mostrar(DATOS.secciones.some(s => s.id === diaHoy) ? diaHoy : DATOS.secciones[0].id);
</script>
</body>
</html>"""


# ---------------------------------------------------------------- JS -> JSON
def js_a_json(texto):
    """Convierte un objeto literal de JavaScript (claves sin comillas, comas
    finales, comentarios, comillas simples) a JSON y lo carga."""
    sal = []
    i, n = 0, len(texto)
    while i < n:
        c = texto[i]
        if c in "\"'`":                       # cadena
            q, j, buf = c, i + 1, []
            while j < n and texto[j] != q:
                if texto[j] == "\\" and j + 1 < n:
                    buf.append(texto[j:j + 2]); j += 2; continue
                buf.append(texto[j]); j += 1
            s = "".join(buf)
            if q != '"':
                s = s.replace("\\'", "'").replace('"', '\\"')
            sal.append('"' + s + '"')
            i = j + 1
        elif texto.startswith("//", i):
            j = texto.find("\n", i); i = n if j < 0 else j
        elif texto.startswith("/*", i):
            j = texto.find("*/", i + 2); i = n if j < 0 else j + 2
        elif c.isalpha() or c in "_$":
            m = re.match(r"[A-Za-z_$][\w$]*", texto[i:])
            w = m.group(0)
            k = i + len(w)
            while k < n and texto[k] in " \t\r\n":
                k += 1
            if k < n and texto[k] == ":" and w not in ("true", "false", "null"):
                sal.append('"' + w + '"')
            elif w == "undefined":
                sal.append("null")
            else:
                sal.append(w)
            i += len(w)
        else:
            sal.append(c); i += 1
    js = "".join(sal)
    js = re.sub(r",(\s*[}\]])", r"\1", js)      # comas finales
    return json.loads(js)


def extraer_datos(html):
    a = html.index(INICIO) + len("const DATOS = ")
    b = html.index(FIN, a)
    obj = html[a:b].strip()
    if obj.endswith(";"):
        obj = obj[:-1]
    return js_a_json(obj)


def leer_datos_de_html(ruta):
    with open(ruta, encoding="utf-8") as f:
        return normalizar(extraer_datos(f.read()))


def normalizar(d):
    d = copy.deepcopy(d)
    d.setdefault("titulo", "Ofertas La Raya")
    d.setdefault("vigencia", "")
    d.setdefault("sucursales", "")
    secs = d.setdefault("secciones", [])
    for s in secs:
        s.setdefault("id", id_de(s.get("titulo", "seccion")))
        s.setdefault("titulo", s["id"])
        s.setdefault("volante", "")
        prods = s.setdefault("productos", [])
        for p in prods:
            p["codigo"] = str(p.get("codigo") or "").strip()
            p.setdefault("nombre", "")
            p.setdefault("detalle", "")
            p.setdefault("precio", None)
            p.setdefault("ahorro", "")
            p.setdefault("imagen", "")
    return d


def id_de(titulo, existentes=()):
    t = titulo.split(":")[0].strip().lower()
    for a, b in zip("áéíóúüñ", "aeiouun"):
        t = t.replace(a, b)
    base = re.sub(r"[^a-z0-9]+", "_", t).strip("_") or "seccion"
    i, nuevo = 2, base
    while nuevo in existentes:
        nuevo = f"{base}_{i}"; i += 1
    return nuevo


# ------------------------------------------------------------- generar HTML
def _js(v):
    return json.dumps(v, ensure_ascii=False)


def _num(p):
    if p is None:
        return "null"
    p = round(float(p), 2)
    return str(int(p)) if p == int(p) else f"{p:.2f}"


def datos_a_js(d, con_volantes=True):
    L = ["const DATOS = {",
         f"  titulo: {_js(d.get('titulo', ''))},",
         f"  vigencia: {_js(d.get('vigencia', ''))},",
         f"  sucursales: {_js(d.get('sucursales', ''))},",
         "  secciones: ["]
    for s in d.get("secciones", []):
        cab = f"    {{ id: {_js(s['id'])}, titulo: {_js(s.get('titulo', ''))}, "
        if con_volantes and s.get("volante"):
            cab += f"volante: {_js(s['volante'])}, "
        L.append(cab + "productos: [")
        for p in s.get("productos", []):
            campos = [f"codigo: {_js(str(p['codigo']).strip())}"] if str(p.get('codigo') or '').strip() else []
            campos += [f"nombre: {_js(p.get('nombre', ''))}", f"detalle: {_js(p.get('detalle', ''))}",
                      f"precio: {_num(p.get('precio'))}"]
            if p.get("ahorro"):
                campos.append(f"ahorro: {_js(p['ahorro'])}")
            if p.get("imagen"):
                campos.append(f"imagen: {_js(p['imagen'])}")
            L.append("      { " + ", ".join(campos) + " },")
        L.append("    ]},")
    L += ["  ]", "};"]
    return "\n".join(L) + "\n"


def generar_html(d, con_volantes=True):
    js = datos_a_js(d, con_volantes).replace("</", "<\\/")   # no cerrar el <script> por accidente
    return PLANTILLA.replace("__DATOS__\n", js, 1)
