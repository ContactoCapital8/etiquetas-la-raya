# -*- mode: python ; coding: utf-8 -*-
import os
_COMUN = [SPECPATH, os.path.join(os.path.dirname(SPECPATH), 'comun'), os.path.join(os.path.dirname(SPECPATH), '6.- NUEVO PROGRAMA DE ETIQUETAS (COPIA 01)', 'comun')]


a = Analysis(
    ['asistencia_en_vivo.py'],
    pathex=_COMUN,
    binaries=[],
    datas=[('nube.json', '.'), ('papel_picado.png', '.')],
    hiddenimports=['recordar_sesion', 'win32crypt'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AsistenciaEnVivo',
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
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AsistenciaEnVivo',
)
