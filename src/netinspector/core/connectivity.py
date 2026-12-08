Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
Failed to create stream fd: Operation not permitted
"""Bounded ICMP connectivity checks using the platform ping executable."""
import platform, re, statistics, subprocess, time
from netinspector.utils.validators import validate_dns_name


def ping(host: str, count: int = 4, timeout: float = 2.0) -> dict:
    host = validate_dns_name(host)
    if not 1 <= int(count) <= 20: raise ValueError("El número de pruebas debe estar entre 1 y 20")
    system = platform.system()
    if system == "Windows": cmd = ["ping", "-n", str(count), "-w", str(int(timeout*1000)), host]
    elif system in ("Linux", "Darwin"): cmd = ["ping", "-n", "-c", str(count), "-W", str(max(1, int(timeout))), host]
    else: raise RuntimeError("Ping no está soportado en este sistema")
    started=time.monotonic()
    try:
        proc=subprocess.run(cmd, capture_output=True, text=True, timeout=count*timeout+3, check=False)
    except subprocess.TimeoutExpired as exc:
        def as_text(value): return value.decode(errors="replace") if isinstance(value,bytes) else (value or "")
        output=as_text(exc.stdout) + as_text(exc.stderr)
        proc=None
    else: output=proc.stdout + proc.stderr
    vals=[]
    for m in re.finditer(r"time[=<]([\d.]+)\s*ms", output, re.I): vals.append(float(m.group(1)))
    # A local permission/socket failure means the probe never ran. Do not report
    # that as 100% packet loss; packet statistics are unavailable in that case.
    local_failure = bool(re.search(
        r"operation not permitted|permission denied|access is denied|"
        r"requires elevation|socket:.*failed|cannot create socket|"
        r"raw socket.*(denied|permission)", output, re.I
    ))
    if local_failure:
        return {"host":host,"sent":0,"received":0,"lost":0,"loss_percent":None,
                "min_ms":None,"avg_ms":None,"max_ms":None,
                "elapsed_ms":(time.monotonic()-started)*1000,"success":False,
                "error":"El sistema denegó el uso de ICMP; no se enviaron paquetes.",
                "raw":output.strip()}
    received=len(vals); lost=max(0,count-received)
    return {"host":host,"sent":count,"received":received,"lost":lost,"loss_percent":lost/count*100,
            "min_ms":min(vals) if vals else None,"avg_ms":statistics.mean(vals) if vals else None,
            "max_ms":max(vals) if vals else None,"elapsed_ms":(time.monotonic()-started)*1000,
            "success": received > 0, "error": None if received else ("Sin respuestas ICMP" if proc is not None else "Tiempo de espera agotado"),"raw":output.strip()}
