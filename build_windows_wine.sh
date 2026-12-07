#!/usr/bin/env bash
# Experimental Windows build using Wine. This does not replace native Windows validation.
set -euo pipefail
cd "$(dirname "$0")"
for tool in wine wineboot curl; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Falta herramienta requerida: $tool" >&2; exit 1; }
done
BUILD_ROOT="/tmp/netinspector-windows-build"
PREFIX="$BUILD_ROOT/wine-prefix"
INSTALLER="$BUILD_ROOT/python-installer.exe"
PROJECT="$BUILD_ROOT/project"
mkdir -p "$BUILD_ROOT" "$PROJECT"
cp -a pyproject.toml NetInspector.spec version_info.txt src "$PROJECT/"
if [[ ! -f "$INSTALLER" ]]; then
  curl -fL --retry 2 --connect-timeout 10 "https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe" -o "$INSTALLER"
fi
export WINEPREFIX="$PREFIX" WINEARCH=win64 WINEDEBUG=-all
wineboot --init
wine "$INSTALLER" /quiet InstallAllUsers=1 Include_pip=1 Include_tcltk=0 Include_test=0 Include_doc=0 Include_dev=0 Include_launcher=0 TargetDir='C:\Python313'
wine cmd /c 'C:\Python313\python.exe -m pip install --upgrade pip setuptools wheel'
wine cmd /c 'cd /d Z:\tmp\netinspector-windows-build\project && C:\Python313\python.exe -m pip install psutil dnspython PySide6 pyinstaller'
wine cmd /c 'cd /d Z:\tmp\netinspector-windows-build\project && C:\Python313\python.exe -m PyInstaller --clean --noconfirm NetInspector.spec'
cp "$PROJECT/dist/NetInspector.exe" "$PWD/NetInspector.exe"
echo "Creado con Wine (pendiente de validación nativa Windows): $PWD/NetInspector.exe"
