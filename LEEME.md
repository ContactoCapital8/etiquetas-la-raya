# Sistema de Etiquetas LA RAYA

Programa de escritorio (Python + CustomTkinter) para imprimir etiquetas y administrar la página de ofertas.

## Qué hay en esta carpeta
- `main.py` – programa principal. `vistas/`, `logica/` – pantallas y lógica.
- `actualizador.py`, `version.py` – botón "Buscar actualización" (la versión actual está en `version.py`).
- `admin.py`, `editor_ofertas.py`, `generador_ofertas.py`, `ofertas.py`, `base_productos.py`, `navegador_ofertas.py` – herramientas de ofertas.
- `SistemaEtiquetasLaRaya.spec` – receta para compilar el .exe con PyInstaller (64 bits).

## Lo que NO está en GitHub (cada instalación tiene el suyo)
`sistema_laraya.db`, `config.json`, `ofertas_datos.json`, `datos_navegador/`, respaldos y `clave_admin.dat`
(contraseña de administrador, necesaria para compilar: se guarda aparte).

## Compilar
```
"C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m PyInstaller SistemaEtiquetasLaRaya.spec
```
Queda en `dist\SistemaEtiquetasLaRaya\`. Para publicar una versión nueva, ver `PUBLICAR ACTUALIZACION\LEEME.txt`.
