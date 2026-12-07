import csv, html, ipaddress, json, re
from pathlib import Path

def _scrub(obj):
    if isinstance(obj,dict): return {k:(_scrub(v) if not re.search(r"mac",k,re.I) else _mask_mac(v)) for k,v in obj.items()}
    if isinstance(obj,list): return [_scrub(x) for x in obj]
    if isinstance(obj,str):
        def hide_ip(match):
            value=match.group(0)
            try:
                ip=ipaddress.ip_address(value.split("%",1)[0])
                return "[IPv6 ocultada]" if ip.version==6 else ".".join(value.split(".")[:2])+".x.x"
            except ValueError: return value
        obj=re.sub(r"(?<![\w:])(?:\d{1,3}\.){3}\d{1,3}(?![\w:])",hide_ip,obj)
        obj=re.sub(r"(?i)(?<![\w:])(?:[0-9a-f]{0,4}:){2,}[0-9a-f]{0,4}(?![\w:])",hide_ip,obj)
        obj=re.sub(r"(?i)(?<![0-9a-f])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![0-9a-f])","[MAC ocultada]",obj)
        return obj
    return obj

def _mask_mac(v): return "[MAC ocultada]" if v else v

def export_report(data,path,anonymize=False):
    path=Path(path); payload=_scrub(data) if anonymize else data; suffix=path.suffix.lower()
    if suffix==".json": path.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding="utf-8")
    elif suffix==".csv":
        rows=[]
        def flatten(prefix,obj):
            if isinstance(obj,dict):
                for k,v in obj.items(): flatten(f"{prefix}.{k}".strip("."),v)
            elif isinstance(obj,list):
                for i,v in enumerate(obj): flatten(f"{prefix}[{i}]",v)
            else: rows.append((prefix,obj))
        flatten("",payload)
        with path.open("w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f); w.writerow(["Campo","Valor"])
            w.writerows((k, "'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v) for k,v in rows)
    elif suffix in (".html",".htm"):
        body="".join(f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>" for k,v in _flatten(payload))
        path.write_text("<!doctype html><meta charset='utf-8'><title>NetInspector Report</title><style>body{font:15px system-ui;background:#080d16;color:#eaf3ff;margin:3rem}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #26364b;text-align:left}th{color:#00d9ff}</style><h1>NetInspector</h1><p>Informe técnico local</p><table>"+body+"</table>",encoding="utf-8")
    else: raise ValueError("Formato no compatible: usa .json, .csv o .html")
    return path

def _flatten(obj,prefix=""):
    if isinstance(obj,dict):
        for k,v in obj.items(): yield from _flatten(v,f"{prefix}.{k}".strip("."))
    elif isinstance(obj,list):
        for i,v in enumerate(obj): yield from _flatten(v,f"{prefix}[{i}]")
    else: yield prefix,obj
