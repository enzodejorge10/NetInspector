"""Read-only inspection of local network interfaces."""
import socket
import json
import psutil


def _family(addr):
    if addr.family == socket.AF_INET: return "IPv4"
    if addr.family == socket.AF_INET6: return "IPv6"
    if getattr(psutil, "AF_LINK", object()) == addr.family or getattr(psutil, "AF_PACKET", object()) == addr.family: return "MAC"
    return None


def get_interfaces():
    # Restricted containers may deny one or more psutil probes. Keep the
    # readable sources and leave unavailable fields empty instead of failing.
    try: stats = psutil.net_if_stats()
    except (OSError, psutil.Error): stats = {}
    try: addrs = psutil.net_if_addrs()
    except (OSError, psutil.Error): addrs = {}
    try: counters = psutil.net_io_counters(pernic=True)
    except (OSError, psutil.Error): counters = {}
    result = []
    for name in sorted(set(stats) | set(addrs)):
        info = stats.get(name)
        addresses = {}
        for a in addrs.get(name, []):
            fam = _family(a)
            if fam:
                addresses[fam] = {"address": a.address.split("%", 1)[0], "netmask": a.netmask, "broadcast": a.broadcast}
        io = counters.get(name)
        result.append({"name": name, "is_up": bool(info and info.isup), "speed_mbps": info.speed if info and info.speed > 0 else None,
                       "mtu": info.mtu if info else None, "addresses": addresses,
                       "bytes_sent": io.bytes_sent if io else None, "bytes_recv": io.bytes_recv if io else None})
    return result


def get_default_gateway():
    try:
        # psutil deliberately has no portable route API: ask the OS routing table without shell.
        import platform, subprocess
        if platform.system() == "Linux":
            p = subprocess.run(["ip", "-j", "route", "show", "default"], capture_output=True, text=True, timeout=2, check=False)
            if p.returncode == 0:
                import json
                rows = json.loads(p.stdout)
                if rows:
                    row = rows[0]; return {"address": row.get("gateway"), "interface": row.get("dev"), "source": "ip route"}
        elif platform.system() == "Windows":
            import json
            p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Sort-Object RouteMetric | Select-Object -First 1 NextHop,InterfaceAlias | ConvertTo-Json -Compress"], capture_output=True, text=True, timeout=4, check=False)
            if p.returncode == 0 and p.stdout.strip():
                row=json.loads(p.stdout); return {"address": row.get("NextHop"), "interface": row.get("InterfaceAlias"), "source": "Get-NetRoute"}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return {"address": None, "interface": None, "source": "unavailable"}


def summary():
    import ipaddress
    interfaces = get_interfaces(); active = None
    for interface in interfaces:
        value=interface.get("addresses",{}).get("IPv4",{}).get("address")
        try: usable=bool(value and not ipaddress.ip_address(value).is_unspecified and not ipaddress.ip_address(value).is_link_local)
        except ValueError: usable=False
        if interface["is_up"] and usable:
            active=interface; break
    gateway = get_default_gateway()
    dns = get_dns_servers()
    return {"interfaces": interfaces, "active_interface": active, "gateway": gateway, "dns": dns}


def get_dns_servers():
    import platform, re, subprocess
    if platform.system() == "Linux":
        try:
            with open("/etc/resolv.conf", encoding="utf-8") as file: text = file.read()
            return list(dict.fromkeys(re.findall(r"^\s*nameserver\s+(\S+)", text, re.M)))
        except OSError: return []
    if platform.system() == "Windows":
        try:
            p=subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-DnsClientServerAddress | ForEach-Object {$_.ServerAddresses} | ConvertTo-Json -Compress"],capture_output=True,text=True,timeout=4,check=False)
            if p.returncode==0 and p.stdout.strip():
                values=json.loads(p.stdout)
                if isinstance(values,str): values=[values]
                return list(dict.fromkeys(v for v in (values or []) if v))
        except (OSError,ValueError,subprocess.TimeoutExpired): pass
    return []
