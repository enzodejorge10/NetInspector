# PyInstaller spec for GUI; build natively on each target OS.
from PyInstaller.utils.hooks import collect_all
import os

datas=[]; binaries=[]; hiddenimports=[]
for package in ('dns',):
    d,b,h=collect_all(package); datas+=d; binaries+=b; hiddenimports+=h
datas.append(('src/netinspector/resources', 'netinspector/resources'))

a=Analysis(['src/netinspector/main.py'], pathex=['src'], binaries=binaries, datas=datas,
           hiddenimports=hiddenimports, hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['pytest','tkinter'], noarchive=False, optimize=1)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name='NetInspector',debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False,icon='src/netinspector/resources/icons/netinspector.ico' if os.name=='nt' else None,disable_windowed_traceback=False,argv_emulation=False,target_arch=None,codesign_identity=None,entitlements_file=None,version='version_info.txt' if os.name=='nt' else None)
