# -*- mode: python ; coding: utf-8 -*-
import os
_COMUN = [SPECPATH, os.path.join(os.path.dirname(SPECPATH), 'comun'), os.path.join(os.path.dirname(SPECPATH), '6.- NUEVO PROGRAMA DE ETIQUETAS (COPIA 01)', 'comun')]
from PyInstaller.utils.hooks import collect_all
datas = [('nube.json', '.'), ('papel_picado.png', '.')]
binaries = []
hiddenimports = ['PIL._tkinter_finder', 'recordar_sesion', 'win32crypt']
try:
    tmp = collect_all('openpyxl')
    datas += tmp[0]; binaries += tmp[1]; hiddenimports += tmp[2]
except Exception:
    pass
a = Analysis(['mermas_uso_interno.py'], pathex=_COMUN, binaries=binaries, datas=datas, hiddenimports=hiddenimports, hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='MermasUsoInterno', debug=False, bootloader_ignore_signals=False, strip=False, upx=True, console=False, disable_windowed_traceback=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=True, upx_exclude=[], name='MermasUsoInterno')
