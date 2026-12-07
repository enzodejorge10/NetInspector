@echo off
setlocal
cd /d %~dp0
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e .[dev]
python -m pytest -q || exit /b 1
python -m PyInstaller --clean --noconfirm NetInspector.spec || exit /b 1
python -m PyInstaller --clean --noconfirm --windowed --onedir --name NetInspector-Portable --icon src\netinspector\resources\icons\netinspector.ico --add-data "src\netinspector\resources;netinspector\resources" --collect-all dns src\netinspector\main.py || exit /b 1
python scripts\make_portable.py
where ISCC >nul 2>nul && ISCC installer.iss
endlocal
