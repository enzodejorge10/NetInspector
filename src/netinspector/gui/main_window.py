import json, socket, time
from collections import deque
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtWidgets import (QMainWindow,QWidget,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,QStackedWidget,QFrame,QGridLayout,QComboBox,QLineEdit,QSpinBox,QTextEdit,QFileDialog,QCheckBox,QMessageBox,QFormLayout,QApplication)
from netinspector.core.network import get_interfaces, get_default_gateway
from netinspector.core.connectivity import ping
from netinspector.core.dns import query
from netinspector.core.gateway import inspect_gateway
from netinspector.core.diagnostics import run_diagnostics
from netinspector.core.monitor import traffic_sample
from netinspector.storage.database import Store
from netinspector.utils.exporters import export_report

STYLE="""
*{font-family:'Inter','Segoe UI',sans-serif;color:#EAF3FF} QMainWindow{background:#080D16} QWidget{color:#EAF3FF;background:transparent} QLabel{background:transparent} QFrame#panel{background:#101827;border:1px solid #1c2a3e;border-radius:12px} QLabel#muted{color:#91A4BD} QLabel#value{font-size:21px;font-weight:600} QPushButton{background:#121E30;border:1px solid #263850;border-radius:8px;padding:9px 13px} QPushButton:hover{border-color:#1677FF;background:#172945} QPushButton#primary{background:#1677FF;border-color:#1677FF;font-weight:600} QLineEdit,QSpinBox,QComboBox,QTextEdit{background:#0d1523;border:1px solid #263850;border-radius:7px;padding:8px;selection-background-color:#1677FF} QComboBox QAbstractItemView{background:#101827} QCheckBox{spacing:8px} QStackedWidget{background:#080D16}
"""

class Worker(QThread):
    done=Signal(object); failed=Signal(str)
    def __init__(self,func): super().__init__(); self.func=func
    def run(self):
        try: self.done.emit(self.func())
        except Exception as e: self.failed.emit(str(e))

class MiniGraph(QWidget):
    def __init__(self): super().__init__(); self.setMinimumHeight(155); self.rx=deque([0.0]*60,maxlen=60); self.tx=deque([0.0]*60,maxlen=60)
    def add(self,rx,tx): self.rx.append(rx/1024); self.tx.append(tx/1024); self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); r=self.rect().adjusted(8,8,-8,-16); p.fillRect(self.rect(),QColor('#101827'))
        for vals,color in ((self.rx,'#00D9FF'),(self.tx,'#1677FF')):
            mx=max(max(vals),1); pts=[]
            for i,v in enumerate(vals): pts.append((r.left()+i*r.width()/59,r.bottom()-v/mx*(r.height()-8)))
            pen=QPen(QColor(color),2); p.setPen(pen)
            for a,b in zip(pts,pts[1:]): p.drawLine(int(a[0]),int(a[1]),int(b[0]),int(b[1]))
        p.setPen(QColor('#91A4BD')); p.drawText(r.left(),self.height()-2,"Subida  ━    Descarga  ━")

def primary_button(label):
    button=QPushButton(label); button.setObjectName("primary"); return button

def panel(title, value="—", detail=""):
    w=QFrame(); w.setObjectName("panel"); l=QVBoxLayout(w); l.setContentsMargins(16,14,16,14)
    t=QLabel(title.upper()); t.setObjectName("muted"); l.addWidget(t)
    v=QLabel(str(value)); v.setObjectName("value"); v.setWordWrap(True); l.addWidget(v)
    if detail: d=QLabel(detail); d.setObjectName("muted"); d.setWordWrap(True); l.addWidget(d)
    return w

