import socket, time
from netinspector.core.network import get_default_gateway

def inspect_gateway(timeout=1.5):
    info=get_default_gateway(); address=info.get("address")
    if not address: return {**info,"reachable":None,"latency_ms":None,"error":"No se pudo detectar la puerta de enlace"}
    started=time.monotonic()
    try:
        with socket.create_connection((address, 53), timeout=timeout): pass
        return {**info,"reachable":True,"latency_ms":(time.monotonic()-started)*1000,"error":None,"method":"TCP/53"}
    except OSError as exc:
        # ICMP may be blocked; failed TCP probe is an indication, not proof of outage.
        return {**info,"reachable":False,"latency_ms":None,"error":str(exc),"method":"TCP/53"}
