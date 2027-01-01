# -*- mode: python ; coding: utf-8 -*-
# Sistema de Etiquetas LA RAYA - versión de 64 bits (único .spec del programa).
# Compilar con el Python de 64 bits:
#   "C:\Users\Admin\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m PyInstaller SistemaEtiquetasLaRaya.spec
# (win32print / win32ui son módulos de pywin32; funcionan en 64 bits aunque digan "win32").
from PyInstaller.utils.hooks import collect_all

datas = [('C:/Users/Admin/AppData/Local/Python/pythoncore-3.14-64/Lib/site-packages/customtkinter', 'customtkinter')]
binaries = []
hiddenimports = ['PIL._tkinter_finder', 'win32print', 'win32ui', 'qrcode']
# COPIA 01: diseño 35, vista Ofertas y herramientas de administrador
hiddenimports += ['logica.dibujo', 'logica.diseno35', 'logica.promociones', 'vistas.selector_tipo', 'vistas.vista_ofertas', 'ofertas',
                  'admin', 'actualizador', 'version', 'editor_ofertas', 'generador_ofertas', 'base_productos', 'PIL.ImageWin']
# Navegador integrado de Ofertas: va DENTRO del .exe (pywebview + WebView2) y se abre
# volviendo a ejecutar el propio .exe con --navegador-ofertas. No necesita otro Python.
# v1.0.4: Mermas, Uso interno, Asistencia y Supervisor
hiddenimports += ['logica.supervisor', 'logica.movimientos', 'logica.asistencia', 'logica.reporte_pdf',
                  'vistas.vista_movimientos', 'vistas.vista_asistencia']
datas += [('config_ofertas.json', '.')]
hiddenimports += ['navegador_ofertas']
for _paq in ('webview', 'pythonnet', 'clr_loader'):
    tmp_ret = collect_all(_paq)
    datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
hiddenimports += ['clr', 'webview.platforms.edgechromium', 'webview.platforms.winforms']
# Botón de actualización (actualizador.py, version.py) y el hash de la contraseña de administrador
# (clave_admin.dat: va dentro del .exe pero NO se sube a GitHub, está en .gitignore).
datas += [('clave_admin.dat', '.')]
# Logo blanco para la franja negra de las etiquetas de precios normales (logica/diseno35.py).
datas += [('logo_ticket.png', '.')]
# Banner de la pantalla de Inicio (main.py): va dentro de _internal\banner.png.
datas += [('banner.png', '.')]
# Tira de papel picado de la parte superior (v1.0.6).
datas += [('papel_picado.png', '.')]
# Configuración de la nube de asistencia (URL y llave publicable; es una llave pública).
datas += [('nube.json', '.')]
hiddenimports += ['logica.sincronizacion']
tmp_ret = collect_all('pandas')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('numpy')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
splash = Splash(
    'splash.png',
    binaries=a.binaries,
    datas=a.datas,
    text_pos=None,
    text_size=12,
    minify_script=True,
    always_on_top=True,
)

exe = EXE(
    pyz,
    a.scripts,
    splash,
    [],
    exclude_binaries=True,
    name='SistemaEtiquetasLaRaya',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    splash.binaries,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SistemaEtiquetasLaRaya',
)
