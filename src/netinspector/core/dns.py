"""DNS queries via dnspython with bounded timeouts."""
import time, dns.resolver, dns.reversename
from netinspector.utils.validators import validate_domain, parse_ip
ALLOWED={"A","AAAA","MX","NS","TXT","CNAME","PTR"}

def query(name: str, record_type: str="A", timeout: float=3.0) -> dict:
    kind=record_type.upper()
    if kind not in ALLOWED: raise ValueError("Tipo DNS no permitido")
    try:
        try: ip=parse_ip(name)
        except ValueError: ip=None
        if kind=="PTR": qname=str(dns.reversename.from_address(str(ip))) if ip else str(dns.reversename.from_address(str(parse_ip(name))))
        else:
            if ip: raise ValueError("Para PTR introduce una dirección IP; para otros registros, un dominio")
            qname=validate_domain(name)
        resolver=dns.resolver.Resolver(); resolver.timeout=timeout; resolver.lifetime=timeout
        t=time.monotonic(); answers=resolver.resolve(qname,kind); rows=[r.to_text() for r in answers]
        return {"name":name,"type":kind,"answers":rows,"elapsed_ms":(time.monotonic()-t)*1000,"error":None}
    except (dns.exception.DNSException, ValueError) as exc:
        return {"name":name,"type":kind,"answers":[],"elapsed_ms":None,"error":str(exc)}
