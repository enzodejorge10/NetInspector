Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
from netinspector.core.network import summary
from netinspector.core.connectivity import ping
from netinspector.core.dns import query

def run_diagnostics():
    report=summary(); findings=[]
    active=report["active_interface"]
    if not active: findings.append(_item("critical","No se detecta una interfaz activa con IPv4","La interfaz puede estar desconectada o sin DHCP.","Conecta la interfaz y revisa la configuración DHCP."))
    gateway=report["gateway"].get("address")
    if active and not gateway: findings.append(_item("high","No se detecta una puerta de enlace","Puede faltar una ruta predeterminada.","Comprueba la configuración de red del sistema."))
    connectivity=ping("1.1.1.1",3,1.5)
    if connectivity["error"] and connectivity["loss_percent"] is None:
        findings.append(_item("info","La prueba ICMP no pudo ejecutarse",connectivity["error"],"Revisa los permisos del sistema o usa otra comprobación de conectividad."))
    elif not connectivity["success"]: findings.append(_item("high","No hubo respuesta de conectividad IP","El destino puede filtrar ICMP o existir un problema de ruta.","Prueba otro destino y revisa la conectividad local."))
    elif connectivity["loss_percent"]: findings.append(_item("medium","Se observó pérdida de paquetes","El resultado puede depender del destino o del filtrado ICMP.","Repite la prueba y compara con otro destino."))
    elif connectivity["avg_ms"] and connectivity["avg_ms"] > 150: findings.append(_item("medium","Latencia elevada","La ruta o el destino pueden estar bajo carga.","Repite la prueba en otra red o momento."))
    dns=query("example.com","A",3)
    if dns["error"]: findings.append(_item("medium","No se pudo resolver DNS","El resolvedor no respondió o la consulta fue rechazada.","Revisa los servidores DNS configurados."))
    if not findings: findings.append(_item("ok","No se detectaron problemas en las comprobaciones","Las comprobaciones básicas respondieron; esto no garantiza que todas las aplicaciones tengan conectividad.","No se requiere acción inmediata."))
    return {"network":report,"connectivity":connectivity,"dns":dns,"findings":findings}

def _item(severity,title,explanation,recommendation): return {"severity":severity,"title":title,"explanation":explanation,"recommendation":recommendation}
