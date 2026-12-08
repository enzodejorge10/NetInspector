"""Modern, local-first desktop interface for NetInspector."""
import json
import time
from collections import deque

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QStackedWidget, QTextEdit, QVBoxLayout,
    QWidget,
)

from netinspector.core.connectivity import ping
from netinspector.core.diagnostics import run_diagnostics
from netinspector.core.dns import query
from netinspector.core.gateway import inspect_gateway
from netinspector.core.monitor import traffic_sample
from netinspector.core.network import get_default_gateway, get_interfaces, summary
from netinspector.storage.database import Store
from netinspector.utils.exporters import export_report

STYLE = """
* { font-family: 'Inter', 'Segoe UI', sans-serif; color: #E5EAF2; }
QMainWindow { background: #080D16; }
QWidget#appRoot { background: #080D16; }
QFrame#sidebar { background: #0A111C; border-right: 1px solid #182333; }
QLabel { background: transparent; }
QLabel#brand { font-size: 18px; font-weight: 650; color: #F1F4F8; }
QLabel#navGroup { color: #64758B; font-size: 9px; font-weight: 700; letter-spacing: 1.25px; padding: 12px 10px 4px; }
QPushButton#navButton { text-align: left; background: transparent; color: #93A1B3; border: 0; border-radius: 7px; padding: 9px 10px; font-size: 12px; }
QPushButton#navButton:hover { background: #111B29; color: #EDF2F8; }
QPushButton#navButton:checked { background: #142237; color: #77B5FF; font-weight: 600; }
QFrame#surface { background: #0F1824; border: 1px solid #1B2939; border-radius: 9px; }
QFrame#hero { background: #101D2D; border: 1px solid #20344A; border-radius: 10px; }
QFrame#metric { background: #0F1824; border: 1px solid #1B2939; border-radius: 8px; }
QLabel#pageTitle { font-size: 24px; font-weight: 700; color: #F2F7FF; }
QLabel#pageSubtitle { color: #899BB2; font-size: 12px; }
QLabel#eyebrow { color: #7F94AE; font-size: 10px; font-weight: 700; letter-spacing: 1px; }
QLabel#metricValue { color: #F1F6FF; font-size: 20px; font-weight: 650; }
QLabel#heroValue { color: #F1F6FF; font-size: 25px; font-weight: 700; }
QLabel#muted { color: #8797AA; font-size: 12px; }
QLabel#positive { color: #42D6A4; font-weight: 600; }
QLabel#warning { color: #F2C46D; font-weight: 600; }
QLabel#negative { color: #FB8585; font-weight: 600; }
QLabel#status { color: #78889B; font-size: 10px; }
QLabel#sectionTitle { color: #EAF1FC; font-size: 15px; font-weight: 650; }
QLabel#mono { color: #CBD8E8; font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; font-size: 12px; }
QPushButton { background: #152131; border: 1px solid #29384A; border-radius: 6px; padding: 8px 12px; color: #D4DDE8; }
QPushButton:hover { background: #1A2A3E; border-color: #405A78; }
QPushButton#primary { background: #176FDC; border-color: #176FDC; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #287EE8; }
QPushButton#quiet { background: transparent; border-color: #29384A; }
QLineEdit, QSpinBox, QComboBox, QTextEdit { background: #0A121D; border: 1px solid #263547; border-radius: 6px; padding: 8px 9px; selection-background-color: #176FDC; }
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus { border-color: #438CEB; }
QComboBox QAbstractItemView { background: #101927; border: 1px solid #26364B; selection-background-color: #1A3557; }
QCheckBox { spacing: 9px; color: #B7C5D8; }
QScrollArea { border: 0; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #28384D; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def brand_icon():
    pixmap = QPixmap(36, 36)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#11243A"))
    painter.drawRoundedRect(1, 1, 34, 34, 9, 9)
    painter.setPen(QPen(QColor("#48C5DF"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()
    path.moveTo(9, 13)
    path.lineTo(17, 8)
    path.lineTo(26, 13)
    path.lineTo(26, 23)
    path.lineTo(17, 28)
    path.lineTo(9, 23)
    path.closeSubpath()
    painter.drawPath(path)
    painter.setBrush(QColor("#48C5DF"))
    for x, y in ((9, 13), (17, 8), (26, 13), (26, 23), (17, 28), (9, 23)):
        painter.drawEllipse(x - 1.7, y - 1.7, 3.4, 3.4)
    painter.end()
    return QIcon(pixmap)


def nav_icon(name, color="#8797AA"):
    """Draw a compact, consistent line icon for the navigation rail."""
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 1.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if name == "Dashboard":
        for x, y, w, h in ((3, 3, 6, 6), (11, 3, 6, 4), (3, 11, 6, 6), (11, 9, 6, 8)):
            painter.drawRoundedRect(x, y, w, h, 1.4, 1.4)
    elif name == "Interfaces":
        painter.drawRoundedRect(2.5, 6, 15, 9, 2, 2)
        for x in (6, 10, 14):
            painter.drawLine(x, 8.5, x, 12.5)
        painter.drawLine(5, 16.5, 15, 16.5)
    elif name == "Connectivity":
        path = QPainterPath()
        path.moveTo(2, 10)
        path.lineTo(6, 10)
        path.lineTo(8, 5)
        path.lineTo(11, 15)
        path.lineTo(13, 9)
        path.lineTo(18, 9)
        painter.drawPath(path)
    elif name == "DNS Analyzer":
        painter.drawEllipse(3, 3, 14, 14)
        painter.drawLine(3.5, 10, 16.5, 10)
        painter.drawArc(6, 3, 8, 14, 90 * 16, 180 * 16)
        painter.drawArc(6, 3, 8, 14, -90 * 16, 180 * 16)
    elif name == "Gateway":
        painter.drawEllipse(2.5, 7.5, 5, 5)
        painter.drawEllipse(12.5, 2.5, 5, 5)
        painter.drawEllipse(12.5, 12.5, 5, 5)
        painter.drawLine(7.5, 9, 12.7, 5.4)
        painter.drawLine(7.5, 11, 12.7, 14.6)
    elif name == "Diagnostics":
        painter.drawRoundedRect(3, 3, 14, 14, 3, 3)
        painter.drawLine(6.5, 10, 9, 12.5)
        painter.drawLine(9, 12.5, 14, 7.5)
    elif name == "Live Monitor":
        painter.drawLine(3, 16.5, 17, 16.5)
        painter.drawLine(3.5, 16, 3.5, 4)
        path = QPainterPath()
        path.moveTo(5, 13)
        path.lineTo(8, 10)
        path.lineTo(10, 12)
        path.lineTo(14, 6)
        path.lineTo(17, 8)
        painter.drawPath(path)
    elif name == "Reports":
        painter.drawRoundedRect(4, 2.5, 12, 15, 1.5, 1.5)
        painter.drawLine(7, 7, 13, 7)
        painter.drawLine(7, 10, 13, 10)
        painter.drawLine(7, 13, 11, 13)
    elif name == "Settings":
        for y, knob in ((5, 8), (10, 13), (15, 7)):
            painter.drawLine(3, y, 17, y)
            painter.setBrush(QColor("#0F1824"))
            painter.drawEllipse(knob - 1.6, y - 1.6, 3.2, 3.2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.end()
    return QIcon(pixmap)


class Worker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, func):
        super().__init__()
        self.func = func

    def run(self):
        try:
            self.done.emit(self.func())
        except Exception as exc:
            self.failed.emit(str(exc))


class MiniGraph(QWidget):
    """Lightweight live throughput graph drawn with Qt, without plot overhead."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(190)
        self.download = deque([0.0] * 60, maxlen=60)
        self.upload = deque([0.0] * 60, maxlen=60)
        self.samples = 0

    def add(self, download_bps, upload_bps):
        self.download.append(max(0.0, download_bps) / 1024)
        self.upload.append(max(0.0, upload_bps) / 1024)
        self.samples += 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = self.rect().adjusted(16, 12, -16, -29)
        painter.fillRect(self.rect(), QColor("#101927"))
        painter.setPen(QPen(QColor("#202E41"), 1))
        for row in range(1, 4):
            y = area.top() + area.height() * row / 4
            painter.drawLine(area.left(), int(y), area.right(), int(y))
        if not self.samples:
            painter.setPen(QColor("#72849B"))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Aún no hay muestras de tráfico")
            painter.setPen(QColor("#91A3BA"))
            painter.drawText(16, self.height() - 7, "↓ Bajada     ↑ Subida   ·   KiB/s")
            return
        for values, color in ((self.download, "#31C8E7"), (self.upload, "#4E8EFF")):
            maximum = max(max(values), 1.0)
            points = [
                (area.left() + i * area.width() / (len(values) - 1),
                 area.bottom() - value / maximum * (area.height() - 8))
                for i, value in enumerate(values)
            ]
            path = QPainterPath()
            path.moveTo(points[0][0], points[0][1])
            for x, y in points[1:]:
                path.lineTo(x, y)
            painter.setPen(QPen(QColor(color), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path)
        painter.setPen(QColor("#91A3BA"))
        painter.drawText(16, self.height() - 7, "↓ Bajada     ↑ Subida   ·   KiB/s")


def surface(object_name="surface", margins=(18, 16, 18, 16)):
    frame = QFrame()
    frame.setObjectName(object_name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(*margins)
    layout.setSpacing(12)
    return frame, layout


def metric_card(title, value="—", detail=""):
    frame, layout = surface("metric", (16, 14, 16, 14))
    label = QLabel(title.upper())
    label.setObjectName("eyebrow")
    value_label = QLabel(str(value))
    value_label.setObjectName("metricValue")
    value_label.setWordWrap(True)
    layout.addWidget(label)
    layout.addWidget(value_label)
    if detail:
        sub = QLabel(detail)
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        layout.addWidget(sub)
    layout.addStretch(1)
    return frame


def section_title(title, detail=None):
    box = QVBoxLayout()
    heading = QLabel(title)
    heading.setObjectName("sectionTitle")
    box.addWidget(heading)
    if detail:
        subtitle = QLabel(detail)
        subtitle.setObjectName("muted")
        box.addWidget(subtitle)
    return box


def primary_button(label):
    button = QPushButton(label)
    button.setObjectName("primary")
    return button


class MainWindow(QMainWindow):
    _task_result = Signal(object, object)
    _task_error = Signal(str)

    def __init__(self):
        super().__init__()
        self._task_result.connect(self._deliver_task_result)
        self._task_error.connect(self._deliver_task_error)
        self.store = Store()
        self.workers = []
        self.monitor_prev = None
        self.monitoring = False
        self.setWindowTitle("NetInspector")
        self.resize(1260, 820)
        self.setMinimumSize(900, 640)
        self.setStyleSheet(STYLE)
        self.nav_buttons = {}
        self.pages = {}
        self._build_shell()
        page_names = ["Dashboard", "Interfaces", "Connectivity", "DNS Analyzer", "Gateway", "Live Monitor", "Diagnostics", "Reports", "Settings"]
        for name in page_names:
            page = self.build_page(name)
            self.pages[name] = page
            self.stack.addWidget(page)
        self.navigate("Dashboard")
        self.timer = QTimer(self)
        self.timer.setInterval(max(500, int(self.store.get("interval_ms", 2000))))
        self.timer.timeout.connect(self.sample_monitor)
        self.refresh_dashboard()

    def _build_shell(self):
        root = QHBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        wrapper = QWidget()
        wrapper.setObjectName("appRoot")
        wrapper.setLayout(root)
        self.setCentralWidget(wrapper)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 22, 16, 18)
        side.setSpacing(5)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        glyph = QLabel()
        glyph.setPixmap(brand_icon().pixmap(36, 36))
        brand = QLabel("NetInspector")
        brand.setObjectName("brand")
        brand_row.addWidget(glyph)
        brand_row.addWidget(brand)
        brand_row.addStretch(1)
        side.addLayout(brand_row)
        tagline = QLabel("HERRAMIENTAS DE RED")
        tagline.setObjectName("navGroup")
        tagline.setContentsMargins(2, 8, 0, 12)
        side.addWidget(tagline)

        labels = {
            "Dashboard": "Resumen", "Interfaces": "Interfaces", "Connectivity": "Conectividad",
            "DNS Analyzer": "Analizador DNS", "Gateway": "Puerta de enlace",
            "Diagnostics": "Diagnóstico", "Live Monitor": "Monitor en vivo",
            "Reports": "Informes", "Settings": "Ajustes",
        }
        groups = [
            ("GENERAL", ["Dashboard", "Interfaces"]),
            ("HERRAMIENTAS", ["Connectivity", "DNS Analyzer", "Gateway", "Diagnostics"]),
            ("SEGUIMIENTO", ["Live Monitor"]),
            ("SISTEMA", ["Reports", "Settings"]),
        ]
        for group, items in groups:
            label = QLabel(group)
            label.setObjectName("navGroup")
            side.addWidget(label)
            for name in items:
                button = QPushButton(labels[name])
                button.setObjectName("navButton")
                button.setIcon(nav_icon(name))
                button.setIconSize(QSize(17, 17))
                button.setCheckable(True)
                button.clicked.connect(lambda checked=False, target=name: self.navigate(target))
                side.addWidget(button)
                self.nav_buttons[name] = button
            side.addSpacing(6)
        side.addStretch(1)
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color:#1B293D")
        side.addWidget(divider)
        footer = QLabel("●  DATOS LOCALES\nVersión 1.0.0")
        footer.setObjectName("muted")
        footer.setContentsMargins(8, 10, 4, 0)
        side.addWidget(footer)
        root.addWidget(sidebar)

        content = QVBoxLayout()
        content.setContentsMargins(28, 24, 28, 14)
        content.setSpacing(16)
        self.heading = QLabel()
        self.heading.setObjectName("pageTitle")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("pageSubtitle")
        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        title_stack.addWidget(self.heading)
        title_stack.addWidget(self.subtitle)
        header.addLayout(title_stack)
        header.addStretch(1)
        self.header_status = QLabel("●  SESIÓN LOCAL")
        self.header_status.setObjectName("positive")
        header.addWidget(self.header_status, 0, Qt.AlignmentFlag.AlignVCenter)
        content.addLayout(header)

        self.stack = QStackedWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.stack)
        content.addWidget(scroll, 1)
        self.status = QLabel("Listo · Comprobaciones en este equipo")
        self.status.setObjectName("status")
        content.addWidget(self.status)
        root.addLayout(content, 1)

    def navigate(self, name):
        if name not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[name])
        for key, button in self.nav_buttons.items():
            active = key == name
            button.setChecked(active)
            button.setIcon(nav_icon(key, "#77B5FF" if active else "#8797AA"))
        labels = {
            "Dashboard": "Resumen", "Interfaces": "Interfaces", "Connectivity": "Conectividad",
            "DNS Analyzer": "Analizador DNS", "Gateway": "Puerta de enlace",
            "Diagnostics": "Diagnóstico", "Live Monitor": "Monitor en vivo",
            "Reports": "Informes", "Settings": "Ajustes",
        }
        self.heading.setText(labels.get(name, name))
        subtitles = {
            "Dashboard": "Estado de red e indicadores recientes.",
            "Interfaces": "Adaptadores y direcciones que informa el sistema.",
            "Connectivity": "Comprueba la respuesta, la latencia y la pérdida de paquetes.",
            "DNS Analyzer": "Consulta registros DNS con un tiempo límite.",
            "Gateway": "Consulta la ruta predeterminada y la respuesta del router.",
            "Live Monitor": "Tráfico de las interfaces en tiempo real.",
            "Diagnostics": "Señales básicas y posibles pasos para resolverlas.",
            "Reports": "Guarda una copia técnica de la red en tu equipo.",
            "Settings": "Preferencias de monitorización e historial local.",
        }
        self.subtitle.setText(subtitles.get(name, ""))

    def launch(self, func, callback):
        worker = Worker(func)
        self.workers.append(worker)
        worker.done.connect(lambda value, cb=callback: self._task_result.emit(cb, value))
        worker.failed.connect(self._task_error.emit)
        worker.finished.connect(lambda: self.workers.remove(worker) if worker in self.workers else None)
        worker.finished.connect(self._worker_finished)
        worker.start()
        self.status.setText("Consultando…")

    def _deliver_task_result(self, callback, value):
        callback(value)

    def _deliver_task_error(self, error):
        self.status.setText("No se pudo completar la operación")
        QMessageBox.warning(self, "Operación de red", error)

    def _worker_finished(self):
        if not self.workers:
            self.status.setText("Listo · Comprobaciones en este equipo")

    def notify(self, message):
        """Show a quiet, temporary confirmation in the footer."""
        self.status.setText(message)
        QTimer.singleShot(4200, self._restore_status)

    def _restore_status(self):
        if not self.workers:
            self.status.setText("Listo · Comprobaciones en este equipo")

    def build_page(self, name):
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 4, 0, 8)
        box.setSpacing(16)
        if name == "Dashboard":
            hero, hero_layout = surface("hero", (22, 18, 22, 18))
            top = QHBoxLayout()
            state_col = QVBoxLayout()
            state_col.setSpacing(7)
            eyebrow = QLabel("ESTADO DE LA RED")
            eyebrow.setObjectName("eyebrow")
            self.connection_label = QLabel("Consultando red…")
            self.connection_label.setObjectName("heroValue")
            self.connection_detail = QLabel("Leyendo interfaces y rutas del sistema")
            self.connection_detail.setObjectName("muted")
            state_col.addWidget(eyebrow)
            state_col.addWidget(self.connection_label)
            state_col.addWidget(self.connection_detail)
            top.addLayout(state_col)
            top.addStretch(1)
            refresh = QPushButton("Actualizar")
            refresh.setObjectName("quiet")
            refresh.clicked.connect(self.refresh_dashboard)
            top.addWidget(refresh, 0, Qt.AlignmentFlag.AlignVCenter)
            hero_layout.addLayout(top)
            self.cards = QGridLayout()
            self.cards.setContentsMargins(0, 0, 0, 0)
            self.cards.setHorizontalSpacing(12)
            self.cards.setVerticalSpacing(12)
            box.addWidget(hero)
            box.addLayout(self.cards)
            throughput, throughput_layout = surface("surface", (18, 16, 18, 14))
            title_row = QHBoxLayout()
            title_row.addLayout(section_title("Tráfico de red", "Las velocidades aparecen al iniciar el monitor."))
            title_row.addStretch(1)
            title_row.addWidget(QLabel("BAJADA  ·  SUBIDA"))
            throughput_layout.addLayout(title_row)
            self.dashboard_graph = MiniGraph()
            throughput_layout.addWidget(self.dashboard_graph)
            box.addWidget(throughput)
            box.addStretch(1)
        elif name == "Interfaces":
            row = QHBoxLayout()
            row.addLayout(section_title("Interfaces detectadas", "Direcciones y datos de enlace disponibles en este equipo."))
            row.addStretch(1)
            refresh = QPushButton("Actualizar")
            refresh.clicked.connect(self.refresh_interfaces)
            row.addWidget(refresh)
            box.addLayout(row)
            self.interfaces_list = QVBoxLayout()
            self.interfaces_list.setSpacing(10)
            self.interfaces_container = QWidget()
            self.interfaces_container.setLayout(self.interfaces_list)
            box.addWidget(self.interfaces_container, 1)
            self.refresh_interfaces()
        elif name == "Connectivity":
            form_card, form_box = surface()
            form_box.addLayout(section_title("Prueba de ping", "Envía paquetes ICMP con un límite de tiempo."))
            row = QHBoxLayout()
            self.ping_host = QLineEdit("1.1.1.1")
            self.ping_host.setPlaceholderText("Dirección IP o dominio")
            self.ping_count = QSpinBox()
            self.ping_count.setRange(1, 20)
            self.ping_count.setValue(self.store.get("ping_count", 4))
            self.ping_count.setSuffix(" paquetes")
            run = primary_button("Iniciar prueba")
            run.clicked.connect(self.run_ping)
            row.addWidget(self.ping_host, 1)
            row.addWidget(self.ping_count)
            row.addWidget(run)
            form_box.addLayout(row)
            box.addWidget(form_card)
            self.ping_result = QWidget()
            self.ping_result_layout = QVBoxLayout(self.ping_result)
            self.ping_result_layout.setContentsMargins(0, 0, 0, 0)
            box.addWidget(self.ping_result)
            self._show_empty(self.ping_result_layout, "Sin pruebas todavía", "Introduce un destino y ejecuta el ping para ver el resultado.")
            box.addStretch(1)
        elif name == "DNS Analyzer":
            form_card, form_box = surface()
            form_box.addLayout(section_title("Consulta DNS", "Elige el tipo de registro. Para PTR, introduce una dirección IP."))
            row = QHBoxLayout()
            self.dns_name = QLineEdit("example.com")
            self.dns_name.setPlaceholderText("Dominio o dirección IP para PTR")
            self.dns_type = QComboBox()
            self.dns_type.addItems(["A", "AAAA", "MX", "NS", "TXT", "CNAME", "PTR"])
            run = primary_button("Consultar")
            run.clicked.connect(self.run_dns)
            row.addWidget(self.dns_name, 1)
            row.addWidget(self.dns_type)
            row.addWidget(run)
            form_box.addLayout(row)
            box.addWidget(form_card)
            result_card, result_layout = surface()
            result_layout.addLayout(section_title("Respuesta"))
            self.dns_result = QTextEdit()
            self.dns_result.setReadOnly(True)
            self.dns_result.setPlaceholderText("La respuesta DNS aparecerá aquí.")
            self.dns_result.setMinimumHeight(220)
            result_layout.addWidget(self.dns_result)
            box.addWidget(result_card, 1)
        elif name == "Gateway":
            card, layout = surface()
            layout.addLayout(section_title("Puerta de enlace predeterminada", "Consulta de solo lectura; no modifica el router."))
            self.gateway_summary = QLabel("Aún no se ha consultado la puerta de enlace.")
            self.gateway_summary.setObjectName("mono")
            self.gateway_summary.setWordWrap(True)
            layout.addWidget(self.gateway_summary)
            run = primary_button("Consultar router")
            run.clicked.connect(self.refresh_gateway)
            layout.addWidget(run, 0, Qt.AlignmentFlag.AlignLeft)
            box.addWidget(card, 1)
        elif name == "Live Monitor":
            controls, controls_layout = surface()
            row = QHBoxLayout()
            row.addLayout(section_title("Tráfico por interfaz", "Velocidades calculadas con los contadores del sistema."))
            row.addStretch(1)
            self.monitor_iface = QComboBox()
            self.monitor_iface.addItem("Todas las interfaces", None)
            for interface in get_interfaces():
                self.monitor_iface.addItem(interface["name"], interface["name"])
            selected = self.monitor_iface.findData(self.store.get("default_interface", "") or None)
            self.monitor_iface.setCurrentIndex(max(0, selected))
            row.addWidget(self.monitor_iface)
            self.monitor_button = primary_button("Iniciar monitor")
            self.monitor_button.clicked.connect(self.toggle_monitor)
            row.addWidget(self.monitor_button)
            controls_layout.addLayout(row)
            box.addWidget(controls)
            graph_card, graph_layout = surface("surface", (12, 12, 12, 12))
            self.graph = MiniGraph()
            graph_layout.addWidget(self.graph)
            box.addWidget(graph_card, 1)
            metrics = QHBoxLayout()
            self.monitor_info = QLabel("Monitor detenido. Inícialo para consultar el tráfico real.")
            self.monitor_info.setObjectName("muted")
            metrics.addWidget(self.monitor_info)
            box.addLayout(metrics)
        elif name == "Diagnostics":
            top = QHBoxLayout()
            top.addLayout(section_title("Revisión rápida", "Son indicios; la red puede filtrar ICMP o DNS."))
            top.addStretch(1)
            run = primary_button("Analizar red")
            run.clicked.connect(self.run_diag)
            top.addWidget(run)
            box.addLayout(top)
            self.diag_list = QVBoxLayout()
            self.diag_list.setSpacing(10)
            self.diag_container = QWidget()
            self.diag_container.setLayout(self.diag_list)
            box.addWidget(self.diag_container, 1)
            self._show_empty(self.diag_list, "Lista para analizar", "Se revisarán la interfaz, la ruta, la conectividad y la resolución DNS.")
        elif name == "Reports":
            card, layout = surface("hero", (22, 20, 22, 20))
            layout.addLayout(section_title("Exportar informe de red", "Incluye interfaces, historial local y un diagnóstico actualizado."))
            self.report_anon = QCheckBox("Ocultar direcciones IP y MAC en el informe")
            layout.addWidget(self.report_anon)
            run = primary_button("Elegir archivo y exportar")
            run.clicked.connect(self.save_report)
            layout.addWidget(run, 0, Qt.AlignmentFlag.AlignLeft)
            box.addWidget(card)
            note = QLabel("Formatos disponibles: JSON, CSV y HTML. El informe se guarda donde tú elijas.")
            note.setObjectName("muted")
            box.addWidget(note)
            box.addStretch(1)
        else:
            settings, layout = surface()
            layout.addLayout(section_title("Preferencias", "Estos ajustes se guardan en este equipo."))
            form = QFormLayout()
            form.setHorizontalSpacing(22)
            form.setVerticalSpacing(14)
            self.interval = QSpinBox()
            self.interval.setRange(500, 10000)
            self.interval.setSingleStep(500)
            self.interval.setSuffix(" ms")
            self.interval.setValue(self.store.get("interval_ms", 2000))
            self.default_iface = QComboBox()
            self.default_iface.addItem("Automática", "")
            for interface in get_interfaces():
                self.default_iface.addItem(interface["name"], interface["name"])
            current = self.default_iface.findData(self.store.get("default_interface", ""))
            self.default_iface.setCurrentIndex(max(0, current))
            form.addRow("Frecuencia de actualización", self.interval)
            form.addRow("Interfaz predeterminada", self.default_iface)
            layout.addLayout(form)
            self.history_enabled = QCheckBox("Guardar historial de pruebas en este equipo")
            self.history_enabled.setChecked(self.store.get("history_enabled", True))
            layout.addWidget(self.history_enabled)
            actions = QHBoxLayout()
            save = primary_button("Guardar cambios")
            save.clicked.connect(self.save_settings)
            clear = QPushButton("Borrar historial")
            clear.setObjectName("quiet")
            clear.clicked.connect(self.clear_history)
            actions.addWidget(save)
            actions.addWidget(clear)
            actions.addStretch(1)
            layout.addLayout(actions)
            box.addWidget(settings)
            box.addStretch(1)
        return page

    def _show_empty(self, layout, title, description):
        card, card_layout = surface("surface", (20, 18, 20, 18))
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        body = QLabel(description)
        body.setObjectName("muted")
        body.setWordWrap(True)
        card_layout.addWidget(heading)
        card_layout.addWidget(body)
        layout.addWidget(card)

    def set_dashboard(self, data):
        active = data.get("active_interface") or {}
        addresses = active.get("addresses", {})
        connected = bool(active)
        self.connection_label.setText("Conectada" if connected else "Sin IPv4 activa")
        self.connection_label.setObjectName("heroValue" if connected else "heroValue")
        self.connection_label.style().unpolish(self.connection_label)
        self.connection_label.style().polish(self.connection_label)
        name = active.get("name")
        self.connection_detail.setText(f"Interfaz activa · {name}" if name else "El sistema no informa de una interfaz con IPv4 activa.")
        latency_value = f"{data['latency_ms']:.1f} ms" if data.get("latency_ms") is not None else ("No disponible" if data.get("ping_error") else "Sin respuesta")
        loss_value = f"{data['loss_percent']:.0f}%" if data.get("loss_percent") is not None else "No disponible"
        values = [
            ("Dirección IPv4", addresses.get("IPv4", {}).get("address", "No disponible"), name or ""),
            ("Dirección IPv6", addresses.get("IPv6", {}).get("address", "No disponible"), ""),
            ("Puerta de enlace", data.get("gateway", {}).get("address") or "No disponible", data.get("gateway", {}).get("interface") or ""),
            ("Servidores DNS", ", ".join(data.get("dns", [])) or "No disponible", "Configuración del sistema"),
            ("Latencia", latency_value, "Prueba ICMP · 1.1.1.1"),
            ("Pérdida de paquetes", loss_value, "Muestra ICMP"),
        ]
        while self.cards.count():
            item = self.cards.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for index, (title, value, detail) in enumerate(values):
            self.cards.addWidget(metric_card(title, value, detail), index // 3, index % 3)

    def refresh_dashboard(self):
        def collect():
            data = summary()
            check = ping("1.1.1.1", 2, 1.0)
            data.update(latency_ms=check.get("avg_ms"), loss_percent=check.get("loss_percent"), ping_error=check.get("error"))
            return data
        self.launch(collect, self.set_dashboard)

    def refresh_interfaces(self):
        self.launch(get_interfaces, self.render_interfaces)

    def render_interfaces(self, interfaces):
        while self.interfaces_list.count():
            item = self.interfaces_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not interfaces:
            self._show_empty(self.interfaces_list, "No se detectaron interfaces", "El sistema no devolvió información de red.")
            return
        for interface in interfaces:
            card, layout = surface("surface", (18, 15, 18, 15))
            row = QHBoxLayout()
            name = QLabel(interface["name"])
            name.setObjectName("sectionTitle")
            state = QLabel("ACTIVA" if interface["is_up"] else "INACTIVA")
            state.setObjectName("positive" if interface["is_up"] else "muted")
            row.addWidget(name)
            row.addStretch(1)
            row.addWidget(state)
            layout.addLayout(row)
            entries = []
            for kind, values in interface.get("addresses", {}).items():
                if values.get("address"):
                    entries.append(f"{kind}  {values['address']}")
            if interface.get("speed_mbps"):
                entries.append(f"Enlace  {interface['speed_mbps']} Mbps")
            if interface.get("mtu"):
                entries.append(f"MTU  {interface['mtu']}")
            details = QLabel("   ·   ".join(entries) if entries else "Sin direcciones ni detalles de enlace disponibles")
            details.setObjectName("mono")
            details.setWordWrap(True)
            layout.addWidget(details)
            self.interfaces_list.addWidget(card)
        self.interfaces_list.addStretch(1)

    def _replace_result(self, layout, widgets):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for widget in widgets:
            layout.addWidget(widget)

    def run_ping(self):
        host = self.ping_host.text()
        count = self.ping_count.value()
        self.store.set("ping_count", count)

        def done(result):
            self.last_ping = result
            heading = QLabel("Respuesta recibida" if result["success"] else "Prueba no disponible" if result.get("loss_percent") is None else "Sin respuesta")
            heading.setObjectName("positive" if result["success"] else "warning")
            detail = result.get("error") if result.get("loss_percent") is None else f"{result['received']} de {result['sent']} paquetes recibidos"
            description = QLabel(f"{result['host']}  ·  {detail or ''}")
            description.setObjectName("muted")
            top = QVBoxLayout()
            top.addWidget(heading)
            top.addWidget(description)
            card, content = surface("surface")
            content.addLayout(top)
            grid = QGridLayout()
            for idx, item in enumerate([
                ("Media", f"{result['avg_ms']:.1f} ms" if result["avg_ms"] is not None else "—"),
                ("Mínima", f"{result['min_ms']:.1f} ms" if result["min_ms"] is not None else "—"),
                ("Máxima", f"{result['max_ms']:.1f} ms" if result["max_ms"] is not None else "—"),
                ("Pérdida", f"{result['loss_percent']:.0f}%" if result.get("loss_percent") is not None else "No disponible"),
            ]):
                grid.addWidget(metric_card(*item), idx // 2, idx % 2)
            content.addLayout(grid)
            self._replace_result(self.ping_result_layout, [card])
            self.record_history("ping", result)
            self.notify("Ping completado" if result["success"] else "Ping no disponible" if result.get("loss_percent") is None else "Ping sin respuesta")
        self.launch(lambda: ping(host, count), done)

    def run_dns(self):
        name = self.dns_name.text()
        kind = self.dns_type.currentText()

        def done(result):
            lines = [f"{answer}" for answer in result["answers"]]
            if result["error"]:
                lines = ["No se pudo completar la consulta", result["error"]]
            elif not lines:
                lines = ["La consulta no devolvió registros"]
            self.dns_result.setPlainText("\n".join(lines))
            self.record_history("dns", result)
            duration = f" · {result['elapsed_ms']:.1f} ms" if result["elapsed_ms"] is not None else ""
            self.notify(f"Consulta DNS {kind} completada{duration}")
        self.launch(lambda: query(name, kind), done)

    def refresh_gateway(self):
        def done(result):
            values = [
                f"Dirección      {result.get('address') or 'No disponible'}",
                f"Interfaz       {result.get('interface') or 'No disponible'}",
                f"Accesible      {'Sí' if result.get('reachable') else 'No' if result.get('reachable') is False else 'Sin comprobar'}",
                f"Origen         {result.get('method') or result.get('source') or 'No disponible'}",
            ]
            if result.get("latency_ms") is not None:
                values.append(f"Latencia       {result['latency_ms']:.1f} ms")
            if result.get("error"):
                values.append(f"Nota           {result['error']}")
            self.gateway_summary.setText("\n".join(values))
            self.record_history("gateway", result)
            self.notify("Consulta de puerta de enlace completada")
        self.launch(inspect_gateway, done)

    def run_diag(self):
        def done(result):
            while self.diag_list.count():
                item = self.diag_list.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            for finding in result["findings"]:
                card, layout = surface("surface")
                severity = {"critical": "CRÍTICO", "high": "ALTO", "medium": "MEDIO", "info": "AVISO", "ok": "CORRECTO"}.get(finding["severity"], finding["severity"].upper())
                heading = QLabel(f"{severity}  ·  {finding['title']}")
                heading.setObjectName("negative" if finding["severity"] in ("critical", "high") else "warning" if finding["severity"] == "medium" else "positive")
                body = QLabel(f"{finding['explanation']}\n\nSiguiente paso: {finding['recommendation']}")
                body.setObjectName("muted")
                body.setWordWrap(True)
                layout.addWidget(heading)
                layout.addWidget(body)
                self.diag_list.addWidget(card)
            self.diag_list.addStretch(1)
            self.record_history("diagnostics", result)
            self.notify("Revisión de red completada")
        self.launch(run_diagnostics, done)

    def toggle_monitor(self):
        self.monitoring = not self.monitoring
        if self.monitoring:
            self.monitor_prev = None
            self.monitor_button.setText("Detener monitor")
            self.timer.start()
            self.sample_monitor()
        else:
            self.timer.stop()
            self.monitor_button.setText("Iniciar monitor")
            self.monitor_info.setText("Monitor detenido.")

    def sample_monitor(self):
        interface = self.monitor_iface.currentData()
        try:
            sample = traffic_sample(interface, self.monitor_prev)
            self.monitor_prev = sample
            self.last_download = sample["download_bps"]
            self.last_upload = sample["upload_bps"]
            self.dashboard_graph.add(sample["download_bps"], sample["upload_bps"])
            self.graph.add(sample["download_bps"], sample["upload_bps"])
            ping_result = getattr(self, "last_ping", {})
            latency = ping_result.get("avg_ms")
            loss = ping_result.get("loss_percent")
            if latency is not None:
                loss_text = f"pérdida {loss:.0f}%" if loss is not None else "pérdida no disponible"
                ping_text = f"Último ping  {latency:.1f} ms  ·  {loss_text}"
            elif ping_result.get("error"):
                ping_text = "Ping no disponible  ·  " + ping_result["error"]
            else:
                ping_text = "Ejecuta un ping para consultar latencia y pérdida."
            self.monitor_info.setText(
                f"↓ {sample['download_bps'] / 1024:.1f} KiB/s   ·   ↑ {sample['upload_bps'] / 1024:.1f} KiB/s\n"
                f"Recibidos {sample['bytes_recv']:,} B   ·   Enviados {sample['bytes_sent']:,} B   ·   {ping_text}"
            )
        except (ValueError, KeyError) as exc:
            self.notify(str(exc))

    def save_report(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar informe", "NetInspector-informe.json",
            "JSON (*.json);;CSV (*.csv);;HTML (*.html)",
        )
        if not path:
            return
        data = {
            "interfaces": get_interfaces(),
            "gateway": get_default_gateway(),
            "history": self.store.history(),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        anonymize = self.report_anon.isChecked()
        self.launch(lambda: run_diagnostics(), lambda result: self._write_report(path, {**data, "diagnostics": result}, anonymize))

    def _write_report(self, path, data, anonymize):
        try:
            export_report(data, path, anonymize)
            self.notify(f"Informe guardado: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Error al exportar", str(exc))

    def save_settings(self):
        self.store.set("interval_ms", self.interval.value())
        self.store.set("default_interface", self.default_iface.currentData())
        self.store.set("history_enabled", self.history_enabled.isChecked())
        self.timer.setInterval(self.interval.value())
        self.notify("Preferencias guardadas en este equipo")

    def record_history(self, kind, payload):
        if self.store.get("history_enabled", True):
            self.store.add_history(kind, payload)

    def clear_history(self):
        answer = QMessageBox.question(self, "Borrar historial", "¿Quieres eliminar el historial local de pruebas?")
        if answer == QMessageBox.StandardButton.Yes:
            self.store.clear_history()
            self.notify("Historial eliminado")

    def closeEvent(self, event):
        self.timer.stop()
        for worker in self.workers:
            if worker.isRunning():
                worker.wait(15000)
        event.accept()
