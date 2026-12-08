Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
"""Modern, local-first desktop interface for NetInspector."""
import json
import time
from collections import deque

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath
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
* { font-family: 'Inter', 'Segoe UI', sans-serif; color: #EAF1FC; }
QMainWindow { background: #080D16; }
QWidget#appRoot { background: #080D16; }
QFrame#sidebar { background: #0B1220; border-right: 1px solid #1B293D; }
QLabel { background: transparent; }
QLabel#brand { font-size: 19px; font-weight: 700; color: #F2F7FF; }
QLabel#brandGlyph { font-size: 23px; font-weight: 700; color: #40C9E8; }
QLabel#navGroup { color: #71839C; font-size: 10px; font-weight: 700; letter-spacing: 1px; padding: 10px 10px 4px; }
QPushButton#navButton { text-align: left; background: transparent; color: #A8B6C9; border: 0; border-radius: 8px; padding: 10px 12px; font-size: 13px; }
QPushButton#navButton:hover { background: #111D2E; color: #EAF1FC; }
QPushButton#navButton:checked { background: #15243A; color: #75B7FF; font-weight: 600; }
QFrame#surface { background: #101927; border: 1px solid #1C2A3D; border-radius: 12px; }
QFrame#hero { background: #101C2D; border: 1px solid #22354D; border-radius: 14px; }
QFrame#metric { background: #101927; border: 1px solid #1C2A3D; border-radius: 11px; }
QLabel#pageTitle { font-size: 24px; font-weight: 700; color: #F2F7FF; }
QLabel#pageSubtitle { color: #899BB2; font-size: 12px; }
QLabel#eyebrow { color: #7F94AE; font-size: 10px; font-weight: 700; letter-spacing: 1px; }
QLabel#metricValue { color: #F1F6FF; font-size: 20px; font-weight: 650; }
QLabel#heroValue { color: #F1F6FF; font-size: 25px; font-weight: 700; }
QLabel#muted { color: #91A3BA; font-size: 12px; }
QLabel#positive { color: #42D6A4; font-weight: 600; }
QLabel#warning { color: #F2C46D; font-weight: 600; }
QLabel#negative { color: #FB8585; font-weight: 600; }
QLabel#status { color: #91A3BA; font-size: 11px; }
QLabel#sectionTitle { color: #EAF1FC; font-size: 15px; font-weight: 650; }
QLabel#mono { color: #CBD8E8; font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; font-size: 12px; }
QPushButton { background: #152237; border: 1px solid #263850; border-radius: 8px; padding: 9px 13px; color: #DCE7F5; }
QPushButton:hover { background: #1A2B43; border-color: #3B5C83; }
QPushButton#primary { background: #1677FF; border-color: #1677FF; color: white; font-weight: 650; }
QPushButton#primary:hover { background: #3288FF; }
QPushButton#quiet { background: transparent; border-color: #28374B; }
QLineEdit, QSpinBox, QComboBox, QTextEdit { background: #0B1320; border: 1px solid #26364B; border-radius: 8px; padding: 9px 10px; selection-background-color: #1677FF; }
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus { border-color: #438CEB; }
QComboBox QAbstractItemView { background: #101927; border: 1px solid #26364B; selection-background-color: #1A3557; }
QCheckBox { spacing: 9px; color: #B7C5D8; }
QScrollArea { border: 0; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #28384D; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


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
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Waiting for live traffic samples")
            painter.setPen(QColor("#91A3BA"))
            painter.drawText(16, self.height() - 7, "↓ Download     ↑ Upload   ·   KiB/s")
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
        painter.drawText(16, self.height() - 7, "↓ Download     ↑ Upload   ·   KiB/s")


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
        self.resize(1240, 820)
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
        sidebar.setFixedWidth(224)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 22, 16, 18)
        side.setSpacing(5)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(9)
        glyph = QLabel("◈")
        glyph.setObjectName("brandGlyph")
        brand = QLabel("NetInspector")
        brand.setObjectName("brand")
        brand_row.addWidget(glyph)
        brand_row.addWidget(brand)
        brand_row.addStretch(1)
        side.addLayout(brand_row)
        tagline = QLabel("NETWORK INTELLIGENCE")
        tagline.setObjectName("navGroup")
        tagline.setContentsMargins(2, 8, 0, 12)
        side.addWidget(tagline)

        groups = [
            ("OVERVIEW", [("Dashboard", "⌂"), ("Interfaces", "▦")]),
            ("ANALYSIS", [("Connectivity", "⌁"), ("DNS Analyzer", "◎"), ("Gateway", "⇄"), ("Diagnostics", "✚")]),
            ("MONITORING", [("Live Monitor", "◷")]),
            ("WORKSPACE", [("Reports", "▤"), ("Settings", "⚙")]),
        ]
        for group, items in groups:
            label = QLabel(group)
            label.setObjectName("navGroup")
            side.addWidget(label)
            for name, icon in items:
                button = QPushButton(f"{icon}    {name}")
                button.setObjectName("navButton")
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
        footer = QLabel("●  LOCAL · PRIVATE\nVersion 1.0.0")
        footer.setObjectName("muted")
        footer.setContentsMargins(8, 10, 4, 0)
        side.addWidget(footer)
        root.addWidget(sidebar)

        content = QVBoxLayout()
        content.setContentsMargins(30, 24, 30, 16)
        content.setSpacing(18)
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
        self.header_status = QLabel("●  LOCAL MODE")
        self.header_status.setObjectName("positive")
        header.addWidget(self.header_status, 0, Qt.AlignmentFlag.AlignVCenter)
        content.addLayout(header)

        self.stack = QStackedWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.stack)
        content.addWidget(scroll, 1)
        self.status = QLabel("Ready · Checks run locally")
        self.status.setObjectName("status")
        content.addWidget(self.status)
        root.addLayout(content, 1)

    def navigate(self, name):
        if name not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[name])
        for key, button in self.nav_buttons.items():
            button.setChecked(key == name)
        self.heading.setText(name)
        subtitles = {
            "Dashboard": "A clear view of your current network health.",
            "Interfaces": "Local adapters and the addresses the system reports.",
            "Connectivity": "Measure reachability, latency and packet loss.",
            "DNS Analyzer": "Query common DNS record types with bounded timeouts.",
            "Gateway": "Inspect the default route and test gateway reachability.",
            "Live Monitor": "Watch real interface traffic as it changes.",
            "Diagnostics": "Run basic checks and review evidence-based recommendations.",
            "Reports": "Export a local technical snapshot in your chosen format.",
            "Settings": "Choose local monitoring and history preferences.",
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
        self.status.setText("Working…")

    def _deliver_task_result(self, callback, value):
        callback(value)

    def _deliver_task_error(self, error):
        self.status.setText("Operation unavailable")
        QMessageBox.warning(self, "Network operation", error)

    def _worker_finished(self):
        if not self.workers:
            self.status.setText("Ready · Checks run locally")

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
            eyebrow = QLabel("NETWORK STATUS")
            eyebrow.setObjectName("eyebrow")
            self.connection_label = QLabel("Checking network…")
            self.connection_label.setObjectName("heroValue")
            self.connection_detail = QLabel("Reading interface and route information")
            self.connection_detail.setObjectName("muted")
            state_col.addWidget(eyebrow)
            state_col.addWidget(self.connection_label)
            state_col.addWidget(self.connection_detail)
            top.addLayout(state_col)
            top.addStretch(1)
            refresh = QPushButton("↻  Refresh")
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
            title_row.addLayout(section_title("Traffic overview", "Live rates appear after starting the monitor."))
            title_row.addStretch(1)
            title_row.addWidget(QLabel("DOWNLOAD  •  UPLOAD"))
            throughput_layout.addLayout(title_row)
            self.dashboard_graph = MiniGraph()
            throughput_layout.addWidget(self.dashboard_graph)
            box.addWidget(throughput)
            box.addStretch(1)
        elif name == "Interfaces":
            row = QHBoxLayout()
            row.addLayout(section_title("Detected interfaces", "Addresses and link details reported by this device."))
            row.addStretch(1)
            refresh = QPushButton("↻  Refresh")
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
            form_box.addLayout(section_title("Ping test", "ICMP packets are sent with a fixed command and timeout."))
            row = QHBoxLayout()
            self.ping_host = QLineEdit("1.1.1.1")
            self.ping_host.setPlaceholderText("IP address or hostname")
            self.ping_count = QSpinBox()
            self.ping_count.setRange(1, 20)
            self.ping_count.setValue(self.store.get("ping_count", 4))
            self.ping_count.setSuffix(" packets")
            run = primary_button("Run test")
            run.clicked.connect(self.run_ping)
            row.addWidget(self.ping_host, 1)
            row.addWidget(self.ping_count)
            row.addWidget(run)
            form_box.addLayout(row)
            box.addWidget(form_card)
            self.ping_result = QWidget()
            self.ping_result_layout = QVBoxLayout(self.ping_result)
            self.ping_result_layout.setContentsMargins(0, 0, 0, 0)
            box.addWidget(self.ping_result, 1)
            self._show_empty(self.ping_result_layout, "No test run yet", "Enter a destination and run a ping test to see the results here.")
        elif name == "DNS Analyzer":
            form_card, form_box = surface()
            form_box.addLayout(section_title("DNS lookup", "Choose a record type. Use an IP address for PTR lookups."))
            row = QHBoxLayout()
            self.dns_name = QLineEdit("example.com")
            self.dns_name.setPlaceholderText("Domain or address for PTR")
            self.dns_type = QComboBox()
            self.dns_type.addItems(["A", "AAAA", "MX", "NS", "TXT", "CNAME", "PTR"])
            run = primary_button("Query DNS")
            run.clicked.connect(self.run_dns)
            row.addWidget(self.dns_name, 1)
            row.addWidget(self.dns_type)
            row.addWidget(run)
            form_box.addLayout(row)
            box.addWidget(form_card)
            result_card, result_layout = surface()
            result_layout.addLayout(section_title("Results"))
            self.dns_result = QTextEdit()
            self.dns_result.setReadOnly(True)
            self.dns_result.setPlaceholderText("DNS answers will appear here.")
            self.dns_result.setMinimumHeight(220)
            result_layout.addWidget(self.dns_result)
            box.addWidget(result_card, 1)
        elif name == "Gateway":
            card, layout = surface()
            layout.addLayout(section_title("Default gateway", "Read-only inspection; no router settings are changed."))
            self.gateway_summary = QLabel("Gateway information has not been refreshed.")
            self.gateway_summary.setObjectName("mono")
            self.gateway_summary.setWordWrap(True)
            layout.addWidget(self.gateway_summary)
            run = primary_button("Inspect gateway")
            run.clicked.connect(self.refresh_gateway)
            layout.addWidget(run, 0, Qt.AlignmentFlag.AlignLeft)
            box.addWidget(card, 1)
        elif name == "Live Monitor":
            controls, controls_layout = surface()
            row = QHBoxLayout()
            row.addLayout(section_title("Interface traffic", "Rates are calculated from operating-system byte counters."))
            row.addStretch(1)
            self.monitor_iface = QComboBox()
            self.monitor_iface.addItem("All interfaces", None)
            for interface in get_interfaces():
                self.monitor_iface.addItem(interface["name"], interface["name"])
            selected = self.monitor_iface.findData(self.store.get("default_interface", "") or None)
            self.monitor_iface.setCurrentIndex(max(0, selected))
            row.addWidget(self.monitor_iface)
            self.monitor_button = primary_button("Start monitor")
            self.monitor_button.clicked.connect(self.toggle_monitor)
            row.addWidget(self.monitor_button)
            controls_layout.addLayout(row)
            box.addWidget(controls)
            graph_card, graph_layout = surface("surface", (12, 12, 12, 12))
            self.graph = MiniGraph()
            graph_layout.addWidget(self.graph)
            box.addWidget(graph_card, 1)
            metrics = QHBoxLayout()
            self.monitor_info = QLabel("Monitoring is stopped. Start it to collect real traffic counters.")
            self.monitor_info.setObjectName("muted")
            metrics.addWidget(self.monitor_info)
            box.addLayout(metrics)
        elif name == "Diagnostics":
            top = QHBoxLayout()
            top.addLayout(section_title("Quick health check", "Results are indicators, not certainty; ICMP or DNS may be filtered."))
            top.addStretch(1)
            run = primary_button("Run diagnostics")
            run.clicked.connect(self.run_diag)
            top.addWidget(run)
            box.addLayout(top)
            self.diag_list = QVBoxLayout()
            self.diag_list.setSpacing(10)
            self.diag_container = QWidget()
            self.diag_container.setLayout(self.diag_list)
            box.addWidget(self.diag_container, 1)
            self._show_empty(self.diag_list, "Ready to check", "Run the diagnostic to inspect interface, route, connectivity and DNS signals.")
        elif name == "Reports":
            card, layout = surface("hero", (22, 20, 22, 20))
            layout.addLayout(section_title("Export a network report", "Include interface details, local test history and a fresh diagnostic."))
            self.report_anon = QCheckBox("Anonymize IP and MAC addresses before export")
            layout.addWidget(self.report_anon)
            run = primary_button("Choose file and export")
            run.clicked.connect(self.save_report)
            layout.addWidget(run, 0, Qt.AlignmentFlag.AlignLeft)
            box.addWidget(card)
            note = QLabel("Available formats: JSON, CSV and HTML. Reports are saved only to the location you choose.")
            note.setObjectName("muted")
            box.addWidget(note)
            box.addStretch(1)
        else:
            settings, layout = surface()
            layout.addLayout(section_title("Preferences", "These settings stay on this device."))
            form = QFormLayout()
            form.setHorizontalSpacing(22)
            form.setVerticalSpacing(14)
            self.interval = QSpinBox()
            self.interval.setRange(500, 10000)
            self.interval.setSingleStep(500)
            self.interval.setSuffix(" ms")
            self.interval.setValue(self.store.get("interval_ms", 2000))
            self.default_iface = QComboBox()
            self.default_iface.addItem("System default", "")
            for interface in get_interfaces():
                self.default_iface.addItem(interface["name"], interface["name"])
            current = self.default_iface.findData(self.store.get("default_interface", ""))
            self.default_iface.setCurrentIndex(max(0, current))
            form.addRow("Monitor refresh interval", self.interval)
            form.addRow("Default interface", self.default_iface)
            layout.addLayout(form)
            self.history_enabled = QCheckBox("Store test history locally")
            self.history_enabled.setChecked(self.store.get("history_enabled", True))
            layout.addWidget(self.history_enabled)
            actions = QHBoxLayout()
            save = primary_button("Save preferences")
            save.clicked.connect(self.save_settings)
            clear = QPushButton("Clear history")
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
        self.connection_label.setText("Connected" if connected else "No active IPv4")
        self.connection_label.setObjectName("heroValue" if connected else "heroValue")
        self.connection_label.style().unpolish(self.connection_label)
        self.connection_label.style().polish(self.connection_label)
        name = active.get("name")
        self.connection_detail.setText(f"Active interface · {name}" if name else "No active interface with a usable IPv4 address was reported.")
        values = [
            ("IPv4 address", addresses.get("IPv4", {}).get("address", "Unavailable"), name or ""),
            ("IPv6 address", addresses.get("IPv6", {}).get("address", "Unavailable"), ""),
            ("Default gateway", data.get("gateway", {}).get("address") or "Unavailable", data.get("gateway", {}).get("interface") or ""),
            ("DNS servers", ", ".join(data.get("dns", [])) or "Unavailable", "System resolver configuration"),
            ("Latency", f"{data['latency_ms']:.1f} ms" if data.get("latency_ms") is not None else "No response", "ICMP to 1.1.1.1"),
            ("Packet loss", f"{data['loss_percent']:.0f}%" if data.get("loss_percent") is not None else "Unavailable", "ICMP sample"),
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
            data.update(latency_ms=check.get("avg_ms"), loss_percent=check.get("loss_percent"))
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
            self._show_empty(self.interfaces_list, "No interfaces returned", "The operating system did not provide interface details.")
            return
        for interface in interfaces:
            card, layout = surface("surface", (18, 15, 18, 15))
            row = QHBoxLayout()
            name = QLabel(interface["name"])
            name.setObjectName("sectionTitle")
            state = QLabel("UP" if interface["is_up"] else "DOWN")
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
                entries.append(f"Link  {interface['speed_mbps']} Mbps")
            if interface.get("mtu"):
                entries.append(f"MTU  {interface['mtu']}")
            details = QLabel("   ·   ".join(entries) if entries else "No addresses or link details available")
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
            heading = QLabel("Reply received" if result["success"] else "Probe unavailable" if result.get("loss_percent") is None else "No reply received")
            heading.setObjectName("positive" if result["success"] else "warning")
            detail = result.get("error") if result.get("loss_percent") is None else f"{result['received']} of {result['sent']} packets received"
            description = QLabel(f"{result['host']}  ·  {detail or ''}")
            description.setObjectName("muted")
            top = QVBoxLayout()
            top.addWidget(heading)
            top.addWidget(description)
            card, content = surface("surface")
            content.addLayout(top)
            grid = QGridLayout()
            for idx, item in enumerate([
                ("Average", f"{result['avg_ms']:.1f} ms" if result["avg_ms"] is not None else "—"),
                ("Minimum", f"{result['min_ms']:.1f} ms" if result["min_ms"] is not None else "—"),
                ("Maximum", f"{result['max_ms']:.1f} ms" if result["max_ms"] is not None else "—"),
                ("Loss", f"{result['loss_percent']:.0f}%" if result.get("loss_percent") is not None else "Unavailable"),
            ]):
                grid.addWidget(metric_card(*item), idx // 2, idx % 2)
            content.addLayout(grid)
            self._replace_result(self.ping_result_layout, [card])
            self.record_history("ping", result)
            self.notify("Ping completed" if result["success"] else "Ping completed with no response")
        self.launch(lambda: ping(host, count), done)

    def run_dns(self):
        name = self.dns_name.text()
        kind = self.dns_type.currentText()

        def done(result):
            lines = [f"{answer}" for answer in result["answers"]]
            if result["error"]:
                lines = ["Lookup failed", result["error"]]
            elif not lines:
                lines = ["No records returned"]
            self.dns_result.setPlainText("\n".join(lines))
            self.record_history("dns", result)
            duration = f" · {result['elapsed_ms']:.1f} ms" if result["elapsed_ms"] is not None else ""
            self.notify(f"DNS lookup {kind} completed{duration}")
        self.launch(lambda: query(name, kind), done)

    def refresh_gateway(self):
        def done(result):
            values = [
                f"Address     {result.get('address') or 'Unavailable'}",
                f"Interface   {result.get('interface') or 'Unavailable'}",
                f"Reachable   {'Yes' if result.get('reachable') else 'No' if result.get('reachable') is False else 'Not checked'}",
                f"Method      {result.get('method') or result.get('source') or 'Unavailable'}",
            ]
            if result.get("latency_ms") is not None:
                values.append(f"Latency     {result['latency_ms']:.1f} ms")
            if result.get("error"):
                values.append(f"Note        {result['error']}")
            self.gateway_summary.setText("\n".join(values))
            self.record_history("gateway", result)
            self.notify("Gateway inspection complete")
        self.launch(inspect_gateway, done)

    def run_diag(self):
        def done(result):
            while self.diag_list.count():
                item = self.diag_list.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            for finding in result["findings"]:
                card, layout = surface("surface")
                heading = QLabel(f"{finding['severity'].upper()}  ·  {finding['title']}")
                heading.setObjectName("negative" if finding["severity"] in ("critical", "high") else "warning" if finding["severity"] == "medium" else "positive")
                body = QLabel(f"{finding['explanation']}\n\nRecommendation: {finding['recommendation']}")
                body.setObjectName("muted")
                body.setWordWrap(True)
                layout.addWidget(heading)
                layout.addWidget(body)
                self.diag_list.addWidget(card)
            self.diag_list.addStretch(1)
            self.record_history("diagnostics", result)
            self.notify("Diagnostics complete")
        self.launch(run_diagnostics, done)

    def toggle_monitor(self):
        self.monitoring = not self.monitoring
        if self.monitoring:
            self.monitor_prev = None
            self.monitor_button.setText("Stop monitor")
            self.timer.start()
            self.sample_monitor()
        else:
            self.timer.stop()
            self.monitor_button.setText("Start monitor")
            self.monitor_info.setText("Monitoring stopped.")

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
                loss_text = f"{loss:.0f}% loss" if loss is not None else "loss unavailable"
                ping_text = f"Last ping  {latency:.1f} ms  ·  {loss_text}"
            elif ping_result.get("error"):
                ping_text = "Last ping unavailable  ·  " + ping_result["error"]
            else:
                ping_text = "Run a ping test to show latency and packet loss."
            self.monitor_info.setText(
                f"↓ {sample['download_bps'] / 1024:.1f} KiB/s   ·   ↑ {sample['upload_bps'] / 1024:.1f} KiB/s\n"
                f"Received {sample['bytes_recv']:,} B   ·   Sent {sample['bytes_sent']:,} B   ·   {ping_text}"
            )
        except (ValueError, KeyError) as exc:
            self.notify(str(exc))

    def save_report(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save report", "NetInspector-report.json",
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
            self.notify(f"Report saved: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def save_settings(self):
        self.store.set("interval_ms", self.interval.value())
        self.store.set("default_interface", self.default_iface.currentData())
        self.store.set("history_enabled", self.history_enabled.isChecked())
        self.timer.setInterval(self.interval.value())
        self.notify("Preferences saved locally")

    def record_history(self, kind, payload):
        if self.store.get("history_enabled", True):
            self.store.add_history(kind, payload)

    def clear_history(self):
        answer = QMessageBox.question(self, "Clear history", "Delete local test history?")
        if answer == QMessageBox.StandardButton.Yes:
            self.store.clear_history()
            self.notify("History cleared")

    def closeEvent(self, event):
        self.timer.stop()
        for worker in self.workers:
            if worker.isRunning():
                worker.wait(15000)
        event.accept()
