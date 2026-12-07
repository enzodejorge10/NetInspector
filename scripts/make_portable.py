"""Package the PyInstaller onedir build into a portable ZIP."""
from pathlib import Path
import shutil, zipfile
root=Path(__file__).resolve().parents[1]; dist=root/'dist'; src=dist/'NetInspector-Portable'
if not src.exists():
    raise SystemExit('Missing dist/NetInspector-Portable. Build onedir first.')
archive=dist/'NetInspector-Portable.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for path in src.rglob('*'):
        if path.is_file(): z.write(path,path.relative_to(dist))
print(archive)