class MainWindow(QMainWindow):
    _task_result=Signal(object,object)
    _task_error=Signal(str)
    def __init__(self):
        super().__init__(); self._task_result.connect(self._deliver_task_result); self._task_error.connect(self._deliver_task_error); self.store=Store(); self.workers=[]; self.monitor_prev=None; self.monitoring=False; self.setWindowTitle("NetInspector"); self.resize(1180,760); self.setMinimumSize(820,580); self.setStyleSheet(STYLE)
        root=QHBoxLayout(); root.setContentsMargins(0,0,0,0); root.setSpacing(0); wrapper=QWidget(); wrapper.setLayout(root); self.setCentralWidget(wrapper)
        side=QFrame(); side.setFixedWidth(220); side.setStyleSheet("background:#0c1421;border-right:1px solid #1b2a3e"); sl=QVBoxLayout(side); sl.setContentsMargins(14,22,14,16)
        brand=QLabel("◈  NetInspector"); brand.setStyleSheet("font-size:19px;font-weight:700;color:#00D9FF;padding:8px"); sl.addWidget(brand); sl.addSpacing(15)
        self.stack=QStackedWidget(); self.pages={}
        names=[("Dashboard","⌂"),("Interfaces","▦"),("Connectivity","⌁"),("DNS Analyzer","◎"),("Gateway","⇄"),("Live Monitor","◷"),("Diagnostics","✚"),("Reports","▤"),("Settings","⚙")]
        for name,icon in names:
            b=QPushButton(f"{icon}   {name}"); b.setStyleSheet("text-align:left;padding:11px;border:0"); sl.addWidget(b); b.clicked.connect(lambda checked=False,n=name:self.navigate(n))
        sl.addStretch(); sl.addWidget(QLabel("LOCAL NETWORK TOOLS\nVersion 1.0.0",alignment=Qt.AlignmentFlag.AlignCenter))
        root.addWidget(side); content=QVBoxLayout(); content.setContentsMargins(28,24,28,12); self.heading=QLabel("Dashboard"); self.heading.setStyleSheet("font-size:25px;font-weight:700"); content.addWidget(self.heading); content.addWidget(self.stack,1); self.status=QLabel("●  Ready · Local analysis only"); self.status.setObjectName("muted"); content.addWidget(self.status); root.addLayout(content,1)
        for n in [x[0] for x in names]: self.pages[n]=self.build_page(n); self.stack.addWidget(self.pages[n])
        self.timer=QTimer(self); self.timer.setInterval(max(500,int(self.store.get('interval_ms',2000)))); self.timer.timeout.connect(self.sample_monitor)
        self.refresh_dashboard()
    def navigate(self,name): self.stack.setCurrentWidget(self.pages[name]); self.heading.setText(name)
    def launch(self,func,callback):
        w=Worker(func); self.workers.append(w); w.done.connect(lambda value,cb=callback:self._task_result.emit(cb,value)); w.failed.connect(self._task_error.emit); w.finished.connect(lambda:self.workers.remove(w) if w in self.workers else None); w.finished.connect(self._worker_finished); w.start(); self.status.setText("●  Working…")
    def _deliver_task_result(self,callback,value): callback(value)
    def _deliver_task_error(self,error): self.notify("Error: "+error)
    def _worker_finished(self):
        if self.status.text()=="●  Working…": self.notify("Ready · Local analysis only")
    def notify(self,msg): self.status.setText("●  "+msg)
    def build_page(self,name):
        page=QWidget(); box=QVBoxLayout(page); box.setContentsMargins(0,12,0,0); box.setSpacing(14)
        if name=="Dashboard":
            self.cards=QGridLayout(); self.cards.setSpacing(12); box.addLayout(self.cards); self.dashboard_note=QLabel("Live status from local system network APIs."); self.dashboard_note.setObjectName('muted'); box.addWidget(self.dashboard_note); b=QPushButton("Refresh network status"); b.clicked.connect(self.refresh_dashboard); box.addWidget(b); box.addStretch()
        elif name=="Interfaces":
            self.iface_text=QTextEdit(); self.iface_text.setReadOnly(True); box.addWidget(self.iface_text,1); b=QPushButton("Refresh interfaces"); b.clicked.connect(self.refresh_interfaces); box.addWidget(b); self.refresh_interfaces()
        elif name=="Connectivity":
            form=QFormLayout(); self.ping_host=QLineEdit("1.1.1.1"); self.ping_count=QSpinBox(); self.ping_count.setRange(1,20); self.ping_count.setValue(self.store.get('ping_count',4)); form.addRow("Destination",self.ping_host); form.addRow("Packets",self.ping_count); box.addLayout(form); b=primary_button("Run ping"); b.clicked.connect(self.run_ping); box.addWidget(b); self.ping_result=QTextEdit(); self.ping_result.setReadOnly(True); box.addWidget(self.ping_result,1)
        elif name=="DNS Analyzer":
            form=QFormLayout(); self.dns_name=QLineEdit("example.com"); self.dns_type=QComboBox(); self.dns_type.addItems(["A","AAAA","MX","NS","TXT","CNAME","PTR"]); form.addRow("Domain or IP for PTR",self.dns_name); form.addRow("Record type",self.dns_type); box.addLayout(form); b=primary_button("Query DNS"); b.clicked.connect(self.run_dns); box.addWidget(b); self.dns_result=QTextEdit(); self.dns_result.setReadOnly(True); box.addWidget(self.dns_result,1)
        elif name=="Gateway":
            self.gateway_text=QTextEdit(); self.gateway_text.setReadOnly(True); box.addWidget(self.gateway_text,1); b=QPushButton("Inspect gateway"); b.clicked.connect(self.refresh_gateway); box.addWidget(b)
        elif name=="Live Monitor":
            row=QHBoxLayout(); self.monitor_iface=QComboBox(); self.monitor_iface.addItem("All interfaces",None); [self.monitor_iface.addItem(i['name'],i['name']) for i in get_interfaces()]; selected=self.monitor_iface.findData(self.store.get('default_interface','') or None); self.monitor_iface.setCurrentIndex(max(0,selected)); row.addWidget(QLabel("Interface")); row.addWidget(self.monitor_iface,1); self.monitor_button=primary_button("Start monitor"); self.monitor_button.clicked.connect(self.toggle_monitor); row.addWidget(self.monitor_button); box.addLayout(row); self.graph=MiniGraph(); box.addWidget(self.graph); self.monitor_info=QLabel("Monitoring is stopped."); self.monitor_info.setObjectName("muted"); box.addWidget(self.monitor_info); box.addStretch()
        elif name=="Diagnostics":
            b=primary_button("Run diagnostics"); b.clicked.connect(self.run_diag); box.addWidget(b); self.diag_result=QTextEdit(); self.diag_result.setReadOnly(True); box.addWidget(self.diag_result,1)
        elif name=="Reports":
            box.addWidget(QLabel("Export current network status, recent history and diagnostics as a technical report.")); self.report_anon=QCheckBox("Anonymize IP and MAC addresses"); box.addWidget(self.report_anon); b=primary_button("Generate report…"); b.clicked.connect(self.save_report); box.addWidget(b); box.addStretch()
        else:
            form=QFormLayout(); self.interval=QSpinBox(); self.interval.setRange(500,10000); self.interval.setSingleStep(500); self.interval.setValue(self.store.get('interval_ms',2000)); self.default_iface=QComboBox(); self.default_iface.addItem("System default",""); [self.default_iface.addItem(i['name'],i['name']) for i in get_interfaces()]; cur=self.store.get('default_interface',''); idx=self.default_iface.findData(cur); self.default_iface.setCurrentIndex(max(0,idx)); form.addRow("Monitor interval (ms)",self.interval); form.addRow("Default interface",self.default_iface); box.addLayout(form); self.history_enabled=QCheckBox("Store test history locally"); self.history_enabled.setChecked(self.store.get('history_enabled',True)); box.addWidget(self.history_enabled); b=primary_button("Save settings"); b.clicked.connect(self.save_settings); box.addWidget(b); c=QPushButton("Clear local history"); c.clicked.connect(self.clear_history); box.addWidget(c); box.addWidget(QLabel("NetInspector 1.0.0 · MIT · all network checks run locally.")); box.addStretch()
        return page
    def set_cards(self,data):
        while self.cards.count(): item=self.cards.takeAt(0); item.widget().deleteLater()
        active=data.get('active_interface') or {}; addr=active.get('addresses',{}); gw=data.get('gateway',{}).get('address') or 'Unavailable'
        values=[("Connection", "Online" if active else "No active IPv4",active.get('name','')),('IPv4',addr.get('IPv4',{}).get('address','Unavailable'),active.get('name','')),('IPv6',addr.get('IPv6',{}).get('address','Unavailable'),''),('MAC',addr.get('MAC',{}).get('address','Unavailable'),''),('Gateway',gw,data.get('gateway',{}).get('interface') or ''),('DNS resolvers',', '.join(data.get('dns',[])) or 'Unavailable','System resolver configuration'),('Latency',f"{data['latency_ms']:.1f} ms" if data.get('latency_ms') is not None else 'No response','ICMP to 1.1.1.1'),('Packet loss',f"{data['loss_percent']:.0f}%" if data.get('loss_percent') is not None else 'Not measured','ICMP sample'),('Traffic rates',f"↓ {data.get('download_bps',0)/1024:.1f} ↑ {data.get('upload_bps',0)/1024:.1f} KiB/s" if data.get('traffic_measured') else 'Start live monitor','Download / upload')]
        for ix,(title,val,detail) in enumerate(values): self.cards.addWidget(panel(title,val,detail),ix//3,ix%3)
    def refresh_dashboard(self):
        def collect():
            from netinspector.core.network import summary
            result=summary(); check=ping("1.1.1.1",2,1.0)
            result.update(latency_ms=check.get("avg_ms"),loss_percent=check.get("loss_percent"))
            result.update(download_bps=getattr(self,"last_download",0),upload_bps=getattr(self,"last_upload",0),traffic_measured=getattr(self,"traffic_measured",False))
            return result
        self.launch(collect,self.set_cards)
    def refresh_interfaces(self): self.launch(get_interfaces,lambda d:self.iface_text.setPlainText(json.dumps(d,indent=2,ensure_ascii=False)))
    def run_ping(self):
        host=self.ping_host.text(); count=self.ping_count.value(); self.store.set('ping_count',count)
        def done(d): self.last_ping=d; self.ping_result.setPlainText(json.dumps(d,indent=2,ensure_ascii=False)); self.record_history('ping',d); self.notify('Ping completed' if d['success'] else 'No ping response')
        self.launch(lambda:ping(host,count),done)
    def run_dns(self):
        name=self.dns_name.text(); typ=self.dns_type.currentText()
        def done(d): self.dns_result.setPlainText(json.dumps(d,indent=2,ensure_ascii=False)); self.record_history('dns',d); self.notify('DNS query completed' if not d['error'] else 'DNS query returned an error')
        self.launch(lambda:query(name,typ),done)
    def refresh_gateway(self): self.launch(inspect_gateway,lambda d:(self.gateway_text.setPlainText(json.dumps(d,indent=2,ensure_ascii=False)),self.record_history('gateway',d)))
    def run_diag(self):
        def done(d): self.diag_result.setPlainText(json.dumps(d,indent=2,ensure_ascii=False)); self.record_history('diagnostics',d); self.notify('Diagnostics completed')
        self.launch(run_diagnostics,done)
    def toggle_monitor(self):
        self.monitoring=not self.monitoring
        if self.monitoring: self.monitor_prev=None; self.monitor_button.setText('Stop monitor'); self.timer.start(); self.sample_monitor()
        else: self.timer.stop(); self.monitor_button.setText('Start monitor'); self.monitor_info.setText('Monitoring is stopped.')
    def sample_monitor(self):
        iface=self.monitor_iface.currentData()
        try:
            sample=traffic_sample(iface,self.monitor_prev); self.monitor_prev=sample; self.last_download=sample['download_bps']; self.last_upload=sample['upload_bps']; self.traffic_measured=True; self.graph.add(sample['download_bps'],sample['upload_bps']); latency=getattr(self,'last_ping',{}); ping_detail=f"  ·  Last ping {latency.get('avg_ms'):.1f} ms / loss {latency.get('loss_percent'):.0f}%" if latency.get('avg_ms') is not None else "  ·  Latency/loss: run a ping test"; self.monitor_info.setText(f"Download {sample['download_bps']/1024:.1f} KiB/s  ·  Upload {sample['upload_bps']/1024:.1f} KiB/s  ·  Total received {sample['bytes_recv']:,} B  ·  sent {sample['bytes_sent']:,} B"+ping_detail)
        except (ValueError,KeyError) as e: self.notify(str(e))
    def save_report(self):
        path,_=QFileDialog.getSaveFileName(self,"Save report","NetInspector-report.json","JSON (*.json);;CSV (*.csv);;HTML (*.html)")
        if not path:return
        data={"interfaces":get_interfaces(),"gateway":get_default_gateway(),"history":self.store.history(),"generated_at":time.strftime('%Y-%m-%dT%H:%M:%S%z')}
        anonymize=self.report_anon.isChecked()
        self.launch(lambda:run_diagnostics(),lambda d:self._write_report(path,{**data,"diagnostics":d},anonymize))
    def _write_report(self,path,data,anon):
        try: export_report(data,path,anon); self.notify(f"Report saved: {path}")
        except Exception as e: QMessageBox.critical(self,"Export failed",str(e))
    def save_settings(self):
        self.store.set('interval_ms',self.interval.value()); self.store.set('default_interface',self.default_iface.currentData()); self.store.set('history_enabled',self.history_enabled.isChecked()); self.timer.setInterval(self.interval.value()); self.notify('Settings saved locally')
    def record_history(self,kind,payload):
        if self.store.get('history_enabled',True): self.store.add_history(kind,payload)
    def clear_history(self):
        if QMessageBox.question(self,"Clear history","Delete local test history?")==QMessageBox.StandardButton.Yes: self.store.clear_history(); self.notify('History cleared')
    def closeEvent(self,event):
        self.timer.stop()
        for w in self.workers:
            if w.isRunning(): w.wait(15000)
        event.accept()
