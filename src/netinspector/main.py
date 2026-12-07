import sys
from pathlib import Path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from netinspector.gui.main_window import MainWindow

def main():
    app=QApplication(sys.argv); app.setApplicationName('NetInspector'); app.setOrganizationName('NetInspector'); icon_root=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1])); icon_path=icon_root/'netinspector/resources/icons/netinspector.ico'; app.setWindowIcon(QIcon(str(icon_path))); win=MainWindow(); win.setWindowIcon(QIcon(str(icon_path))); win.show(); return app.exec()
if __name__=='__main__': raise SystemExit(main())
